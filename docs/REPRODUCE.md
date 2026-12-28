# Reproduction: SG13CMOS5L only

The SG13G2 layout is not a valid input for this process. This independent port uses the public IHP Open-PDK CMOS5L tree and the official Tiny Tapeout 27a analog template. See the exact revision pins in config/versions.env.

The local front-end geometry is generated with KLayout Python, then re-read by gdstk and independently extracted by KLayout LayoutToNetlist. The full chip is synthesized and routed anew with the 5L standard-cell GDS, LEF, Liberty, and transistor models. No previous SG13G2 route or GDS is used.

```sh
source config/versions.env
export PDK_ROOT=/path/to/IHP-Open-PDK TT_TOOLS=/path/to/tt-support-tools
python3 -m pip install -r config/verification-requirements.txt
make front
make rtl
make synth
make route
make assemble
make audit
```

The GitHub Actions workflow reproduces these steps and only invokes the official custom GDS packager on the newly assembled and audited macro. Official precheck and device-level LVS/DRC are required before a release candidate can be materialized to main. The official viewer deploys only after successful GDS packaging with Pages enabled.

The unfilled block's density is diagnostic. TopMetal1 is reserved by Tiny Tapeout; actual die fill, neighboring macros, assembly, EM/IR and full mixed-signal PVT checks remain separate. Neither the digital equivalence tests nor a clean macro deck certify computational acceleration or fabricated hardware.
