#!/usr/bin/env bash
set -euo pipefail
top=tt_um_polloxddd_omega_cmos5l
out=reports/assembled
mkdir -p "$out"
python3 phys/metrology.py "gds/$top.gds" "oasis/$top.oas" --output "$out/geometry.json"
python3 phys/compare.py "gds/$top.gds" "oasis/$top.oas" "$out/streams.json"
for f in "gds/$top.gds" "oasis/$top.oas"; do
  ext=${f##*.}
  python3 phys/trace.py "$f" "$out/$ext" --net-dir build
done
cmp "$out/gds/taps.csv" "$out/oas/taps.csv"
sha256sum "gds/$top.gds" "oasis/$top.oas" "lef/$top.lef" "netlist/$top.cdl" >"$out/streams.sha256"
