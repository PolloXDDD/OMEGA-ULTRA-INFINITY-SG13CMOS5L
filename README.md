[![Verified GDS](https://github.com/PolloXDDD/OMEGA-ULTRA-INFINITY-SG13CMOS5L/actions/workflows/materialize-verified.yaml/badge.svg?branch=main)](https://github.com/PolloXDDD/OMEGA-ULTRA-INFINITY-SG13CMOS5L/actions/runs/52451841958) [![docs](https://github.com/PolloXDDD/OMEGA-ULTRA-INFINITY-SG13CMOS5L/actions/workflows/docs.yaml/badge.svg?branch=main)](https://github.com/PolloXDDD/OMEGA-ULTRA-INFINITY-SG13CMOS5L/actions/workflows/docs.yaml)

# OMEGA ULTRA INFINITY — SG13CMOS5L

![Verified SG13CMOS5L GDS layout](figures/omega_cmos5l.png)

[Open the official Tiny Tapeout 3D viewer](https://polloxddd.github.io/OMEGA-ULTRA-INFINITY-SG13CMOS5L/).

**Engineering port for TTIHP27a (submission deadline March 8, 2027).** This is a new design targeting IHP SG13CMOS5L, not a renamed SG13G2 mask. Before ordering, confirm the completed checks, exact source revision, 24-tile placement and actual integration clearance.

## Design

- SG13CMOS5L 130 nm, 6 x 4 tiles (1,289.28 x 710.64 um), zero external analog user pins.
- One million actual Via3 intersections on 1,000 M3 rows and 1,000 M4 columns, with 16 separate driver feed cuts. M3/M4 conductor widths 290 nm; X/Y pitch 520/630 nm; 190 nm cuts. The 5L process lacks Metal5, and Tiny Tapeout reserves TopMetal1 for integration.
- Measured CMOS receiver and driver layouts derived from the **5L** PDK masters, with 1,000 protected row detectors, 126 select buffers and 21 banks. Unlike the previous build, the conventional PDN uses Metal4 power pins and no TopMetal1 drawing. The analog block is physically separate from the digital route.
- Original bounded Circuit-SAT RTL is retained unchanged, except integration module name; no claim of unlimited capacity.

## Verified engineering candidate

| Integrated verification | Result |
|---|---|
| M3/M4 grid and Via3 joints | 1,000 × 1,000; 1,000,000 unique intersections |
| Polygon-only trace | 1,000 distinct receiver-to-FF paths; 20,390 probes |
| OpenROAD detailed routing | Zero violations, no reserved TopMetal1 |
| IHP rules | Main DRC, maximal, antenna: zero markers; strict LVS passed |
| Tiny Tapeout | Official precheck and viewer passed |
| Routed-bank simulations (1.08 V, 125 °C, 1 MHz) | 21 banks, 2,000/2,000 correct captures; maximum D slew 1.500 ns < 2.5074 ns |
| Scope | Simulated engineering candidate; final assembled die density, EM/IR and measured silicon not qualified |

[GDS](gds/tt_um_polloxddd_omega_cmos5l.gds) · [OASIS](oasis/tt_um_polloxddd_omega_cmos5l.oas) · [LEF](lef/tt_um_polloxddd_omega_cmos5l.lef) · [CDL](netlist/tt_um_polloxddd_omega_cmos5l.cdl) · [Electric evidence](reports/electrical/bank-results.json) · [Exact release and hashes](reports/assembled/release.json) · [Verified source run](https://github.com/PolloXDDD/OMEGA-ULTRA-INFINITY-SG13CMOS5L/actions/runs/52446165883).



- The initial official M3 spacing check identified 84 narrow gaps near the bank-select landings. The grid was translated +1,200 nm along X, keeping its size and connectivity. Independent KLayout 210 nm M3 spacing check: zero pairs. The corrected standalone front-end subsequently passed official DRC and strict LVS, and the extracted-device electrical job passed.
- [Independent standalone front-end geometry](reports/frontend_geometry.json): all 1,000,000 intersections, no missing/duplicate joints.
- [Process-specific common-mode capacitance study](reports/frontend_field.json): 3.886 pF substrate-only, 20.852 pF ideal lower reference, 34.593 pF with ideal lower and upper references at 10 nm resolution. No claim of extracted full-die capacitance.
- [Standalone polygon connectivity](reports/frontend_connectivity.json): 1,000 distinct receiver outputs and both input transistor gates per detector connected, 1,000 antenna clamps; the grid is isolated from both rails. This check does **not** yet establish full-chip capture destinations, DRC, LVS or electrical signoff.
- [All row destinations in the standalone front-end](reports/frontend_taps.csv), [actual standalone GDS.gz](reports/frontend.gds.gz) and [independent schematic CDL](reports/frontend.cdl). These are the analog-block verification inputs, not the top-level submission mask.

The workflow synthesizes and routes the digital block again in SG13CMOS5L, assembles and independently inspects both real masks, runs the official Tiny Tapeout checks and strict IHP deck jobs. The new process-specific ITF field solver and modal RC model, 5L extracted-device PSP characterization, SPEF loads, and all 21 routed-bank transient simulations are also required before the verified engineering candidate is materialized. The full-chip GDS/LEF/CDL/OAS and exact evidence are generated from this source and materialized only after verification of the exact source artifacts. The integrated engineering verification completed in run 52446165883; measured silicon and final die integration remain unqualified. Run [52376207374](https://github.com/PolloXDDD/OMEGA-ULTRA-INFINITY-SG13CMOS5L/actions/runs/52376207374) achieved zero global-route overflow but was cancelled at the five-hour job limit during detailed routing (106,915 initial violations, 6,650 at the last progress marker). The next revision rebalances routing-layer resources, re-spreads the resized placement, explicitly caps detailed routing at Metal4, and streams logs in real time. Run [52424742375](https://github.com/PolloXDDD/OMEGA-ULTRA-INFINITY-SG13CMOS5L/actions/runs/52424742375) then completed the detailed route with **zero OpenROAD violations** and no TopMetal1 wiring. The recovered route artifact is hash-verified, and the RC extraction failure was traced to the target of the official CMOS5L OpenRCX symlink being omitted by sparse checkout. The next revision restores the exact routed files only when all design inputs match, checks the official model digest, and runs new RC extraction and full independent sign-off. The preliminary OpenROAD antenna report flagged 160 nets; the full-chip IHP antenna deck subsequently passed with zero markers. An independent assembled polygon trace identified one short at `sense_n[25]`: an M1 signal in the digital margin touched an analog VGND row extension. The assembly ECO removes only that row's 2.88 µm bridge; the same-net buses and remaining 169 cross-boundary bridges remain in place. A fresh polygon-only extraction verified all 1,000 distinct receiver-to-sampling-DFF paths and both gates of each detector, isolated mesh and supplies, and all 45 external pins (20,390 probes); it did not waive any check. Official Tiny Tapeout precheck and strict full-chip LVS passed in [run 52436824924](https://github.com/PolloXDDD/OMEGA-ULTRA-INFINITY-SG13CMOS5L/actions/runs/52436824924). Independent reads of the original IHP main DRC and antenna marker databases report zero items; their CI reporting step lacked the Python KLayout reader. The published official viewer serves an OAS with SHA-256 bec3cd2a2b8b44907964c2fe23172d7e2a46981a4e86eb58153a88774b741208, matching the packaged OAS byte-for-byte. The bank SPICE driver now selects the 5L PDK's only diode corner, dio_tt, alongside slow MOS at 1.08 V and 125 C. The official maximal DRC marker database also contains zero items. Run 52441736319 successfully finished fifteen bank simulations with the unchanged extracted loading; four banks aborted numerically with `Timestep too small`, leaving two banks unrun in their groups. The bank runner now uses a pinned ngspice-47 build with explicit numerical-only solver/time-step retries, unchanged circuit values, temperature, voltage, tolerances and electrical assertions. Every accepted run must preserve the entire 6.16 µs waveform and pass the same independent capture/slew checks. The repeated sign-off and all 21 bank simulations passed in run 52446165883.

[Official Tiny Tapeout GDS viewer](https://polloxddd.github.io/OMEGA-ULTRA-INFINITY-SG13CMOS5L/) · [Digital protocol](docs/PROTOCOL.md) · [Reproduction guide](docs/REPRODUCE.md) · [TT IHP analog template](https://github.com/TinyTapeout/ttihp-analog-template) · [IHP PDK](https://github.com/IHP-GmbH/IHP-Open-PDK)

The earlier SG13G2 design is retained in its [separate repository](https://github.com/PolloXDDD/OMEGA-ULTRA-INFINITY/tree/136cf98d30b23dce207f3487390218b3e96d45f0). Its mask and electrical test results do not qualify this new process.

## Computer-to-chip USB interface

[DIMACS CNF loader, pin map, USB connection and RTL test guide](docs/USB_DIMACS.md) · [Python host program](host/omega_dimacs.py) · [End-to-end RTL simulation results](host/test-results.json).
