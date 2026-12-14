import argparse
import os
from concurrent.futures import ThreadPoolExecutor
from time import perf_counter

import numpy as np
import pandas as pd
from lightgbm import LGBMRegressor


FEATURES = [
    "pickup_longitude",
    "pickup_latitude",
    "dropoff_longitude",
    "dropoff_latitude",
    "passenger_count",
]
TARGET = "fare_amount"


def train_model(X_train, y_train, rounds, threads, force_row_wise=False):
    model = LGBMRegressor(
        n_estimators=rounds,
        learning_rate=0.05,
        random_state=42,
        n_jobs=threads,
        device_type="cpu",
        force_row_wise=force_row_wise,
    )

    start = perf_counter()
    model.fit(X_train, y_train)
    elapsed = perf_counter() - start
    return elapsed, model.n_estimators_


def cpu_groups(placement, parallel, threads):
    # EPYC 7443P: CPUs 0-23 are distinct cores, six consecutive IDs per CCD.
    if placement == "unpinned":
        return []
    if placement in ("same-ccd", "split-ccd"):
        if (parallel, threads) != (2, 6):
            raise ValueError(f"{placement} requires two teams of three threads")
        second = (3, 4, 5) if placement == "same-ccd" else (6, 7, 8)
        return [(0, 1, 2), second]
    if placement == "compact" and threads == 24 and parallel in (1, 2, 4, 8):
        size = threads // parallel
        return [tuple(range(i, i + size)) for i in range(0, 24, size)]
    if placement == "spread" and (parallel, threads) == (4, 24):
        return [tuple(range(i, 24, 4)) for i in range(4)]
    raise ValueError("compact requires 1x24, 2x12, 4x6 or 8x3, spread requires 4x6")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--data", default="./data/train-original.csv")
    parser.add_argument("--nrows", type=int, default=1_000_000)
    parser.add_argument("--threads", type=int, default=24,
                        help="Total CPU thread budget across concurrent fits")
    parser.add_argument("--rounds", type=int, default=300)
    parser.add_argument("--models", type=int, default=4)
    parser.add_argument("--parallel-folds", type=int, choices=[1, 2, 4, 6, 8], default=1)
    parser.add_argument("--placement", default="unpinned",
                        choices=["unpinned", "same-ccd", "split-ccd", "compact", "spread"])
    parser.add_argument("--force-row-wise", action="store_true")
    args = parser.parse_args()

    if args.models < args.parallel_folds:
        parser.error("--models must be >= --parallel-folds")
    if args.threads < args.parallel_folds:
        parser.error("--threads must be >= --parallel-folds")

    threads_per_model = args.threads // args.parallel_folds

    try:
        masks = cpu_groups(args.placement, args.parallel_folds, args.threads)
    except ValueError as error:
        parser.error(str(error))
    worker_init = None
    if masks:
        groups = iter(masks)

        def pin_worker():
            # Set the mask before the first fit creates its OpenMP workers.
            cpus = next(groups)
            os.sched_setaffinity(0, cpus)
            if os.sched_getaffinity(0) != set(cpus):
                raise RuntimeError(f"Could not use all CPUs in {cpus}")
            print(f"Worker CPUs: {cpus}", flush=True)

        worker_init = pin_worker

    start = perf_counter()
    df = pd.read_csv(
        args.data,
        usecols=FEATURES + [TARGET],
        dtype=np.float32,
        nrows=args.nrows,
    )
    df = df.replace([np.inf, -np.inf], np.nan).dropna()
    df = df.loc[(df[TARGET] > 0) & (df[TARGET] < 500)]

    X_train = df[FEATURES]
    y_train = df[TARGET]

    print(f"Read + preparation: {perf_counter() - start:.3f}s")
    print(f"Placement={args.placement}, force_row_wise={args.force_row_wise}")
    print(
        f"Rows/model={len(X_train):,}, features={X_train.shape[1]}, "
        f"models={args.models}, parallel={args.parallel_folds}, "
        f"threads/model={threads_per_model}",
        flush=True,
    )

    start = perf_counter()
    with ThreadPoolExecutor(max_workers=args.parallel_folds, initializer=worker_init) as executor:
        futures = [
            executor.submit(
                train_model, X_train, y_train, args.rounds, threads_per_model,
                args.force_row_wise,
            )
            for _ in range(args.models)
        ]
        results = [future.result() for future in futures]

    print(f"Training batch: {perf_counter() - start:.3f}s", flush=True)
    for i, (elapsed, rounds) in enumerate(results, start=1):
        print(f"Model {i}: fit={elapsed:.3f}s, completed rounds={rounds}")


if __name__ == "__main__":
    main()
