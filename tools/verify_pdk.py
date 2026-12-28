#!/usr/bin/env python3
"""Verify the actual SG13CMOS5L mask layer names against Tiny Tapeout's whitelist."""
import os,sys
from pathlib import Path
import gdstk
pre=Path(os.environ["TT_TOOLS"])/"precheck"
sys.path.insert(0,str(pre))
from tech_data import valid_layers,lyp_filename
from klayout_tools import parse_lyp_layers
pdk="ihp-sg13cmos5l"
lyp=Path(os.environ["PDK_ROOT"])/pdk/"libs.tech/klayout/tech"/lyp_filename[pdk]
definitions=parse_lyp_layers(str(lyp),False)
allowed=set()
for name in valid_layers[pdk]:
    if isinstance(name,str):
        x=definitions[name];allowed.add((x.layer,x.data_type))
    else:allowed.add(name)
lib=gdstk.read_gds(sys.argv[1])
used=lib.layers_and_datatypes()|lib.layers_and_texttypes()
illegal=sorted(used-allowed)
if illegal:raise ValueError(f"TT SG13CMOS5L illegal layer pairs: {illegal}")
print("Verified",len(used),"SG13CMOS5L layer pairs; no reserved drawing layers")
