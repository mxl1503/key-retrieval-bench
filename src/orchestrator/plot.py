"""Visualisation for encryption benchmark results.

Reads paired *_results.csv + *_config.json files from a results directory
and produces matplotlib plots.
"""

from __future__ import annotations

import csv
import json
import math
from collections import defaultdict
from pathlib import Path

import matplotlib

matplotlib.use("Agg")  # headless-safe backend (prevents macOS GUI backend crashes)
import matplotlib.pyplot as plt


def load_runs(results_dir: str | Path) -> list[dict]:
    """Load all experiment runs from a results directory.

    Scans for paired ``<run_id>_results.csv`` + ``<run_id>_config.json``
    files and computes timing aggregates across all successful records.

    Args:
        results_dir: Directory containing result pairs written by
            :func:`orchestrator.results.write_results`.

    Returns:
        List of dicts, one per run, each containing:
            ``latency_ms``, ``algorithm``, ``key_mode``, ``num_files``,
            ``num_workers``, ``encrypt_wall_time_ms``, ``decrypt_wall_time_ms``,
            ``mean_encrypt_ms``, ``mean_decrypt_ms``, ``mean_key_retrieval_ms``.
        Runs with no successful records are excluded.
    """
    results_dir = Path(results_dir)
    runs: list[dict] = []

    configs_path = results_dir / "configs.json"
    if configs_path.exists():
        all_configs = json.loads(configs_path.read_text()).items()
    else:
        all_configs = (
            (p.stem.removesuffix("_config"), json.loads(p.read_text()))
            for p in sorted(results_dir.glob("*_config.json"))
        )

    for run_id, config in all_configs:
        csv_path = results_dir / f"{run_id}_results.csv"
        if not csv_path.exists():
            continue

        encrypt_times: list[float] = []
        decrypt_times: list[float] = []
        key_times: list[float] = []
        with open(csv_path, newline="") as f:
            for row in csv.DictReader(f):
                if row.get("success", "True") == "True":
                    encrypt_times.append(float(row["encrypt_ms"]))
                    decrypt_times.append(float(row["decrypt_ms"]))
                    key_times.append(float(row["key_retrieval_ms"]))

        if not decrypt_times:
            continue

        n = len(decrypt_times)
        runs.append(
            {
                "latency_ms": int(config.get("latency_ms", 0)),
                "algorithm": config.get("algorithm", "unknown"),
                "key_mode": config.get("key_mode", "unknown"),
                "num_files": int(config.get("num_files", n)),
                "num_workers": int(config.get("num_workers", 1)),
                "wall_time_ms": float(config.get("wall_time_ms", 0.0)),
                "encrypt_wall_time_ms": float(config.get("encrypt_wall_time_ms", 0.0)),
                "decrypt_wall_time_ms": float(config.get("decrypt_wall_time_ms", 0.0)),
                "mean_encrypt_ms": sum(encrypt_times) / n,
                "mean_decrypt_ms": sum(decrypt_times) / n,
                "mean_key_retrieval_ms": sum(key_times) / n,
            }
        )

    return runs


def plot_parallelism_vs_time(
    results_dir: str | Path,
    output_dir: str | Path | None = None,
    latency_ms: int = 0,
    file_size_bytes: int | None = None,
) -> list[Path]:
    """Plot wall-clock time vs. number of parallel workers.

    Produces a single PNG with one line per cipher algorithm showing how
    encryption + decryption phase wall times change as client-side parallelism
    increases.
    Latency and file size are fixed (filtered by ``latency_ms`` and
    optionally ``file_size_bytes``).

    Args:
        results_dir:     Directory containing paired CSV + JSON result files.
        output_dir:      Where to save the PNG. Defaults to ``results_dir``.
        latency_ms:      Only include runs with this latency value (default 0).
        file_size_bytes: If given, only include runs with this file size.

    Returns:
        List containing the saved PNG path, or empty if no data found.
    """
    results_dir = Path(results_dir)
    output_dir = Path(output_dir) if output_dir is not None else results_dir
    output_dir.mkdir(parents=True, exist_ok=True)

    runs = [r for r in load_runs(results_dir) if r["latency_ms"] == latency_ms]
    if file_size_bytes is not None:
        runs = [r for r in runs if r.get("file_size_bytes") == file_size_bytes]
    if not runs:
        return []

    # Group: algorithm -> num_workers -> dict of metric -> list of samples
    grouped: dict[str, dict[int, dict[str, list[float]]]] = defaultdict(
        lambda: defaultdict(lambda: defaultdict(list))
    )
    for run in runs:
        w = run["num_workers"]
        alg = run["algorithm"]
        grouped[alg][w]["encrypt_wall_time_ms"].append(run["encrypt_wall_time_ms"])
        grouped[alg][w]["decrypt_wall_time_ms"].append(run["decrypt_wall_time_ms"])
        grouped[alg][w]["mean_key_retrieval_ms"].append(run["mean_key_retrieval_ms"])
        grouped[alg][w]["mean_encrypt_ms"].append(run["mean_encrypt_ms"])
        grouped[alg][w]["mean_decrypt_ms"].append(run["mean_decrypt_ms"])

    metrics = [
        (
            "encrypt_wall_time_ms",
            "Encryption Phase Wall-Clock Time (ms)",
            "parallelism_encrypt_wall.png",
        ),
        (
            "decrypt_wall_time_ms",
            "Decryption Phase Wall-Clock Time (ms)",
            "parallelism_decrypt_wall.png",
        ),
        (
            "mean_key_retrieval_ms",
            "Mean Key Retrieval Time per File (ms)",
            "parallelism_key_retrieval.png",
        ),
        (
            "mean_encrypt_ms",
            "Mean Encrypt Time per File (ms)",
            "parallelism_encrypt.png",
        ),
        (
            "mean_decrypt_ms",
            "Mean Decrypt Time per File (ms)",
            "parallelism_decrypt.png",
        ),
    ]

    saved: list[Path] = []
    colors = plt.rcParams["axes.prop_cycle"].by_key()["color"]
    suffix = f" ({latency_ms}ms latency)" if latency_ms else " (no latency)"

    for metric_key, ylabel, filename in metrics:
        fig, ax = plt.subplots()

        for i, (algorithm, worker_map) in enumerate(sorted(grouped.items())):
            workers = sorted(worker_map.keys())
            means, stds = [], []
            for w in workers:
                samples = worker_map[w][metric_key]
                mean = sum(samples) / len(samples)
                std = math.sqrt(sum((x - mean) ** 2 for x in samples) / len(samples))
                means.append(mean)
                stds.append(std)

            ax.errorbar(
                workers,
                means,
                yerr=stds,
                marker="o",
                capsize=4,
                color=colors[i % len(colors)],
                label=algorithm,
            )

        ax.set_xlabel("Number of Parallel Workers")
        ax.set_ylabel(ylabel)
        ax.set_title(f"{ylabel} vs. Parallelism{suffix}")
        ax.legend(title="Algorithm")
        ax.grid(True)

        fig.tight_layout()
        out_path = output_dir / filename
        fig.savefig(out_path)
        plt.close(fig)
        saved.append(out_path)

    return saved


def _mean_std(samples: list[float]) -> tuple[float, float]:
    mean = sum(samples) / len(samples)
    std = math.sqrt(sum((x - mean) ** 2 for x in samples) / len(samples))
    return mean, std


_BREAKDOWN_COMPONENTS = [
    ("mean_key_retrieval_ms", "Mean Key Retrieval Time per File (ms)", "key_retrieval"),
    ("mean_encrypt_ms", "Mean Encrypt Time per File (ms)", "encrypt"),
    ("mean_decrypt_ms", "Mean Decrypt Time per File (ms)", "decrypt"),
]


def plot_latency_vs_time(
    results_dir: str | Path,
    output_dir: str | Path | None = None,
) -> list[Path]:
    """Plot wall-clock time vs. simulated network latency, plus a component breakdown.

    Produces per-algorithm wall-clock plots for each phase:
    - ``latency_vs_time_encrypt_wall_<alg>.png``: encryption wall-clock time vs. latency
    - ``latency_vs_time_decrypt_wall_<alg>.png``: decryption wall-clock time vs. latency

    Also produces one plot per mean per-file component:
    - key retrieval, encrypt, decrypt (from the per-record CSV timings).

    Args:
        results_dir: Directory containing paired CSV + JSON result files.
        output_dir:  Where to save the PNGs. Defaults to ``results_dir``.

    Returns:
        List of saved PNG paths, or empty if no data found.
    """
    results_dir = Path(results_dir)
    output_dir = Path(output_dir) if output_dir is not None else results_dir
    output_dir.mkdir(parents=True, exist_ok=True)

    runs = load_runs(results_dir)
    if not runs:
        return []

    # Group: algorithm -> num_files -> latency_ms -> metric -> list[float]
    grouped: dict[str, dict[int, dict[int, dict[str, list[float]]]]] = defaultdict(
        lambda: defaultdict(lambda: defaultdict(lambda: defaultdict(list)))
    )
    for run in runs:
        slot = grouped[run["algorithm"]][run["num_files"]][run["latency_ms"]]
        for key in (
            "encrypt_wall_time_ms",
            "decrypt_wall_time_ms",
            "mean_key_retrieval_ms",
            "mean_encrypt_ms",
            "mean_decrypt_ms",
        ):
            slot[key].append(run[key])

    saved: list[Path] = []
    colors = plt.rcParams["axes.prop_cycle"].by_key()["color"]

    for algorithm, file_map in sorted(grouped.items()):
        slug = algorithm.lower().replace("-", "_")

        # --- Wall-clock plots: encryption and decryption phases ---
        for wall_key, wall_label, wall_slug in (
            (
                "encrypt_wall_time_ms",
                "Encryption Phase Wall-Clock Time (ms)",
                "encrypt_wall",
            ),
            (
                "decrypt_wall_time_ms",
                "Decryption Phase Wall-Clock Time (ms)",
                "decrypt_wall",
            ),
        ):
            fig, ax = plt.subplots()

            for i, (num_files, latency_map) in enumerate(sorted(file_map.items())):
                latencies = sorted(latency_map.keys())
                means, stds = [], []
                for lat in latencies:
                    mean, std = _mean_std(latency_map[lat][wall_key])
                    means.append(mean)
                    stds.append(std)

                ax.errorbar(
                    latencies,
                    means,
                    yerr=stds,
                    marker="o",
                    capsize=4,
                    color=colors[i % len(colors)],
                    label=f"{num_files} files",
                )

            ax.set_xlabel("Simulated Network Latency (ms)")
            ax.set_ylabel(wall_label)
            ax.set_title(f"{wall_label} vs. Latency — {algorithm}")
            ax.legend(title="Batch Size")
            ax.grid(True)
            fig.tight_layout()

            out_path = output_dir / f"latency_vs_time_{wall_slug}_{slug}.png"
            fig.savefig(out_path)
            plt.close(fig)
            saved.append(out_path)

        # --- Mean per-file plots: timing components ---
        for comp_key, comp_ylabel, comp_slug in _BREAKDOWN_COMPONENTS:
            fig, ax = plt.subplots()

            for i, (num_files, latency_map) in enumerate(sorted(file_map.items())):
                latencies = sorted(latency_map.keys())
                means, stds = [], []
                for lat in latencies:
                    samples = latency_map[lat].get(comp_key, [])
                    mean, std = _mean_std(samples) if samples else (0.0, 0.0)
                    means.append(mean)
                    stds.append(std)

                ax.errorbar(
                    latencies,
                    means,
                    yerr=stds,
                    marker="o",
                    capsize=4,
                    color=colors[i % len(colors)],
                    label=f"{num_files} files",
                )

            ax.set_xlabel("Simulated Network Latency (ms)")
            ax.set_ylabel(comp_ylabel)
            ax.set_title(f"{comp_ylabel} vs. Latency — {algorithm}")
            ax.legend(title="Batch Size")
            ax.grid(True)
            fig.tight_layout()

            out_path = output_dir / f"latency_vs_time_{comp_slug}_{slug}.png"
            fig.savefig(out_path)
            plt.close(fig)
            saved.append(out_path)

    return saved
