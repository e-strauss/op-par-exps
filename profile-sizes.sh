#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
export LC_ALL=C OMP_PROC_BIND=false
unset GOMP_CPU_AFFINITY OMP_PLACES
out="size-results-$(date +%Y%m%d-%H%M%S)"
mkdir "$out"
echo "Results in $out"

profile() {
    local group=$1 millions=$2 parallel=$3 rep=$4 events
    local file="$out/$group-${millions}M-${parallel}x$((24 / parallel))-r$rep"
    case "$group" in
        core) events="cycles,instructions,cache-references,cache-misses" ;;
        demand|prefetch)
            local source=ls_dmnd_fills_from_sys
            if [[ $group == prefetch ]]; then source=ls_hw_pf_dc_fills; fi
            events="instructions,$source.lcl_l2,$source.int_cache,$source.ext_cache_local,$source.mem_io_local"
            ;;
    esac

    echo "Running $file"
    perf stat -x ';' -o "$file.csv" -e "{$events}:u" -e duration_time,user_time,system_time \
        -- .venv/bin/python -u main.py --nrows "$((millions * 1000000))" \
            --models 4 --threads 24 --rounds 300 --parallel-folds "$parallel" \
            --force-row-wise --placement compact 2>&1 | tee "$file.log"
    if grep -q '<not' "$file.csv" || [[ $(grep -c 'completed rounds=300' "$file.log") != 4 ]]; then
        echo "Incomplete run: $file" >&2
        exit 1
    fi
}

# Each repetition starts in a fresh process. Rotate which layout runs first.
for rep in 1 2 3; do
    case $rep in
        1) layouts=(1 2 4); sizes=(1 5 10) ;;
        2) layouts=(2 4 1); sizes=(5 10 1) ;;
        3) layouts=(4 1 2); sizes=(10 1 5) ;;
    esac
    for group in core demand prefetch; do
        for millions in "${sizes[@]}"; do
            for parallel in "${layouts[@]}"; do
                profile "$group" "$millions" "$parallel" "$rep"
            done
        done
    done
done
