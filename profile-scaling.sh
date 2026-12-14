#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
source ./cache-common.sh

# Same work and 24 threads throughout. Each layout has a whole number of waves.
models=24
profile ls_dmnd_fills_from_sys 4 6
profile ls_dmnd_fills_from_sys 6 4
profile ls_dmnd_fills_from_sys 8 3

profile ls_hw_pf_dc_fills 8 3
profile ls_hw_pf_dc_fills 6 4
profile ls_hw_pf_dc_fills 4 6
