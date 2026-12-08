#!/usr/bin/env python3
from __future__ import annotations

import argparse
import csv
import json
import math
import os
import sys
import time
from collections import defaultdict
from pathlib import Path

import matplotlib.pyplot as plt

sys.path.insert(0, str(Path(__file__).parents[2] / "src"))

from generate_configs import (
    CHART5_SCENARIOS,
    CORE_LINES,
    FILES_POINTS_CHART1,
    FILES_POINTS_CHART3,
    LAT_POINTS,
    SIZE_POINTS,
    SIZE_POINTS_CH6,
)

from client.crypto import kdf

MIN_RUNS_PER_POINT = 3


def _display_mode(mode: str) -> str:
    if mode == "shared":
        return "IV"
    if mode == "kdf":
        return "IV+KDF"
    return mode


def _annotate_run_counts(fig: plt.Figure, counts: list[int]) -> None:
    if not counts:
        text = (
            "Median with p5-p95 error bars | "
            f"no points met min runs ({MIN_RUNS_PER_POINT})"
        )
    else:
        text = (
            f"Median with p5-p95 error bars | min runs/point={min(counts)}, "
            f"max runs/point={max(counts)}, required>={MIN_RUNS_PER_POINT}"
        )
    fig.text(0.5, 0.005, text, ha="center", va="bottom", fontsize=8)


def _legend_if_handles(
    ax: plt.Axes,
    *,
    fontsize: str = "x-small",
    ncol: int = 3,
) -> None:
    handles, labels = ax.get_legend_handles_labels()
    if handles:
        ax.legend(handles, labels, fontsize=fontsize, ncol=ncol, loc="best")


def _percentiles(values: list[float]) -> tuple[float, float, float]:
    vals = sorted(values)
    if not vals:
        return 0.0, 0.0, 0.0
    if len(vals) == 1:
        return vals[0], vals[0], vals[0]

    def p(q: float) -> float:
        idx = q * (len(vals) - 1)
        lo = int(math.floor(idx))
        hi = int(math.ceil(idx))
        if lo == hi:
            return vals[lo]
        frac = idx - lo
        return vals[lo] + frac * (vals[hi] - vals[lo])

    return p(0.05), p(0.5), p(0.95)


def _single_value(values: list[float]) -> float:
    if len(values) < MIN_RUNS_PER_POINT:
        return 0.0
    return _percentiles(values)[1]


def _output_dir_endswith(run: dict, suffix: str) -> bool:
    output_dir = Path(str(run.get("output_dir", ""))).as_posix().rstrip("/")
    return output_dir.endswith(f"/{suffix}")


def _load_runs(root: Path) -> list[dict]:
    runs: list[dict] = []
    partial_runs = 0
    for cfg_path in root.rglob("configs.json"):
        cfgs = json.loads(cfg_path.read_text())
        for run_id, cfg in cfgs.items():
            csv_path = cfg_path.parent / f"{run_id}_results.csv"
            if not csv_path.exists():
                continue
            key_times: list[float] = []
            enc_times: list[float] = []
            dec_times: list[float] = []
            with open(csv_path, newline="") as f:
                for row in csv.DictReader(f):
                    if row.get("success", "True") == "True":
                        key_times.append(float(row.get("key_retrieval_ms", 0.0)))
                        enc_times.append(float(row.get("encrypt_ms", 0.0)))
                        dec_times.append(float(row.get("decrypt_ms", 0.0)))
            expected_rows = int(cfg.get("num_files", 0))
            if not key_times or (expected_rows > 0 and len(key_times) != expected_rows):
                partial_runs += 1
                continue
            cfg = dict(cfg)
            # Per-run aggregation across per-file rows.
            cfg["_median_key"] = _percentiles(key_times)[1]
            cfg["_median_enc"] = _percentiles(enc_times)[1]
            cfg["_median_dec"] = _percentiles(dec_times)[1]

            # Per-run sums across files
            cfg["_sum_key"] = float(sum(key_times))
            cfg["_sum_enc"] = float(sum(enc_times))
            cfg["_sum_dec"] = float(sum(dec_times))
            runs.append(cfg)
    if partial_runs:
        print(f"[plot] skipped {partial_runs} partial run(s) with failed/missing rows")
    return runs


def _errorline_data(
    xs: list[float],
    samples: dict[float, list[float]],
) -> tuple[list[float], list[float], list[float], list[float], list[int], int]:
    plot_xs, ys, lo, hi = [], [], [], []
    used_counts: list[int] = []
    dropped = 0
    for x in xs:
        vals = samples.get(x, [])
        if len(vals) < MIN_RUNS_PER_POINT:
            dropped += 1
            continue
        p5, p50, p95 = _percentiles(vals)
        if p50 <= 0:
            continue
        plot_xs.append(x)
        ys.append(p50)
        lo.append(max(0.0, p50 - p5))
        hi.append(max(0.0, p95 - p50))
        used_counts.append(len(vals))
    return plot_xs, ys, lo, hi, used_counts, dropped


def _draw_errorline(
    ax: plt.Axes,
    plot_xs: list[float],
    ys: list[float],
    lo: list[float],
    hi: list[float],
    label: str,
    *,
    color: str | None = None,
    linestyle: str = "-",
    marker: str = "o",
) -> None:
    ax.errorbar(
        plot_xs,
        ys,
        yerr=[lo, hi],
        marker=marker,
        capsize=2,
        linewidth=0.9,
        label=label,
        color=color,
        linestyle=linestyle,
    )


def _plot_errorline(
    ax: plt.Axes,
    xs: list[float],
    samples: dict[float, list[float]],
    label: str,
    *,
    color: str | None = None,
    linestyle: str = "-",
    marker: str = "o",
) -> list[int]:
    plot_xs, ys, lo, hi, used_counts, dropped = _errorline_data(xs, samples)
    if not plot_xs:
        return []
    if dropped:
        print(
            f"[plot] skipped {dropped} point(s) for '{label}' with fewer than "
            f"{MIN_RUNS_PER_POINT} runs"
        )
    _draw_errorline(
        ax,
        plot_xs,
        ys,
        lo,
        hi,
        label,
        color=color,
        linestyle=linestyle,
        marker=marker,
    )
    return used_counts


def _wall_seconds(run: dict, variant: str) -> float:
    """
    Resolve wall-clock time for the given phase.

    New orchestrator output:
      - encrypt_wall_time_ms
      - decrypt_wall_time_ms
    """
    if variant == "encryption":
        return float(run.get("encrypt_wall_time_ms", 0.0)) / 1000.0
    if variant == "decryption":
        return float(run.get("decrypt_wall_time_ms", 0.0)) / 1000.0
    raise ValueError(f"Unknown variant: {variant!r}")


def _algo_slug(algorithm: str) -> str:
    return algorithm.lower().replace("-", "_")


def _algo_short_name(algorithm: str) -> str:
    return {
        "AES-256-CBC-ESSIV": "cbc-essiv",
        "AES-256-XTS": "xts",
        "AES-256-GCM": "gcm",
    }.get(algorithm, algorithm.lower())


def _format_size_label(size_bytes: int) -> str:
    mib = 1024 * 1024
    if size_bytes % mib == 0:
        return f"{size_bytes // mib}MB"
    if (size_bytes + 1) % mib == 0:
        return f"{(size_bytes + 1) // mib}MB-1B"
    return f"{size_bytes / mib:.2f}MB"


def _chart5_scenario_label(idx: int, mode: str, num_files: int, size_bytes: int) -> str:
    letter = chr(ord("a") + idx)
    file_label = f"{num_files}f"
    if num_files == 15:
        file_label += " seq"
    mode_label = "shared+kdf" if mode == "kdf" else mode
    return f"{letter}) {file_label}, {_format_size_label(size_bytes)}, {mode_label}"


def plot_chart1(runs: list[dict], variant: str, algorithm: str, out: Path) -> None:
    fig, axes = plt.subplots(2, 2, figsize=(16, 10), sharex=True, sharey=True)
    run_counts: list[int] = []
    profiles = ("unlimited", "single_400", "three_1200", "single_rsa25")
    titles = {
        "unlimited": "Unlimited-parallelism server (64 threads ~ 25,600 keys/s)",
        "single_400": "Single-threaded ~400 keys/s",
        "three_1200": "Three-threaded ~1200 keys/s",
        "single_rsa25": "Single-threaded ~25 keys/s",
    }
    files_points = list(FILES_POINTS_CHART1)
    for ax, profile in zip(axes.flatten(), profiles):
        scoped = [r for r in runs if _output_dir_endswith(r, profile)]
        for mode in ("unique", "shared", "kdf"):
            label = f"{_algo_short_name(algorithm)}, {_display_mode(mode)}"
            s: dict[float, list[float]] = defaultdict(list)
            for r in scoped:
                if r.get("algorithm") == algorithm and r.get("key_mode") == mode:
                    s[int(r["num_files"])].append(_wall_seconds(r, variant))
            if any(s.values()):
                run_counts.extend(_plot_errorline(ax, files_points, s, label))
        ax.set_xscale("log")
        ax.set_yscale("log")
        ax.set_xticks(files_points)
        ax.tick_params(axis="x", which="both", labelbottom=True)
        ax.set_title(titles[profile])
        ax.grid(True, which="both")
        _legend_if_handles(ax)
    fig.supxlabel("Concurrent files", y=0.04)
    fig.supylabel(f"{variant} time (s)")
    fig.suptitle(f"Chart 1 — {algorithm} (no latency)")
    _annotate_run_counts(fig, run_counts)
    fig.tight_layout(rect=(0, 0.06, 1, 0.96))
    fig.savefig(out, dpi=160)
    plt.close(fig)


def plot_chart2(runs: list[dict], variant: str, out: Path) -> None:
    fig, axes = plt.subplots(1, 2, figsize=(14, 5), sharey=True)
    run_counts: list[int] = []
    lat_points = list(LAT_POINTS)
    markers_by_num_files = {1: "o", 10: "x", 100: "^", 1000: "s"}
    for ax, alg in zip(axes, ("AES-256-XTS", "AES-256-GCM")):
        scoped = [r for r in runs if r.get("algorithm") == alg]
        for mode, color in (("unique", "tab:blue"), ("kdf", "tab:orange")):
            for n in (1, 10, 100, 1000):
                mode_label = _display_mode(mode)
                label = f"{mode_label}, {n} files"
                s: dict[float, list[float]] = defaultdict(list)
                for r in scoped:
                    if r.get("key_mode") == mode and int(r.get("num_files", 0)) == n:
                        x = int(r.get("latency_ms", 0)) / 2.0
                        s[x].append(_wall_seconds(r, variant))
                if any(s.values()):
                    run_counts.extend(
                        _plot_errorline(
                            ax,
                            lat_points,
                            s,
                            label,
                            color=color,
                            linestyle="-",
                            marker=markers_by_num_files[n],
                        )
                    )
        ax.set_title(alg)
        ax.set_xlabel("Injected one-way latency (ms)")
        ax.grid(True)
        _legend_if_handles(ax, ncol=2)
    axes[0].set_ylabel(f"{variant} time (s)")
    _annotate_run_counts(fig, run_counts)
    fig.tight_layout(rect=(0, 0.03, 1, 1))
    fig.savefig(out, dpi=160)
    plt.close(fig)


def plot_chart3(runs: list[dict], variant: str, out: Path) -> None:
    """Chart 3 as one figure with 3 algorithm subplots."""
    fig, axes = plt.subplots(1, 3, figsize=(18, 5), sharex=True, sharey=True)
    run_counts: list[int] = []
    files_points = list(FILES_POINTS_CHART3)
    # files_points = [1, 10, 100, 1000, 3000]
    scoped = [
        r
        for r in runs
        if int(r.get("latency_ms", 0)) == 200 and _output_dir_endswith(r, "single_400")
    ]
    for ax, alg in zip(axes, ("AES-256-CBC-ESSIV", "AES-256-XTS", "AES-256-GCM")):
        for mode in ("unique", "shared", "kdf"):
            label = _display_mode(mode)
            s: dict[float, list[float]] = defaultdict(list)
            for r in scoped:
                if r.get("algorithm") == alg and r.get("key_mode") == mode:
                    s[int(r["num_files"])].append(_wall_seconds(r, variant))
            if any(s.values()):
                run_counts.extend(_plot_errorline(ax, files_points, s, label))
        ax.set_xscale("log")
        ax.set_yscale("log")
        ax.set_xlabel("Concurrent files")
        ax.set_title(alg)
        ax.grid(True, which="both")
        _legend_if_handles(ax)
    axes[0].set_ylabel(f"{variant} time (s)")
    fig.suptitle("Chart 3 — one-way latency: 100 ms (200 ms RTT)")
    _annotate_run_counts(fig, run_counts)
    fig.tight_layout(rect=(0, 0.03, 1, 0.95))
    fig.savefig(out, dpi=160)
    plt.close(fig)


def plot_chart4(runs: list[dict], variant: str, out: Path) -> None:
    fig, ax = plt.subplots(figsize=(9, 6))
    run_counts: list[int] = []
    size_points = list(SIZE_POINTS)
    scoped = [
        r
        for r in runs
        if int(r.get("num_files", 0)) == 1 and int(r.get("latency_ms", 0)) == 200
    ]
    for alg, mode in CORE_LINES:
        label = f"{_algo_short_name(alg)}, {_display_mode(mode)}"
        s: dict[float, list[float]] = defaultdict(list)
        for r in scoped:
            if r.get("algorithm") == alg and r.get("key_mode") == mode:
                s[int(r.get("file_size_bytes", 0))].append(_wall_seconds(r, variant))
        if any(s.values()):
            run_counts.extend(_plot_errorline(ax, size_points, s, label))
    ax.set_xscale("log")
    ax.set_yscale("log")
    ax.set_xlabel("File size (bytes)")
    ax.set_ylabel(f"{variant} time (s)")
    ax.set_title("Chart 4 — one-way latency: 100 ms (200 ms RTT)")
    ax.grid(True, which="both")
    _legend_if_handles(ax, fontsize="small", ncol=2)
    _annotate_run_counts(fig, run_counts)
    fig.tight_layout(rect=(0, 0.03, 1, 1))
    fig.savefig(out, dpi=160)
    plt.close(fig)


def plot_chart5(runs: list[dict], variant: str, out: Path) -> None:
    fig, ax = plt.subplots(figsize=(15, 7))
    width = 0.35
    scenarios = CHART5_SCENARIOS
    xs = list(range(len(scenarios)))
    run_counts: list[int] = []
    scenario_labels = [
        _chart5_scenario_label(idx, mode, n, size)
        for idx, (_, mode, n, size) in enumerate(scenarios)
    ]

    for shift, alg in ((-width / 2, "AES-256-XTS"), (width / 2, "AES-256-GCM")):
        key_retrieval, other_processing, crypto = [], [], []
        for _, mode, n, size in scenarios:
            matches = [
                r
                for r in runs
                if r.get("algorithm") == alg
                and r.get("key_mode") == mode
                and int(r.get("num_files", 0)) == n
                and int(r.get("file_size_bytes", 1024)) == size
                and int(r.get("latency_ms", 0)) == 200
            ]
            run_counts.append(len(matches))
            # (sum across files per run, then median across runs).
            key_metric = "_sum_key"
            crypto_metric = "_sum_enc" if variant == "encryption" else "_sum_dec"
            key = _single_value([float(r.get(key_metric, 0.0)) for r in matches])
            cry = _single_value([float(r.get(crypto_metric, 0.0)) for r in matches])
            wall_metric = (
                "encrypt_wall_time_ms"
                if variant == "encryption"
                else "decrypt_wall_time_ms"
            )
            wall = _single_value([float(r.get(wall_metric, 0.0)) for r in matches])
            key_retrieval.append(key)
            other_processing.append(max(0.0, wall - key - cry))
            crypto.append(cry)

        print(f"\nChart 5 {variant} percentage breakdown — {alg}")
        print("scenario, key_retrieval_pct, other_processing_pct, crypto_pct")
        for idx, label in enumerate(scenario_labels):
            total_ms = key_retrieval[idx] + other_processing[idx] + crypto[idx]
            if total_ms <= 0:
                print(f"{label}, 0.00, 0.00, 0.00")
                continue
            print(
                f"{label}, "
                f"{(key_retrieval[idx] / total_ms) * 100.0:.2f}, "
                f"{(other_processing[idx] / total_ms) * 100.0:.2f}, "
                f"{(crypto[idx] / total_ms) * 100.0:.2f}"
            )

        total_key = sum(key_retrieval)
        total_other = sum(other_processing)
        total_crypto = sum(crypto)
        grand_total = total_key + total_other + total_crypto
        if grand_total > 0:
            print(
                "overall, "
                f"{(total_key / grand_total) * 100.0:.2f}, "
                f"{(total_other / grand_total) * 100.0:.2f}, "
                f"{(total_crypto / grand_total) * 100.0:.2f}"
            )
        else:
            print("overall, 0.00, 0.00, 0.00")
        x = [v + shift for v in xs]
        b1 = ax.bar(x, key_retrieval, width, label=f"{alg} key retrieval")
        b2 = ax.bar(
            x,
            other_processing,
            width,
            bottom=key_retrieval,
            label=f"{alg} other",
        )
        b3b = [a + b for a, b in zip(key_retrieval, other_processing)]
        b3 = ax.bar(x, crypto, width, bottom=b3b, label=f"{alg} crypto")
        _ = (b1, b2, b3)
    ax.set_xticks(xs)
    ax.set_xticklabels(scenario_labels, rotation=12, ha="right")
    ax.set_ylabel("Time (ms)")
    ax.set_title(f"Chart 5 ({variant}) — one-way latency: 100 ms (200 ms RTT)")
    ax.grid(True, axis="y")
    handles, labels = ax.get_legend_handles_labels()
    ax.legend(handles[:10], labels[:10], ncol=2, fontsize="small")
    if run_counts:
        run_note = (
            f"runs/point min={min(run_counts)}, max={max(run_counts)}, "
            f"required>={MIN_RUNS_PER_POINT}"
        )
    else:
        run_note = f"runs/point unavailable (required>={MIN_RUNS_PER_POINT})"
    fig.text(
        0.5,
        0.005,
        "uses median of per-run sums (key/crypto) and median wall-clock totals; "
        f"for IV+KDF, crypto includes KDF time; {run_note}",
        ha="center",
        va="bottom",
        fontsize=8,
    )
    fig.tight_layout(rect=(0, 0.06, 1, 1))
    fig.savefig(out, dpi=160)
    plt.close(fig)


def plot_chart5_single_file_vs_size(
    runs: list[dict],
    variant: str,
    algorithm: str,
    out: Path,
) -> None:
    fig, ax = plt.subplots(figsize=(9, 6))
    run_counts: list[int] = []
    scoped = [
        r
        for r in runs
        if r.get("algorithm") == algorithm
        and int(r.get("num_files", 0)) == 1
        and int(r.get("file_size_bytes", 0)) > 0
    ]
    sizes = sorted({int(r.get("file_size_bytes", 0)) for r in scoped})
    for mode, color, marker in (
        ("unique", "tab:blue", "o"),
        ("kdf", "tab:orange", "^"),
    ):
        s: dict[float, list[float]] = defaultdict(list)
        for r in scoped:
            if r.get("key_mode") == mode:
                s[int(r.get("file_size_bytes", 0))].append(_wall_seconds(r, variant))
        if any(s.values()):
            run_counts.extend(
                _plot_errorline(
                    ax,
                    sizes,
                    s,
                    _display_mode(mode),
                    color=color,
                    marker=marker,
                )
            )
    ax.set_xscale("log")
    ax.set_yscale("log")
    ax.set_xlabel("File size (bytes)")
    ax.set_ylabel(f"{variant} time (s)")
    ax.set_title(f"Chart 5 Companion — 1 file vs file size ({algorithm})")
    ax.grid(True, which="both")
    _legend_if_handles(ax, fontsize="small", ncol=1)
    _annotate_run_counts(fig, run_counts)
    fig.tight_layout(rect=(0, 0.03, 1, 1))
    fig.savefig(out, dpi=160)
    plt.close(fig)


def _bench_kdf_ms(samples: int = 100) -> float:
    # Approximate asymptotic per-file client KDF-only cost.
    shared_key = os.urandom(32)
    vals: list[float] = []
    for _ in range(samples):
        nonce = os.urandom(16)
        st = time.perf_counter()
        _ = kdf(shared_key, nonce)
        vals.append((time.perf_counter() - st) * 1000.0)
    return _percentiles(vals)[1]


def _interpolate_crossing(
    x0: int, y0: float, x1: int, y1: float, threshold: float
) -> float:
    if y1 == y0:
        return float(x0)
    t = (threshold - y0) / (y1 - y0)
    t = max(0.0, min(1.0, t))
    return float(x0) + t * float(x1 - x0)


def _annotate_crossings(
    ax: plt.Axes,
    sizes: list[int],
    ys: list[float],
    threshold: float,
    tag: str,
    color: str,
) -> None:
    for i in range(len(sizes) - 1):
        y0, y1 = ys[i], ys[i + 1]
        if (y0 - threshold) == 0:
            x_cross = float(sizes[i])
        elif (y0 - threshold) * (y1 - threshold) > 0:
            continue
        else:
            x_cross = _interpolate_crossing(sizes[i], y0, sizes[i + 1], y1, threshold)
        ax.scatter([x_cross], [threshold], color=color, s=18, zorder=5)
        mb = x_cross / (1024 * 1024)
        ax.annotate(
            f"{tag} ~{mb:.2f}MB",
            (x_cross, threshold),
            textcoords="offset points",
            xytext=(4, 4),
            fontsize=7,
        )


def plot_chart6(runs: list[dict], out: Path) -> None:
    fig, ax = plt.subplots(figsize=(9, 6))
    run_counts: list[int] = []

    sizes = list(SIZE_POINTS_CH6)

    scoped = [
        r
        for r in runs
        if int(r.get("num_files", 0)) == 1
        and int(r.get("latency_ms", 0)) == 0
        and r.get("key_mode") == "unique"
    ]

    crypto_samples = {
        "AES-256-XTS": defaultdict(list),
        "AES-256-GCM": defaultdict(list),
    }
    for r in scoped:
        algorithm = r.get("algorithm")
        if algorithm in crypto_samples:
            crypto_samples[algorithm][int(r.get("file_size_bytes", 0))].append(
                float(r.get("_median_dec", r.get("_mean_dec", 0.0)))
            )

    crypto_lines = {}
    for algorithm, label in (
        ("AES-256-XTS", "XTS pure crypto"),
        ("AES-256-GCM", "GCM pure crypto"),
    ):
        plot_xs, ys, lo, hi, counts, _ = _errorline_data(
            sizes, crypto_samples[algorithm]
        )
        crypto_lines[algorithm] = (plot_xs, ys)
        run_counts.extend(counts)
        if plot_xs:
            _draw_errorline(ax, plot_xs, ys, lo, hi, label)

    xts_xs, xts = crypto_lines["AES-256-XTS"]
    gcm_xs, gcm = crypto_lines["AES-256-GCM"]
    ax.axhline(2.5, linestyle="--", color="tab:green", label="400 keys/s retrieval")
    ax.axhline(40.0, linestyle="--", color="tab:red", label="25 keys/s retrieval")
    kdf_ms = _bench_kdf_ms()
    ax.axhline(
        kdf_ms,
        linestyle="--",
        color="tab:purple",
        label=f"IV+KDF asymptote ({kdf_ms:.3f} ms)",
    )
    _annotate_crossings(ax, xts_xs, xts, 2.5, "XTS x 2.5ms", "tab:green")
    _annotate_crossings(ax, xts_xs, xts, 40.0, "XTS x 40ms", "tab:red")
    _annotate_crossings(ax, gcm_xs, gcm, 2.5, "GCM x 2.5ms", "tab:green")
    _annotate_crossings(ax, gcm_xs, gcm, 40.0, "GCM x 40ms", "tab:red")
    _annotate_crossings(ax, xts_xs, xts, kdf_ms, "XTS x KDF", "tab:purple")
    _annotate_crossings(ax, gcm_xs, gcm, kdf_ms, "GCM x KDF", "tab:purple")
    ax.set_xlabel("File size (bytes)")
    ax.set_ylabel("Time (ms)")
    ax.set_title("Chart 6 — Crossover: Crypto Time vs Key-Retrieval Time")
    ax.grid(True)
    ax.legend()
    _annotate_run_counts(fig, run_counts)
    fig.tight_layout(rect=(0, 0.03, 1, 1))
    fig.savefig(out, dpi=160)
    plt.close(fig)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--chart", required=True, choices=[f"chart{i}" for i in range(1, 7)]
    )
    parser.add_argument("--results-root", default=None)
    parser.add_argument("--output-dir", default="results/charts")
    args = parser.parse_args()

    if args.results_root is None:
        args.results_root = Path(f"experiments/chart_spec/results/{args.chart}")
        print(args.results_root)

    out_dir = Path(args.output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    runs = _load_runs(Path(args.results_root))

    if args.chart == "chart1":
        for algorithm in ("AES-256-CBC-ESSIV", "AES-256-XTS", "AES-256-GCM"):
            slug = _algo_slug(algorithm)
            plot_chart1(
                runs,
                "decryption",
                algorithm,
                out_dir / f"chart1_decryption_{slug}.png",
            )
            plot_chart1(
                runs,
                "encryption",
                algorithm,
                out_dir / f"chart1_encryption_{slug}.png",
            )
    elif args.chart == "chart2":
        plot_chart2(runs, "decryption", out_dir / "chart2_decryption.png")
        plot_chart2(runs, "encryption", out_dir / "chart2_encryption.png")
    elif args.chart == "chart3":
        plot_chart3(runs, "decryption", out_dir / "chart3_decryption.png")
        plot_chart3(runs, "encryption", out_dir / "chart3_encryption.png")
    elif args.chart == "chart4":
        plot_chart4(runs, "decryption", out_dir / "chart4_decryption.png")
        plot_chart4(runs, "encryption", out_dir / "chart4_encryption.png")
    elif args.chart == "chart5":
        plot_chart5(runs, "decryption", out_dir / "chart5_decryption.png")
        plot_chart5(runs, "encryption", out_dir / "chart5_encryption.png")
    elif args.chart == "chart6":
        plot_chart6(runs, out_dir / "chart6_crossover.png")

    print(f"Saved {args.chart} outputs in {out_dir}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
