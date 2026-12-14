#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
source ./cache-common.sh

# Let the OpenMP workers inherit their Python worker's three-core mask.
export OMP_PROC_BIND=false
unset GOMP_CPU_AFFINITY OMP_PLACES
models=4
profile ls_dmnd_fills_from_sys 2 3 same-ccd
profile ls_dmnd_fills_from_sys 2 3 split-ccd

profile ls_hw_pf_dc_fills 2 3 split-ccd
profile ls_hw_pf_dc_fills 2 3 same-ccd
