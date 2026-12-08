#!/usr/bin/env python3
from __future__ import annotations

import argparse
from pathlib import Path

import yaml

FILES_POINTS_CHART3 = (1, 10, 100, 1000, 3000)  # 10000 is too much for local runs
FILES_POINTS_CHART1 = (1, 10, 100, 1000, 3000)  # 10000 is too much for local runs
LAT_POINTS = (0, 10, 25, 50, 100, 200, 500, 1000)

# XTX doesnt support up to
SIZE_POINTS = (
    4 * 1024,
    16 * 1024,
    64 * 1024,
    256 * 1024,
    1 * 1024 * 1024,
    4 * 1024 * 1024,
    16 * 1024 * 1024 - 1,
    # 64 * 1024 * 1024,
    # 100 * 1024 * 1024,
)
SIZE_POINTS_CH6 = (
    4 * 1024,
    16 * 1024,
    64 * 1024,
    256 * 1024,
    1 * 1024 * 1024,
    4 * 1024 * 1024,
    16 * 1024 * 1024 - 1,
    # 64 * 1024 * 1024,
    # 256 * 1024 * 1024,
    # 1024 * 1024 * 1024,
)
ALGORITHMS = ("AES-256-CBC-ESSIV", "AES-256-XTS", "AES-256-GCM")
FULL_MODES = ("unique", "shared", "kdf")
CORE_LINES = (
    ("AES-256-XTS", "unique"),
    ("AES-256-XTS", "kdf"),
    ("AES-256-GCM", "unique"),
    ("AES-256-GCM", "kdf"),
)
CHART5_SCENARIOS = (
    ("s1", "unique", 1, 1 * 1024 * 1024),
    ("s2", "kdf", 1, 1 * 1024 * 1024),
    ("s3", "unique", 15, 1 * 1024 * 1024),
    ("s4", "kdf", 15, 1 * 1024 * 1024),
    # 16 MB is the largest for XTS before failure.
    ("s5", "unique", 1, 16 * 1024 * 1024 - 1),
    ("s6", "kdf", 1, 16 * 1024 * 1024 - 1),
)
DEFAULT_REPEATS_BY_CHART = {
    "chart1": 10,
    "chart2": 10,
    "chart3": 20,
    "chart4": 200,
    "chart5": 10,
    "chart6": 100,
}


def _key_size(algorithm: str) -> int:
    return 64 if algorithm == "AES-256-XTS" else 32


def _base_config() -> dict:
    return {
        "server_url": "http://127.0.0.1:8000",
        "shared_key_name": "master",
        "num_workers": 64,  # practical cap for local runs
        "seed": 42,
        "output_dir": "experiments/chart_spec/results",
    }


def chart1(repeats: int) -> dict[str, dict]:
    """Generate Chart 1: concurrent files vs wall-clock time.

    Plot mapping:
      - x-axis: number of concurrent files from FILES_POINTS.
      - y-axis: encryption/decryption wall-clock time in seconds.
      - subplots: one 2x2 figure per algorithm, split by server profile.
      - series: key modes (unique, shared/IV, kdf/IV+KDF).
      - latency: no injected latency; latency_ms is always 0.
    """
    out: dict[str, dict] = {}
    profiles = ("unlimited", "single_400", "three_1200", "single_rsa25")
    for rep in range(repeats):
        for profile in profiles:
            for algorithm in ALGORITHMS:
                for mode in FULL_MODES:
                    for n in FILES_POINTS_CHART1:
                        key = f"chart1__{profile}__{algorithm}__{mode}__n{n}__r{rep}"
                        row = _base_config() | {
                            "algorithm": algorithm,
                            "key_mode": mode,
                            "key_size": _key_size(algorithm),
                            "num_files": n,
                            "latency_ms": 0,
                            "use_cache": True,
                        }
                        out[key] = row
    return out


def chart2(repeats: int) -> dict[str, dict]:
    """Generate Chart 2: injected latency vs wall-clock time.

    Plot mapping:
      - x-axis: one-way injected latency from LAT_POINTS.
      - y-axis: encryption/decryption wall-clock time in seconds.
      - subplots: AES-256-XTS and AES-256-GCM.
      - series: key mode plus file count (unique/kdf, 1/10/100/1000 files).
      - latency: configs store round-trip latency as latency_ms = one-way * 2.
    """
    out: dict[str, dict] = {}
    for rep in range(repeats):
        for algorithm in ("AES-256-XTS", "AES-256-GCM"):
            for mode in ("unique", "kdf"):
                for n in (1, 10, 100, 1000):
                    for lat in LAT_POINTS:
                        key = f"chart2__{algorithm}__{mode}__n{n}__lat{lat}__r{rep}"
                        out[key] = _base_config() | {
                            "algorithm": algorithm,
                            "key_mode": mode,
                            "key_size": _key_size(algorithm),
                            "num_files": n,
                            "latency_ms": lat * 2,
                            "num_workers": min(64, n),
                            "use_cache": True,
                        }
    return out


def chart3(repeats: int) -> dict[str, dict]:
    """Generate Chart 3: concurrent files vs wall-clock time at fixed latency.

    Plot mapping:
      - x-axis: number of concurrent files from FILES_POINTS.
      - y-axis: encryption/decryption wall-clock time in seconds.
      - subplots: AES-256-CBC-ESSIV, AES-256-XTS, and AES-256-GCM.
      - series: key modes (unique, shared/IV, kdf/IV+KDF).
      - latency: fixed 100 ms one-way latency, stored as 200 ms round-trip.
    """
    out: dict[str, dict] = {}
    for rep in range(repeats):
        for algorithm in ALGORITHMS:
            for mode in FULL_MODES:
                for n in FILES_POINTS_CHART3:
                    key = f"chart3__{algorithm}__{mode}__n{n}__r{rep}".lower()
                    out[key] = _base_config() | {
                        "algorithm": algorithm,
                        "key_mode": mode,
                        "key_size": _key_size(algorithm),
                        "num_files": n,
                        "latency_ms": 200,
                        "num_workers": min(64, n),
                        "use_cache": True,
                    }
    return out


def chart4(repeats: int) -> dict[str, dict]:
    """Generate Chart 4: file size vs wall-clock time at fixed latency.

    Plot mapping:
      - x-axis: file size in bytes from SIZE_POINTS.
      - y-axis: encryption/decryption wall-clock time in seconds.
      - subplots: none; one plot with AES-256-XTS/GCM unique and kdf lines.
      - series: CORE_LINES, combining algorithm and key mode.
      - latency: fixed 100 ms one-way latency, stored as 200 ms round-trip.
    """
    out: dict[str, dict] = {}
    for rep in range(repeats):
        for algorithm, mode in CORE_LINES:
            for size in SIZE_POINTS:
                key = f"chart4__{algorithm}__{mode}__size{size}__r{rep}".lower()
                out[key] = _base_config() | {
                    "algorithm": algorithm,
                    "key_mode": mode,
                    "key_size": _key_size(algorithm),
                    "num_files": 1,
                    "file_size_bytes": size,
                    # 100ms each direction => 200ms round-trip latency.
                    "latency_ms": 200,
                    "num_workers": 1,
                    "use_cache": True,
                }
    return out


def chart5(repeats: int) -> dict[str, dict]:
    """Generate Chart 5: scenario decomposition at fixed latency.

    Plot mapping:
      - x-axis: six fixed scenarios varying key mode, file count, and file size.
      - y-axis: stacked median component time in milliseconds.
      - subplots: none; AES-256-XTS and AES-256-GCM are grouped bars.
      - series: stacked components (client, request, unwrap, response, crypto).
      - latency: fixed 100 ms one-way latency, stored as 200 ms round-trip.
    """
    out: dict[str, dict] = {}
    for rep in range(repeats):
        for scenario, mode, n, size in CHART5_SCENARIOS:
            for algorithm in ("AES-256-XTS", "AES-256-GCM"):
                key = f"chart5__{scenario}__{algorithm}__{mode}__r{rep}".lower()
                out[key] = _base_config() | {
                    "algorithm": algorithm,
                    "key_mode": mode,
                    "key_size": _key_size(algorithm),
                    "num_files": n,
                    "file_size_bytes": size,
                    # 100ms each direction => 200ms round-trip latency.
                    "latency_ms": 200,
                    "num_workers": 1,  # Scenarios c/d are explicitly sequential
                    "use_cache": True,
                }
    return out


def chart6(repeats: int) -> dict[str, dict]:
    """Generate Chart 6: pure crypto crossover inputs.

    Plot mapping:
      - x-axis: file size in bytes from SIZE_POINTS_CH6.
      - y-axis: measured pure decryption time in milliseconds.
      - subplots: none; AES-256-XTS/GCM lines plus key-retrieval reference lines.
      - series: AES-256-XTS and AES-256-GCM pure crypto measurements.
      - latency: no injected latency; latency_ms is always 0.
    """
    # Chart 6 pure-crypto benchmark is handled in plot script.
    # Keep this file for completeness / command symmetry.
    out: dict[str, dict] = {}
    for rep in range(repeats):
        for algorithm in ("AES-256-XTS", "AES-256-GCM"):
            for size in SIZE_POINTS_CH6:
                key = f"chart6__{algorithm}__size{size}__r{rep}".lower()
                out[key] = _base_config() | {
                    "algorithm": algorithm,
                    "key_mode": "unique",
                    "key_size": _key_size(algorithm),
                    "num_files": 1,
                    "file_size_bytes": size,
                    "latency_ms": 0,
                    "num_workers": 1,
                    "use_cache": True,
                }
    return out


def _parse_repeats_arg(arg: str) -> dict[str, int]:
    repeats: dict[str, int] = {}
    entries = [item.strip() for item in arg.split(",") if item.strip()]
    for entry in entries:
        if "=" not in entry:
            raise ValueError(
                f"Invalid repeats entry '{entry}'. Expected format chartN=NUMBER"
            )
        chart, value = entry.split("=", 1)
        chart = chart.strip()
        if chart not in DEFAULT_REPEATS_BY_CHART:
            valid = ", ".join(DEFAULT_REPEATS_BY_CHART.keys())
            raise ValueError(f"Unknown chart '{chart}'. Expected one of: {valid}")
        parsed = int(value.strip())
        if parsed <= 0:
            raise ValueError(f"Repeat count for {chart} must be > 0")
        repeats[chart] = parsed
    return repeats


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--default-repeats",
        type=int,
        default=None,
        help=(
            "Optional global repeat count for all charts. If omitted, "
            "chart-specific defaults are used."
        ),
    )
    parser.add_argument(
        "--repeats",
        type=str,
        default="",
        help="Comma-separated per-chart overrides, e.g. chart1=20,chart4=5",
    )
    args = parser.parse_args()
    if args.default_repeats is not None and args.default_repeats <= 0:
        raise ValueError("--default-repeats must be > 0")

    repeats_by_chart = dict(DEFAULT_REPEATS_BY_CHART)
    if args.default_repeats is not None:
        repeats_by_chart = {
            chart: args.default_repeats for chart in DEFAULT_REPEATS_BY_CHART.keys()
        }
    if args.repeats:
        repeats_by_chart.update(_parse_repeats_arg(args.repeats))

    out_dir = Path("experiments/chart_spec/configs")
    out_dir.mkdir(parents=True, exist_ok=True)
    builders = {
        "chart1": chart1,
        "chart2": chart2,
        "chart3": chart3,
        "chart4": chart4,
        "chart5": chart5,
        "chart6": chart6,
    }
    for name, fn in builders.items():
        cfg = fn(repeats_by_chart[name])
        p = out_dir / f"{name}.yaml"
        p.write_text(yaml.safe_dump(cfg, sort_keys=False))
        print(f"Wrote {len(cfg)} configs ({repeats_by_chart[name]} repeats) -> {p}")


if __name__ == "__main__":
    main()
