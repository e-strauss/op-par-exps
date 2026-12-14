#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
source ./cache-common.sh
models=4

# Four models each time. The 1x6 control keeps team size fixed vs 4x6.
profile ls_dmnd_fills_from_sys 1 24
profile ls_dmnd_fills_from_sys 2 12
profile ls_dmnd_fills_from_sys 4 6
profile ls_dmnd_fills_from_sys 1 6

# Reverse the order for the hardware prefetch pass.
profile ls_hw_pf_dc_fills 1 6
profile ls_hw_pf_dc_fills 4 6
profile ls_hw_pf_dc_fills 2 12
profile ls_hw_pf_dc_fills 1 24
