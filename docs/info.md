## How it works

OMEGA ULTRA INFINITY is an experimental 130 nm SG13CMOS5L custom mixed-signal macro. A passive 1000 by 1000 connected metal network (M3 rows, M4 columns, Via3 intersections) is electrically driven by a CMOS step driver. Each row reaches a protected CMOS receiver; 21 banks sample the 1000 detector outputs. All external user IO is digital. The digital Circuit-SAT core evaluates bounded Boolean programs and stores two 1000-bit assignment pages. A settled passive mesh is one conductor, not 1000 independent random variables.

## How to test

After fabrication and review of electrical limits, start with a 1 MHz clock, a stable precharged driver and reset asserted for at least two rising edges. The controller accepts a 16-bit word using uio_in (upper 8 bits) and ui_in (lower 8 bits), with uio[7] as valid. It reports ready, SAT/UNSAT/indeterminate, done, fault, readback, drive and sampling status. See PROTOCOL.md for command encoding, witness checking and limits. The simulations and circuit verification are design evidence, not fabricated silicon or proof of a general SAT speedup.

## External hardware

A synchronous digital controller connected to the Tiny Tapeout user pins; no external analog pin or bias connection. Follow the board's approved supply and clock limits.
