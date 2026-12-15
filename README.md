# LightGBM cache experiments

Run one script at a time on the EPYC 7443P. Within a batch, all fits use
the same input and seed, share a dataframe, and request 300 rounds.
Layouts are concurrent fits × threads per fit. Input size is 5 million CSV
rows except in the size sweep.

| Script | Models per batch | Layouts |
| --- | ---: | --- |
| `./profile-cache.sh` | 4 | Original 1×24, 2×12, 4×6 and 1×6 control |
| `./profile-scaling.sh` | 24 | Unpinned 4×6, 6×4, 8×3 |
| `./profile-ccd.sh` | 4 | 2×3 on one CCD and 2×3 across two CCDs |
| `./profile-topology.sh` | 24 | Row-wise 4×6 unpinned, compact and spread, plus 8×3 compact |
| `./profile-sizes.sh` | 4 | 1M, 5M and 10M rows with compact 1×24, 2×12 and 4×6 |

The scaling sweep uses 24 models so every layout has a full final wave.
Compare batch times within each script. For different batch sizes, compare
models per second and fills per model. The `perf` counters include Python
startup and data preparation, while `Training batch` covers the executor
and fits.

The CCD test keeps one team on CPUs 0–2 and moves the other from 3–5
(shared L3) to 6–8 (separate L3). These CPU IDs are specific to this
machine. Each thread can move within its team's three-core mask. Check
`Cpus_allowed_list` in `/proc/<pid>/task/<tid>/status` during training
to verify native worker masks.

The topology sweep forces row-wise histogram construction for every fit.
The unpinned baseline can use both SMT siblings. All pinned layouts use
CPUs 0–23, one per physical core. Compact teams get consecutive CPUs,
with one six-thread team or two three-thread teams per CCD. Spread teams
take every fourth CPU, covering all four CCDs per team. Compare compact
and spread 4×6 to hold the core set and team size fixed.

Each script writes paired `.csv` counters and `.log` training output to a
timestamped directory. Demand fills and hardware prefetches are measured
in separate passes.

## Dataset size sweep

Run `./profile-sizes.sh`, then use the printed output directory in place
of `size-results-...` below.

```bash
.venv/bin/python summarize-sizes.py size-results-...
uv run --no-sync --with matplotlib==3.10.7 plot-sizes.py size-results-...
```

The sweep forces row-wise construction. Compact teams get CPUs 0–23,
0–11 and 12–23, or four consecutive groups of six. Each size uses the
first N input rows before filtering. The order of sizes and layouts rotates
over three repetitions. Each counter group (core, demand or prefetch)
runs in a separate process, for 81 batches in total.

`runs.csv` contains individual measurements. In `summary.csv` each batch
time and its sample standard deviation use nine runs. IPC and each fill
source use the three runs that measured those events. Speedup divides
the mean 1×24 training time by the layout's mean at the same size.
Per-million metrics divide by the number of retained rows across four
models, in millions. Memory/I/O fill counts do not measure DRAM bytes.
