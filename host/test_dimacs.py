#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""End-to-end USB wire emulation -> actual board bridge -> actual Verilog.

No physical USB electronics are modeled. The ASIC is Icarus Verilog, not a
mock SAT evaluator. Simulated GPIO edges use the existing sim/link.sv harness.
"""
import argparse
import contextlib
import io
import json
import subprocess
import sys
import tempfile
import types
from pathlib import Path
import omega_dimacs as omega

class Pin:
    def __init__(self, value=0):
        self.value = value

class SimBoard:
    def __init__(self, command):
        self.proc = subprocess.Popen(command, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                     text=True, bufsize=1)
        self.ui_in, self.uio_in, self.uo_out, self.uio_oe_pico = (Pin() for _ in range(4))
        self.rst_n = 0
        self.clock_level = 0
        self.cycles = 0
        self.active = None
        self.pins = types.SimpleNamespace(project_clk_driven_by_RP2=lambda value: None)
        self.manual_project_clock = types.SimpleNamespace(monitoring=True)
        self.shuttle = types.SimpleNamespace(**{p: types.SimpleNamespace(enable=lambda p=p: setattr(self, "active", p)) for p in omega.PROJECTS})
    def clk(self, value):
        if value and not self.clock_level:
            assert self.active in omega.PROJECTS
            assert self.uio_oe_pico.value == 255
            word = self.uio_in.value << 8 | self.ui_in.value
            print(self.rst_n, 1, f"{word:04x}", "f" * 250, file=self.proc.stdin, flush=True)
            line = self.proc.stdout.readline()
            if not line:
                raise RuntimeError("RTL simulator stopped")
            result, _, _ = (int(p, 16) for p in line.split())
            self.uo_out.value = result
            self.cycles += 1
        self.clock_level = value
    def reset_project(self, reset):
        self.rst_n = int(not reset)
    def clock_project_stop(self):
        self.clock_level = 0
    def close(self):
        self.proc.stdin.close()
        assert self.proc.wait(timeout=10) == 0

class EmulatedUSB:
    """Emulate raw REPL byte framing, executing the actual uploaded bridge."""
    def __init__(self, *args, **kwargs):
        self.rx = bytearray()
        self.code = bytearray()
        self.namespace = {}
    def write(self, data):
        for byte in data:
            if byte == 3:
                self.code.clear()
            elif byte == 1:
                self.code.clear()
                self.rx += b"raw REPL; CTRL-B to exit\r\n>"
            elif byte == 2:
                self.code.clear()
            elif byte == 4:
                out, err = io.StringIO(), ""
                try:
                    with contextlib.redirect_stdout(out):
                        exec(self.code.decode(), self.namespace)
                except Exception as exc:
                    err = repr(exc)
                self.code.clear()
                self.rx += b"OK" + out.getvalue().encode() + b"\x04" + err.encode() + b"\x04>"
            else:
                self.code.append(byte)
        return len(data)
    def read(self, n):
        out = bytes(self.rx[:n])
        del self.rx[:n]
        return out
    def read_until(self, expected):
        at = self.rx.find(expected)
        return self.read(at + len(expected)) if at >= 0 else self.read(len(self.rx))
    def reset_input_buffer(self):
        self.rx.clear()
    def close(self):
        pass

def setup_sdk(board):
    demoboard = types.ModuleType("ttboard.demoboard")
    demoboard.DemoBoard = types.SimpleNamespace(get=lambda: board)
    mode = types.ModuleType("ttboard.mode")
    mode.RPMode = types.SimpleNamespace(ASIC_RP_CONTROL=1)
    sys.modules["ttboard"] = types.ModuleType("ttboard")
    sys.modules["ttboard.demoboard"] = demoboard
    sys.modules["ttboard.mode"] = mode
    omega.time.sleep_us = lambda x: None
    omega.time.sleep = lambda x: None

def errors(tmp):
    cases = ["p cnf 1 1\n1", "p cnf 1 2\n1 0\n", "p cnf 1 1\n2 0\n", "oops",
             "p cnf 2001 1\n" + " ".join(map(str, range(1, 2002))) + " 0\n"]
    for i, content in enumerate(cases):
        p = tmp / f"bad{i}.cnf"
        p.write_text(content)
        try:
            omega.scan(p)
        except ValueError:
            pass
        else:
            raise AssertionError("invalid input accepted")
    return len(cases)

def regression(command):
    board = SimBoard(command)
    setup_sdk(board)
    transport = omega.RawUSB("SIMULATED", serial_factory=EmulatedUSB)
    cases = []
    try:
        with tempfile.TemporaryDirectory() as root:
            tmp = Path(root)
            invalid = errors(tmp)
            def run(name, text, mode, seed, expected, batch=128):
                p = tmp / (name + ".cnf")
                p.write_text(text)
                info = omega.scan(p)
                ctl = omega.Controller(transport, batch)
                result, witness = ctl.execute(p, info, mode, seed)
                assert result == expected, (name, result)
                if result == "SAT":
                    assert omega.verify_witness(p, info, witness)
                else:
                    assert witness is None
                cases.append(dict(name=name, mode=mode, variables=len(info.variables), clauses=info.clauses,
                                  tokens=info.tokens, cycles=ctl.cycles, result=result))
                return info
            run("sat", "c multiline\np cnf 3 2\n1 -2\n0 2 3 0\n", "exact", 0, "SAT", 2)
            run("unsat", "p cnf 1 2\n1 0\n-1 0\n", "exact", 0, "UNSAT")
            run("empty_formula", "p cnf 0 0\n", "exact", 0, "SAT")
            run("empty_clause", "p cnf 0 1\n0\n", "exact", 0, "UNSAT")
            run("candidate_pass", "p cnf 2 2\n1 -2 0\n2 0\n", "stream", 3, "SAT")
            run("candidate_fail", "p cnf 2 2\n1 -2 0\n2 0\n", "stream", 0, "UNKNOWN")
            sparse = run("sparse_ids", "p cnf 1000000 2\n1000000 0\n-3 0\n", "exact", 0, "SAT")
            assert sparse.variables == (3, 1000000)
            assignment = tmp / "candidate.sol"
            assignment.write_text("s SATISFIABLE\nv -3 1000000 0\n")
            assert omega.parse_assignment(assignment, sparse) == 2
            # All 2000 variables, crossing both page loads, and a wide clause.
            many = "p cnf 2000 10001\n" + " ".join(map(str, range(1, 2001))) + " 0\n" + ("-2000 0\n" * 10000)
            info = run("long_wide_stream", many, "stream", 1, "SAT", 257-1)
            assert info.tokens > 64
            run("page_boundary_failure", "p cnf 2000 2\n1000 1001 0\n" + " ".join(map(str, range(1, 2001))) + " 0\n",
                "stream", 1 << 1999, "UNKNOWN")
            try:
                omega.Controller(transport).execute(tmp / "long_wide_stream.cnf", info, "exact", 0)
            except ValueError:
                pass
            else:
                raise AssertionError("oversized exact program accepted")
            # A million clauses are parsed/compiled without accumulating the program.
            # The long RTL test above, not this compiler-only test, exercises the wire.
            large = tmp / "million.cnf"
            with large.open("w") as f:
                f.write("p cnf 1 1000000\n")
                for _ in range(1000):
                    f.write("1 0\n" * 1000)
            big = omega.scan(large)
            streamed = sum(1 for _ in omega.compile_tokens(large, big))
            assert streamed == big.tokens == 1_999_999
            assert board.uio_in.value == 0
            return dict(passed=True, rtl_cases=cases, malformed_inputs_rejected=invalid,
                        simulated_clock_edges=board.cycles, million_clause_compiler_tokens=streamed,
                        usb="raw REPL framing emulated; physical USB not tested")
    finally:
        transport.close()
        board.close()

if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("vvp_file")
    p.add_argument("--vvp", default="vvp")
    p.add_argument("--vpi-dir")
    p.add_argument("--output", type=Path)
    args = p.parse_args()
    command = [args.vvp] + (["-M", args.vpi_dir] if args.vpi_dir else []) + [args.vvp_file]
    result = regression(command)
    if args.output:
        args.output.write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps(result, indent=2))
