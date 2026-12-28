#!/usr/bin/env bash
set -eu
base=${PDK_ROOT:?}/ihp-sg13cmos5l/libs.tech/klayout/tech
kind=$1
file=$(realpath "$2")
out=$(realpath -m "$3")
mkdir -p "$(dirname "$out")"
args=(-rd input="$file" -rd run_mode=deep -rd threads="${THREADS:-3}")
case $kind in
 drc) deck="$base/drc/ihp-sg13cmos5l.drc";;
 maximal) deck="$base/drc/rule_decks/sg13cmos5l_maximal.drc"; args+=(-rd log="$out.progress");;
 antenna|density) deck="$base/drc/rule_decks/$kind.drc";;
 lvs)
    deck="$base/lvs/sg13cmos5l.lvs"
    args+=(-rd schematic="$(realpath "$4")" -rd target_netlist="$out.extracted.cir")
    args+=(-rd report="$out.lvsdb")
    ;;
 *) exit 2 ;;
esac
if [[ $kind != lvs ]]; then args+=(-rd report="$out.lyrdb"); fi
klayout -b -r "$deck" "${args[@]}" >"$out.log" 2>&1 || { tail -30 "$out.log"; exit 1; }
if [[ $kind == lvs ]]; then
    tail -10 "$out.log"
    grep -Fq 'Netlists match.' "$out.log"
else
    python3 phys/markers.py "$out.lyrdb"
fi
