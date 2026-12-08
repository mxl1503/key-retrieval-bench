#!/usr/bin/env python3
"""Run all latency-vs-time experiments.

Sweeps algorithm × latency × file count with everything else fixed.
Run from the project root:

    python experiments/latency_vs_time/run_all_n10.py
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parents[2] / "src"))

from orchestrator.config import ExperimentConfig, KeyMode
from orchestrator.results import write_results
from orchestrator.runner import ExperimentError, run_experiment

# ── experiment dimensions ──────────────────────────────────────────────────────

ALGORITHMS: list[tuple[str, int]] = [
    ("AES-256-GCM", 32),
    ("AES-256-CBC-ESSIV", 32),
    ("AES-256-XTS", 64),
]
LATENCIES: list[int] = [0, 10, 25, 50, 100, 200]
FILE_COUNTS: list[int] = [10, 50, 100]

# ── fixed parameters ───────────────────────────────────────────────────────────

NUM_WORKERS = 16
SEED = 42
OUTPUT_DIR = "experiments/latency_vs_time/results"
SERVER_URL = "http://localhost:8000"
REPEATS = 10  # runs per combination (for error bars)

# ──────────────────────────────────────────────────────────────────────────────


def main() -> int:
    combinations = [
        (algorithm, key_size, latency_ms, num_files)
        for algorithm, key_size in ALGORITHMS
        for latency_ms in LATENCIES
        for num_files in FILE_COUNTS
    ]
    total = len(combinations) * REPEATS
    done = 0
    failed = 0

    print(
        f"Running {len(combinations)} combinations × {REPEATS} repeats = {total} runs\n"
    )

    for algorithm, key_size, latency_ms, num_files in combinations:
        label = f"{algorithm:20s}  {latency_ms:>3}ms  {num_files:>3} files"

        for repeat in range(1, REPEATS + 1):
            done += 1
            print(
                f"[{done:>3}/{total}] {label}  (repeat {repeat}/{REPEATS}) ... ",
                end="",
                flush=True,
            )

            config = ExperimentConfig(
                server_url=SERVER_URL,
                algorithm=algorithm,
                key_mode=KeyMode.UNIQUE,
                key_size=key_size,
                num_files=num_files,
                num_workers=NUM_WORKERS,
                latency_ms=latency_ms,
                seed=SEED,
                output_dir=OUTPUT_DIR,
            )

            try:
                result = run_experiment(config)
                write_results(result)
                ok = sum(1 for r in result.records if r.success)
                avg_key = (
                    sum(r.key_retrieval_ms for r in result.records if r.success) / ok
                    if ok
                    else 0.0
                )
                print(f"ok  ({ok}/{num_files} files, avg key {avg_key:.0f}ms)")
            except ExperimentError as e:
                print(f"FAILED: {e}")
                failed += 1

    print(f"\nFinished: {total - failed}/{total} runs succeeded.")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
