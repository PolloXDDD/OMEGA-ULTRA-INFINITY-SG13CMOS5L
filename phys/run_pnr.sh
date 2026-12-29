#!/usr/bin/env bash
set -euo pipefail
for phase in "$@"; do
    echo "::group::OpenROAD $phase ($(date -u +%FT%TZ))"
    PHASE="$phase" stdbuf -oL -eL openroad -no_init -exit -threads "${THREADS:-4}" phys/pnr.tcl 2>&1 | tee build/"$phase".log
    echo "::endgroup::"
done
