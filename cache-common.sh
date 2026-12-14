# Shared by the cache profiling scripts. Each script sets its batch size.
export LC_ALL=C
profile_args=()
out="cache-results-$(date +%Y%m%d-%H%M%S)"
mkdir "$out"
echo "Results in $out"

profile() {
    local event=$1 parallel=$2 threads=$3 placement=${4:-}
    local file="$out/$event-${parallel}x${threads}${placement:+-$placement}"
    local extra=("${profile_args[@]}")
    if [[ -n $placement ]]; then
        extra+=(--placement "$placement")
    fi
    echo "Profiling $event with $parallel concurrent fits x $threads threads $placement"

    # Keep all four fill sources and instructions on the PMU together.
    perf stat -x ';' -o "$file.csv" \
        -e "{instructions,$event.lcl_l2,$event.int_cache,$event.ext_cache_local,$event.mem_io_local}:u" \
        -e duration_time,user_time,system_time \
        -- .venv/bin/python -u main.py \
            --nrows 5000000 --rounds 300 --models "$models" \
            --threads "$((parallel * threads))" --parallel-folds "$parallel" "${extra[@]}" \
        2>&1 | tee "$file.log"
    if grep -q '<not' "$file.csv"; then
        echo "Missing counters in $file.csv" >&2
        exit 1
    fi
}
