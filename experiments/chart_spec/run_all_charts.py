#!/usr/bin/env python3
from __future__ import annotations

import argparse
import os
import subprocess
import sys
from pathlib import Path

CHART_ORDER = ("chart6", "chart4", "chart5", "chart2", "chart3", "chart1")
ALL_CHARTS = tuple(f"chart{i}" for i in range(1, 7))


def _run(cmd: list[str], env: dict[str, str]) -> None:
    print(f"$ {' '.join(cmd)}")
    subprocess.run(cmd, check=False, env=env)


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Run all chart-spec experiments in fixed order."
    )
    parser.add_argument(
        "--skip-generate-configs",
        action="store_true",
        help="Skip generating chart config YAMLs before running experiments.",
    )
    parser.add_argument(
        "--limit",
        type=int,
        default=0,
        help="Pass through to run_chart.py (--limit, 0 means all).",
    )
    parser.add_argument(
        "--max-client-workers",
        type=int,
        default=64,
        help="Pass through to run_chart.py.",
    )
    parser.add_argument(
        "--charts",
        nargs="+",
        choices=ALL_CHARTS,
        help=(
            "Optional subset of charts to run, e.g. "
            "--charts chart2 chart5. Default runs all in fixed order."
        ),
    )
    args = parser.parse_args()

    repo_root = Path(__file__).resolve().parents[2]
    env = dict(os.environ)
    src_path = str(repo_root / "src")
    env["PYTHONPATH"] = src_path + (
        f":{env['PYTHONPATH']}" if env.get("PYTHONPATH") else ""
    )

    if not args.skip_generate_configs:
        _run([sys.executable, "experiments/chart_spec/generate_configs.py"], env=env)

    requested = set(args.charts) if args.charts else None
    charts_to_run = [c for c in CHART_ORDER if requested is None or c in requested]

    for chart in charts_to_run:
        run_cmd = [
            sys.executable,
            "experiments/chart_spec/run_chart.py",
            "--chart",
            chart,
            "--max-client-workers",
            str(args.max_client_workers),
        ]
        if args.limit > 0:
            run_cmd.extend(["--limit", str(args.limit)])
        _run(run_cmd, env=env)

        _run(
            [
                sys.executable,
                "experiments/chart_spec/plot_chart.py",
                "--chart",
                chart,
            ],
            env=env,
        )

    print("\nCharts complete in order: " + ", ".join(charts_to_run))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
