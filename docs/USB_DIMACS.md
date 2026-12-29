# OMEGA ULTRA INFINITY: load DIMACS CNF over USB

This interface uses the **existing** OMEGA digital controller. No RTL, physical
layout, pins, or fabrication state are modified by these host tools. The same
digital protocol exists in the SG13G2 and SG13CMOS5L cores; the correct project
name depends on which breakout and shuttle index is physically installed.

## Hardware and installation

The computer does not connect directly to the 130 nm chip or drive its pads
with a USB cable. The Tiny Tapeout demo board (RP2040 or RP2350, depending on
board revision) connects to the chip's project mux, byte-wide user inputs,
outputs, bidirectional pads, clock and reset. Its MicroPython SDK exposes these
through a USB serial REPL. The host opens that virtual serial port and loads a
small RAM-only bridge; no new firmware is required.

1. Seat the correct fabricated breakout on a compatible, supported Tiny Tapeout
   demo board. Use its proper USB data cable and stock Tiny Tapeout MicroPython
   SDK for that board/shuttle. Follow the [demo-board guide][board] or
   [ETR board guide][etr]. Keep input DIP switches **off** and disconnect external
   drivers/PMODs from the digital pins so the microcontroller can drive them.
2. Connect the board to the computer. Close Tiny Tapeout Commander, serial
   terminals and other programs that already have the USB serial port open.
3. Install Python 3.10+ and pyserial (from the repository root):

   ```sh
   python -m pip install -r host/requirements.txt
   python -m serial.tools.list_ports
   ```

   On Windows the port is generally `COMx`; on Linux it is often
   `/dev/ttyACM0`. Use the port actually listed. Your account may need serial
   access permissions.
4. The default project identifier is `tt_um_polloxddd_omega_cmos5l`. The chip
   must actually contain this project in its shuttle index. For the separate
   original SG13G2 design use `--project tt_um_polloxddd_omega`. The software
   aborts if the project cannot be selected or the reset reply is wrong.
   The actual future 27a demo board, firmware version and fabricated silicon
   have not yet been exercised.

The bridge uses the [official Tiny Tapeout SDK][sdk] in
`ASIC_RP_CONTROL` mode: select the project, stop PWM and manual-button clock
monitoring, hold clock low, drive all eight bidirectional pins from the RP2
(`uio_oe_pico=0xff`), then reset the project. Every packet is sent with the
clock stopped between bytes; the bridge provides setup, high-clock and hold
delays of at least 2 microseconds, making bring-up intentionally conservative.
The raw REPL transfers blocks of up to 256 packet words over one USB connection.
The ASIC has no native USB or UART receiver.

## Physical interface / logical pin map

These are Tiny Tapeout **logical** project signals, not raw package pins.
Leave the supply and mux wiring to the compatible board.

| Project signal | Direction at ASIC | Meaning |
|---|---|---|
| `ui_in[7:0]` | input | Packet payload bits 7:0 |
| `uio[3:0]` | input | Payload bits 11:8 |
| `uio[6:4]` | input | Command bits 2:0 |
| `uio[7]` | input | VALID: one accepted packet per rising edge |
| `uo_out[0]` | output | READY |
| `uo_out[2:1]` | output | Result: 00 UNKNOWN, 01 SAT, 10 UNSAT, 11 reserved |
| `uo_out[3]` | output | DONE |
| `uo_out[4]` | output | FAULT |
| `uo_out[5]` | output | Single witness/readback bit |
| `uo_out[6]` | output | Internal exciter command state, not an analog voltage |
| `uo_out[7]` | output | Analog bank acquisition in progress |
| `clk` | input | Project clock from the board |
| `rst_n` | input | Active-low synchronous reset |
| `ena` | input | Project enable, supplied by Tiny Tapeout mux |

The core permanently drives `uio_oe=0` and `uio_out=0`, so all bidirectional
pads are ASIC inputs. The host sends 16-bit words: high byte on `uio_in`, low
byte on `ui_in`. Keep VALID low during reset and all idle cycles. A transfer
takes place only when VALID and READY are both high at a rising edge. Holding
VALID high on successive rising edges sends successive packets, or duplicates
the previous packet if it is not changed. The controller automatically checks
READY before each valid packet; a FAULT, lost reply or serial timeout aborts the
query rather than guessing or resending the packet.

## Packet codes

The hex values below include VALID (bit 15). Set unused payload bits to zero.

| Packet | Command | Function |
|---|---|---|
| `8000`, `8001` | DRIVE | Set grid baseline low/high (not used by DIMACS host) |
| `90bb` | SHIFT | Shift byte bb into page 0; exactly 125 bytes make it valid |
| `A0ww` | SAMPLE | Acquire 21 banks, optional XOR/inversion/wait (not used here) |
| `B000` | COPY | Copy valid page 0 to page 1 |
| `Ciii` | READ | Read assignment bit at zero-based index iii in hex (0..1999) |
| `Dnnn` | BEGIN | Low 11 bits: variable count; bit 11: 0 streaming / 1 exact |
| `Ettt` | TOKEN | Execute or store a 12-bit postfix instruction |
| `F000` | FINISH | Complete streaming evaluation or launch internal enumeration |
| `0000` | IDLE cycle | VALID low, advances clock without accepting a packet |

RESET requires at least two rising edges while rst_n=0 and ena=1.
A page is 1000 bits (125 bytes), transmitted least-significant byte first.
For 1001..2000 variables load the upper page first, COPY it to page 1,
then load the lower page; the same logic stores both pages. The host uploads
the assignment digitally with SHIFT, not by using the experimental grid to
generate a candidate.

## Load a CNF from your computer

First try a very small example. It is SAT with x1=x2=1:

```sh
python host/omega_dimacs.py examples/demo.cnf --port COM4
```

The default mode is automatic: exact if the compiled CNF uses at most 12
distinct variables and at most 64 tokens, streaming otherwise. Example output
contains a JSON result and, for SAT, a DIMACS `v` line with the ASIC's witness:

```text
{"status":"SAT", "mode":"exact", ...}
v 1 2 0
```

To verify a known candidate instead, provide a DIMACS solution file:

```sh
python host/omega_dimacs.py examples/demo.cnf --port COM4 --mode stream --assignment examples/demo.sol
python host/omega_dimacs.py examples/demo.cnf --port COM4 --mode stream --zeros
```

The second command should return UNKNOWN (the zero assignment fails).
Use `--ones` or `--zeros` only when that is the candidate you want to check.
For an arbitrary large formula you must explicitly provide a candidate; the
host does not pretend the hardware searches every possible assignment in
streaming mode. A solution file contains signed variable numbers (`v 1 -2 ... 0`)
for every used variable. Sparse DIMACS identifiers are remapped deterministically
to contiguous internal indices; unused declared variables do not occupy a page
and need not be included in the witness.

### How clauses are compiled

The DIMACS parser checks the header, range, clause count and terminators.
Clauses are recognized by the terminating 0, not by newlines. Positive
literals emit their zero-based mapped index; negative literals emit the index
then INV (0x802). The program ORs each clause's literals as they arrive
(0x805), then ANDs the clause's result with the previous accumulated result
(0x804). Empty clauses emit ZERO (0x800); an empty CNF emits ONE (0x801).
A CNF needs at most three entries on the chip's 32-position evaluation stack.
It does not need scratch registers. The host validates the whole file first,
then streams words in bounded batches without allocating a full instruction
tape; memory is O(used variables + longest DIMACS input line + batch size).
The digest is checked again before FINISH to detect changes to the CNF.

For the example `(x1 OR NOT x2) AND x2`, after loading a two-variable
assignment, the stream is:

```text
D002 E000 E001 E802 E805 E001 E804 F000
```

The exact-mode version is identical except BEGIN is D802. For nonempty
clauses, a formula with L literal occurrences and N negative occurrences
uses 2L + N - 1 tokens. Empty clauses contribute two extra tokens each
in that formula; an entirely empty CNF uses one. For one million ordinary
three-literal clauses this is 5,999,999 to 8,999,999 tokens, not limited by
the RTL streaming instruction counter (there is none). The real USB bridge
and clock pacing are slower than a continuous 1 MHz ASIC clock and have not
been benchmarked on physical silicon.

## Reading results and limits

- Streaming: one candidate for up to 2,000 distinct variables; one token per
  accepted edge, without a clause/literal/instruction-count or cycle timeout
  in the RTL. The program remains in STREAM until FINISH or a reset/fault.
  True returns SAT, false returns UNKNOWN, **never** UNSAT.
- Exact: at most 12 variables and 64 compiled tokens. With FINISH the chip
  internally enumerates all assignments, seeded by the loaded pages. The
  worst-case post-FINISH cycle count is (tokens+1) × 2^n. The host advances
  idle cycles with VALID low, polling DONE and respecting that finite bound.
  Exhausted enumeration returns UNSAT. SAT may arrive earlier.
- SAT witness: the host reads each used bit with READ before starting a new
  query, remaps the vector to original DIMACS IDs, and independently evaluates
  the original CNF. It refuses to report an invalid witness or an unexpected
  result code. There is no implied SAT speedup or proof of correctness for
  all inputs from testing alone.

## Reproduce the RTL tests

From the repository root, with Icarus Verilog and Python installed:

```sh
mkdir -p build
iverilog -g2012 -s link_test -o build/usb_link.vvp sim/link.sv rtl/omega_core.v
python host/test_dimacs.py build/usb_link.vvp --output build/usb_dimacs_results.json
```

The test uses a simulated USB raw-REPL byte stream, executes the actual board
bridge, clocks the existing Verilog through its GPIO interface, and compares
the returned answers and witness with independent CNF evaluation. The recorded
[regression results](../host/test-results.json) cover SAT, UNSAT, UNKNOWN,
zero-variable cases, sparse IDs, both 1000-bit assignment pages, a 10,001-clause
stream with 2,000 variables and 33,999 actual tokens, and rejection of malformed
CNFs. A separate CPU-side parser/compiler check streamed one million clauses
(1,999,999 tokens); it was not a million-clause RTL or physical USB run.

Only RTL and software/transport framing were simulated here, not the USB
electrical bus, real RP2 firmware timing, final analog silicon or manufacture.

[board]: https://www.tinytapeout.com/guides/get-started-demoboard/
[etr]: https://www.tinytapeout.com/guides/get-started-demoboard-etr/
[sdk]: https://github.com/TinyTapeout/tt-micropython-firmware
