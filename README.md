# LightGBM cache experiments

Run one script at a time on the EPYC 7443P. Each fit uses the same input
and seed, reads from a shared dataframe prepared from 5 million CSV rows,
and requests 300 rounds. Layouts are concurrent fits × threads per fit.

| Script | Models per batch | Layouts |
| --- | ---: | --- |
| `./profile-cache.sh` | 4 | Original 1×24, 2×12, 4×6 and 1×6 control |
| `./profile-scaling.sh` | 24 | Unpinned 4×6, 6×4, 8×3 |
| `./profile-ccd.sh` | 4 | 2×3 on one CCD and 2×3 across two CCDs |
| `./profile-topology.sh` | 24 | Row-wise 4×6 unpinned, compact and spread, plus 8×3 compact |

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
in separate passes, with the layout order reversed for the second pass.
