[![gds](https://github.com/PolloXDDD/OMEGA-ULTRA-INFINITY-SG13CMOS5L/actions/workflows/gds.yaml/badge.svg?branch=main)](https://github.com/PolloXDDD/OMEGA-ULTRA-INFINITY-SG13CMOS5L/actions/workflows/gds.yaml) [![docs](https://github.com/PolloXDDD/OMEGA-ULTRA-INFINITY-SG13CMOS5L/actions/workflows/docs.yaml/badge.svg?branch=main)](https://github.com/PolloXDDD/OMEGA-ULTRA-INFINITY-SG13CMOS5L/actions/workflows/docs.yaml)

# OMEGA ULTRA INFINITY — SG13CMOS5L

**Engineering port for TTIHP27a (submission deadline March 8, 2027).** This is a new design targeting IHP SG13CMOS5L, not a renamed SG13G2 mask. Before ordering, confirm the completed checks, exact source revision, 24-tile placement and actual integration clearance. No purchase or fabrication has been made.

## Design

- SG13CMOS5L 130 nm, 6 x 4 tiles (1,289.28 x 710.64 um), zero external analog user pins.
- One million actual Via3 intersections on 1,000 M3 rows and 1,000 M4 columns, with 16 separate driver feed cuts. M3/M4 conductor widths 290 nm; X/Y pitch 520/630 nm; 190 nm cuts. The 5L process lacks Metal5, and Tiny Tapeout reserves TopMetal1 for integration.
- Measured CMOS receiver and driver layouts derived from the **5L** PDK masters, with 1,000 protected row detectors, 126 select buffers and 21 banks. Unlike the previous build, the conventional PDN uses Metal4 power pins and no TopMetal1 drawing. The analog block is physically separate from the digital route.
- Original bounded Circuit-SAT RTL is retained unchanged, except integration module name; no claim of unlimited capacity or SAT speedup.

## Verified so far

- The initial official M3 spacing check identified 84 narrow gaps near the bank-select landings. The grid was translated +1,200 nm along X, keeping its size and connectivity. Independent KLayout 210 nm M3 spacing check: zero pairs. The corrected standalone front-end subsequently passed official DRC and strict LVS, and the extracted-device electrical job passed.
- [Independent standalone front-end geometry](reports/frontend_geometry.json): all 1,000,000 intersections, no missing/duplicate joints.
- [Process-specific common-mode capacitance study](reports/frontend_field.json): 3.886 pF substrate-only, 20.852 pF ideal lower reference, 34.593 pF with ideal lower and upper references at 10 nm resolution. No claim of extracted full-die capacitance.
- [Standalone polygon connectivity](reports/frontend_connectivity.json): 1,000 distinct receiver outputs and both input transistor gates per detector connected, 1,000 antenna clamps; the grid is isolated from both rails. This check does **not** yet establish full-chip capture destinations, DRC, LVS or electrical signoff.
- [All row destinations in the standalone front-end](reports/frontend_taps.csv), [actual standalone GDS.gz](reports/frontend.gds.gz) and [independent schematic CDL](reports/frontend.cdl). These are the analog-block verification inputs, not the top-level submission mask.

The workflow synthesizes and routes the digital block again in SG13CMOS5L, assembles and independently inspects both real masks, runs the official Tiny Tapeout checks and strict IHP deck jobs. The new process-specific ITF field solver and modal RC model, 5L extracted-device PSP characterization, SPEF loads, and all 21 routed-bank transient simulations are also required before the verified engineering candidate is materialized. The full-chip GDS/LEF/CDL/OAS and exact evidence are generated from this source and only published by the verified CI release job. The integrated verification is still pending, not fabricated silicon. Run [52376207374](https://github.com/PolloXDDD/OMEGA-ULTRA-INFINITY-SG13CMOS5L/actions/runs/52376207374) achieved zero global-route overflow but was cancelled at the five-hour job limit during detailed routing (106,915 initial violations, 6,650 at the last progress marker). The next revision rebalances routing-layer resources, re-spreads the resized placement, explicitly caps detailed routing at Metal4, and streams logs in real time. No integrated mask is considered qualified until all gates pass.

[Official Tiny Tapeout GDS viewer (after deployment)](https://polloxddd.github.io/OMEGA-ULTRA-INFINITY-SG13CMOS5L/) · [Digital protocol](docs/PROTOCOL.md) · [Reproduction guide](docs/REPRODUCE.md) · [TT IHP analog template](https://github.com/TinyTapeout/ttihp-analog-template) · [IHP PDK](https://github.com/IHP-GmbH/IHP-Open-PDK)

The earlier SG13G2 design is retained in its [separate repository](https://github.com/PolloXDDD/OMEGA-ULTRA-INFINITY/tree/136cf98d30b23dce207f3487390218b3e96d45f0). Its mask and electrical test results do not qualify this new process.
