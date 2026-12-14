#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
source ./cache-common.sh

export OMP_PROC_BIND=false
unset GOMP_CPU_AFFINITY OMP_PLACES
models=24
profile_args=(--force-row-wise)

# Same 24 physical cores for all pinned layouts. Unpinned can also use SMT.
profile ls_dmnd_fills_from_sys 4 6 unpinned
profile ls_dmnd_fills_from_sys 4 6 compact
profile ls_dmnd_fills_from_sys 4 6 spread
profile ls_dmnd_fills_from_sys 8 3 compact

profile ls_hw_pf_dc_fills 8 3 compact
profile ls_hw_pf_dc_fills 4 6 spread
profile ls_hw_pf_dc_fills 4 6 compact
profile ls_hw_pf_dc_fills 4 6 unpinned
