"""Check one completed size sweep and write per-run and aggregate CSVs."""

import csv
import re
import sys
from pathlib import Path
from statistics import mean

import pandas as pd


def read_run(path):
    group, size, layout, rep = path.stem.split("-")
    parallel, threads = map(int, layout.split("x"))
    log = path.with_suffix(".log").read_text()
    rows = int(re.search(r"Rows/model=([\d,]+)", log)[1].replace(",", ""))
    fits = re.findall(r"fit=([\d.]+)s, completed rounds=300", log)
    if (len(fits) != 4 or "Placement=compact, force_row_wise=True" not in log
            or "Auto-choosing" in log or f"parallel={parallel}, threads/model={threads}" not in log):
        raise ValueError(f"Unexpected training configuration or incomplete fits in {path.stem}")

    counts = {}
    with path.open() as file:
        for line in csv.reader(file, delimiter=";"):
            if not line or line[0].startswith("#"):
                continue
            value, _, event, _, coverage = line[:5]
            if float(coverage) != 100:
                raise ValueError(f"Incomplete counter coverage for {event} in {path}")
            counts[event.split(".")[-1]] = int(value)

    result = dict(group=group, size_m=int(size[:-1]), rows_per_model=rows,
                  parallel=parallel, threads=threads, repetition=int(rep[1:]),
                  batch_s=float(re.search(r"Training batch: ([\d.]+)s", log)[1]),
                  mean_fit_s=mean(map(float, fits)),
                  elapsed_s=counts["duration_time"] / 1e9,
                  cpu_s=(counts["user_time"] + counts["system_time"]) / 1e9,
                  instructions=counts["instructions"])
    if group == "core":
        result["cycles"] = counts["cycles"]
        result["ipc"] = counts["instructions"] / counts["cycles"]
    else:
        for source in ("lcl_l2", "int_cache", "ext_cache_local", "mem_io_local"):
            # Each retained row participates in four fits.
            result[f"{group}_{source}_per_million"] = counts[source] * 1e6 / (4 * rows)
    return result


directory = Path(sys.argv[1])
runs = pd.DataFrame(read_run(f) for f in sorted(directory.glob("*-r[123].csv")))
keys = ["size_m", "parallel", "threads"]
expected = {(size, p, 24 // p, group, rep)
            for size in (1, 5, 10) for p in (1, 2, 4)
            for group in ("core", "demand", "prefetch") for rep in (1, 2, 3)}
observed = set(runs[keys + ["group", "repetition"]].itertuples(index=False, name=None))
if observed != expected or len(runs) != len(expected):
    raise ValueError(f"Expected 81 unique runs, missing {expected - observed}")
if (runs.groupby("size_m").rows_per_model.nunique() != 1).any():
    raise ValueError("Inconsistent row counts within a dataset size")

# Nine timings per layout. Each counter-specific column averages three passes.
groups = runs.groupby(keys)
summary = groups.mean(numeric_only=True).drop(columns="repetition")
summary["batch_sd_s"] = groups.batch_s.std()
summary["models_per_min"] = 240 / summary.batch_s
summary["speedup"] = summary.groupby(level="size_m").batch_s.transform("first") / summary.batch_s
summary["batch_s_per_million"] = summary.batch_s * 1e6 / (4 * summary.rows_per_model)
summary["cpu_s_per_million"] = summary.cpu_s * 1e6 / (4 * summary.rows_per_model)
runs.to_csv(directory / "runs.csv", index=False)
summary.to_csv(directory / "summary.csv", float_format="%.8f")
print(summary[["batch_s", "batch_sd_s", "speedup", "cpu_s", "ipc"]].round(3))
