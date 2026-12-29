#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Stream a DIMACS CNF to OMEGA over Tiny Tapeout's USB MicroPython REPL."""
import argparse
import hashlib
import itertools
import json
import sys
import time
from dataclasses import dataclass
from pathlib import Path

ZERO, ONE, INV, AND, OR = 0x800, 0x801, 0x802, 0x804, 0x805
READY, DONE, FAULT, READ_DATA = 1, 8, 16, 32
PROJECT = "tt_um_polloxddd_omega_cmos5l"
PROJECTS = (PROJECT, "tt_um_polloxddd_omega")

class ProtocolError(RuntimeError):
    pass

@dataclass(frozen=True)
class CNFInfo:
    declared: int
    clauses: int
    literals: int
    variables: tuple
    tokens: int
    digest: str

def events(path, digest):
    """Yield header (n, m), then signed literals and 0 clause delimiters."""
    header = None
    clauses = 0
    unfinished = False
    with Path(path).open("rb") as file:
        for line_no, raw in enumerate(file, 1):
            digest.update(raw)
            line = raw.decode("ascii").strip()
            if not line or line.startswith("c"):
                continue
            fields = line.split()
            if header is None:
                if len(fields) != 4 or fields[:2] != ["p", "cnf"]:
                    raise ValueError(f"line {line_no}: expected p cnf n m")
                header = tuple(map(int, fields[2:]))
                if min(header) < 0:
                    raise ValueError("negative DIMACS size")
                yield header
                continue
            for token in fields:
                lit = int(token)
                if abs(lit) > header[0]:
                    raise ValueError(f"line {line_no}: variable outside DIMACS header")
                if lit == 0:
                    clauses += 1
                    if clauses > header[1]:
                        raise ValueError("too many clauses")
                unfinished = lit != 0
                yield lit
    if header is None:
        raise ValueError("missing p cnf header")
    if unfinished or clauses != header[1]:
        raise ValueError("missing final 0 or clause count mismatch")

def scan(path):
    digest = hashlib.sha256()
    it = events(path, digest)
    n, m = next(it)
    used = set()
    count = negative = empty = size = 0
    for lit in it:
        if lit:
            used.add(abs(lit))
            if len(used) > 2000:
                raise ValueError("ASIC supports at most 2000 distinct variables")
            count += 1
            negative += lit < 0
            size += 1
        else:
            empty += size == 0
            size = 0
    # Nonempty clauses: pushes + INV + OR; empty clauses: ZERO;
    # clause accumulation: AND between clauses. Empty formula: ONE.
    tokens = 1 if m == 0 else 2 * count + negative + 2 * empty - 1
    return CNFInfo(n, m, count, tuple(sorted(used)), tokens, digest.hexdigest())

def compile_tokens(path, info):
    """Constant-stack postfix compilation, O(used variables) mapping."""
    mapping = {v: i for i, v in enumerate(info.variables)}
    digest = hashlib.sha256()
    it = events(path, digest)
    if next(it) != (info.declared, info.clauses):
        raise ValueError("CNF changed after validation")
    clause = length = 0
    for lit in it:
        if lit:
            if abs(lit) not in mapping:
                raise ValueError("CNF changed after validation")
            yield mapping[abs(lit)]
            if lit < 0:
                yield INV
            if length:
                yield OR
            length += 1
        else:
            if length == 0:
                yield ZERO
            if clause:
                yield AND
            clause += 1
            length = 0
    if clause == 0:
        yield ONE
    if digest.hexdigest() != info.digest:
        raise ValueError("CNF changed after validation; result discarded")

def parse_assignment(path, info):
    """Read a DIMACS solution (v lines), or signed literals ending in 0."""
    want = set(info.variables)
    assigned = {}
    with Path(path).open(encoding="ascii") as f:
        for line in f:
            parts = line.split()
            if not parts or parts[0] in ("c", "s"):
                continue
            if parts[0] == "v":
                parts = parts[1:]
            for text in parts:
                lit = int(text)
                if not lit:
                    continue
                v = abs(lit)
                if v > info.declared:
                    raise ValueError("assignment variable outside header")
                if v not in want:
                    continue
                value = lit > 0
                if v in assigned and assigned[v] != value:
                    raise ValueError(f"contradictory assignment for variable {v}")
                assigned[v] = value
    if set(assigned) != want:
        raise ValueError("assignment must provide every used variable")
    return sum(int(assigned[v]) << i for i, v in enumerate(info.variables))

def verify_witness(path, info, word):
    mapping = {v: i for i, v in enumerate(info.variables)}
    digest = hashlib.sha256()
    it = events(path, digest)
    if next(it) != (info.declared, info.clauses):
        raise ValueError("formula changed")
    valid = True
    clause = False
    for lit in it:
        if lit:
            clause |= bool((word >> mapping[abs(lit)]) & 1) == (lit > 0)
        else:
            valid &= clause
            clause = False
    if info.digest != digest.hexdigest():
        raise ValueError("formula changed")
    return valid

class RawUSB:
    """MicroPython raw REPL via the USB serial port; no firmware replacement."""
    def __init__(self, port, project=PROJECT, serial_factory=None, timeout=30):
        if project not in PROJECTS:
            raise ValueError("select an OMEGA project explicitly")
        if serial_factory is None:
            import serial
            serial_factory = serial.Serial
        self.serial = serial_factory(port, baudrate=115200, timeout=timeout)
        try:
            self.serial.reset_input_buffer()
            self.serial.write(b"\r\x03\x03")
            time.sleep(.15)
            self.serial.reset_input_buffer()
            self.serial.write(b"\r\x01")
            banner = self._until(b">")
            if b"raw REPL" not in banner:
                raise ProtocolError("MicroPython raw REPL not available; disconnect other serial clients")
            source = Path(__file__).with_name("omega_bridge.py").read_text(encoding="utf-8")
            self.exec("exec(" + repr(source) + ")")
            reply = self.exec("from binascii import unhexlify,hexlify\nomega = connect_board(" + repr(project) + ")\nprint('OMEGA:READY')")
            if self._tag(reply) != b"READY":
                raise ProtocolError("board did not confirm initialization")
        except BaseException:
            self.close()
            raise

    def _until(self, ending):
        data = self.serial.read_until(ending)
        if not data.endswith(ending):
            raise ProtocolError("USB timeout; query state uncertain, reset before retrying")
        return data[:-len(ending)]

    def exec(self, code):
        data = code.encode("utf-8")
        for i in range(0, len(data), 128):
            self.serial.write(data[i:i+128])
            time.sleep(.003)  # raw REPL receive buffer pacing
        self.serial.write(b"\x04")
        if self.serial.read(2) != b"OK":
            raise ProtocolError("raw REPL did not accept command")
        out = self._until(b"\x04")
        error = self._until(b"\x04")
        if self.serial.read(1) != b">":
            raise ProtocolError("raw REPL prompt lost")
        if error:
            raise ProtocolError(error.decode("utf-8", "replace").strip())
        return out

    def reset(self):
        out = self.exec("print('OMEGA:%02x' % omega.reset())")
        if self._tag(out) != b"01":
            raise ProtocolError("unexpected reset reply")

    @staticmethod
    def _tag(out):
        lines = [line.strip()[6:] for line in out.splitlines() if line.strip().startswith(b"OMEGA:")]
        if len(lines) != 1:
            raise ProtocolError("missing or ambiguous bridge reply")
        return lines[0]

    def exchange(self, words):
        data = b"".join(w.to_bytes(2, "big") for w in words)
        out = self.exec("print('OMEGA:' + hexlify(omega.batch(unhexlify('" + data.hex() + "'))).decode())")
        reply = bytes.fromhex(self._tag(out).decode("ascii"))
        if len(reply) != len(words):
            raise ProtocolError("wrong reply length")
        return reply

    def close(self):
        try:
            self.serial.write(b"\x03\x02")
        except Exception:
            pass
        self.serial.close()

def groups(it, size):
    it = iter(it)
    while batch := list(itertools.islice(it, size)):
        yield batch

class Controller:
    def __init__(self, transport, batch_size=128):
        if not 1 <= batch_size <= 256:
            raise ValueError("batch size must be 1..256")
        self.transport = transport
        self.batch_size = batch_size
        self.cycles = 0

    def send(self, packets):
        for batch in groups(packets, self.batch_size):
            values = self.transport.exchange(batch)
            if len(values) != len(batch):
                raise ProtocolError("wrong reply length")
            self.cycles += len(batch)
            for status in values:
                if status & FAULT:
                    raise ProtocolError("ASIC fault")
                yield status

    def load_page(self, data):
        if list(self.send(0x9000 | b for b in data))[-1] & READY == 0:
            raise ProtocolError("page load did not return READY")

    def execute(self, path, info, mode, seed):
        n = len(info.variables)
        if mode not in ("stream", "exact"):
            raise ValueError("mode must be stream or exact")
        if mode == "exact" and (n > 12 or info.tokens > 64):
            raise ValueError("exact mode requires at most 12 used variables and 64 tokens")
        if not 0 <= seed < 1 << n:
            raise ValueError("assignment word outside declared used variables")
        self.transport.reset()
        if n > 1000:
            self.load_page((seed >> 1000).to_bytes(125, "little"))
            list(self.send([0xb000]))
        if n:
            self.load_page((seed & ((1 << 1000) - 1)).to_bytes(125, "little"))
        list(self.send([0xd000 | (0x0800 if mode == "exact" else 0) | n]))
        count = 0
        for status in self.send(0xe000 | x for x in compile_tokens(path, info)):
            count += 1
            if not status & READY:
                raise ProtocolError("token did not leave engine ready")
        if count != info.tokens:
            raise ProtocolError("compiled token count mismatch; query discarded")
        status = next(self.send([0xf000]))
        if mode == "exact":
            remaining = (info.tokens + 1) * (1 << n)
            while not status & DONE and remaining:
                size = min(remaining, self.batch_size)
                status = list(self.send([0] * size))[-1]
                remaining -= size
        if not status & DONE or not status & READY:
            raise ProtocolError("FINISH did not produce a complete result")
        code = (status >> 1) & 3
        if code not in (0, 1, 2) or (mode == "stream" and code == 2) or (mode == "exact" and code == 0):
            raise ProtocolError(f"unexpected result code {code}")
        result = ("UNKNOWN", "SAT", "UNSAT")[code]
        witness = None
        if result == "SAT":
            witness = 0
            for i, s in enumerate(self.send(0xc000 | i for i in range(n))):
                if s & (DONE | READY) != DONE | READY or (s >> 1) & 3 != 1:
                    raise ProtocolError("result changed during witness read")
                witness |= int(bool(s & READ_DATA)) << i
            if mode == "stream" and witness != seed:
                raise ProtocolError("readback disagrees with uploaded assignment")
            if not verify_witness(path, info, witness):
                raise ProtocolError("ASIC SAT witness failed independent CNF verification")
        return result, witness

def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("cnf", type=Path)
    p.add_argument("--port", required=True, help="e.g. COM4 or /dev/ttyACM0")
    p.add_argument("--project", choices=PROJECTS, default=PROJECT)
    p.add_argument("--mode", choices=("auto", "stream", "exact"), default="auto")
    a = p.add_mutually_exclusive_group()
    a.add_argument("--assignment", type=Path, help="DIMACS v lines or signed literals")
    a.add_argument("--zeros", action="store_true", help="explicit all-zero candidate")
    a.add_argument("--ones", action="store_true", help="explicit all-one candidate")
    p.add_argument("--batch", type=int, default=128)
    args = p.parse_args(argv)
    transport = None
    try:
        info = scan(args.cnf)
        n = len(info.variables)
        mode = args.mode
        if mode == "auto":
            mode = "exact" if n <= 12 and info.tokens <= 64 else "stream"
        if mode == "exact" and (n > 12 or info.tokens > 64):
            raise ValueError("CNF exceeds hardware exhaustive mode; use --mode stream with a candidate")
        if mode == "stream" and not (args.assignment or args.zeros or args.ones) and n:
            raise ValueError("streaming verifies one assignment; give --assignment, --zeros or --ones")
        if not 1 <= args.batch <= 256:
            raise ValueError("batch size must be 1..256")
        seed = parse_assignment(args.assignment, info) if args.assignment else (1 << n) - 1 if args.ones else 0
        print(f"{mode}: {n} used variables, {info.clauses} clauses, {info.tokens} tokens", file=sys.stderr)
        transport = RawUSB(args.port, args.project)
        ctl = Controller(transport, args.batch)
        result, witness = ctl.execute(args.cnf, info, mode, seed)
        print(json.dumps({"status": result, "mode": mode, "variables": n, "declared_variables": info.declared,
                          "clauses": info.clauses, "tokens": info.tokens, "packet_cycles": ctl.cycles,
                          "verified_witness": witness is not None}))
        if witness is not None:
            print("v", " ".join(str(v if witness >> i & 1 else -v) for i, v in enumerate(info.variables)), "0")
        return 0
    except (ValueError, OSError, ImportError, ProtocolError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        if transport is not None:
            try:
                transport.reset()
            except Exception:
                pass
        return 2
    finally:
        if transport is not None:
            transport.close()

if __name__ == "__main__":
    raise SystemExit(main())
