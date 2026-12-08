"""
Usage:
    python -m orchestrator --config experiments/configs.yaml::example
    python -m orchestrator --config experiments/parallelism/configs.yaml::KEY
"""

from __future__ import annotations

import argparse
import sys

from orchestrator.config import load_config
from orchestrator.plot import plot_latency_vs_time, plot_parallelism_vs_time
from orchestrator.results import write_results
from orchestrator.runner import ExperimentError, run_experiment


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="orchestrator",
        description="Run an encryption key-retrieval benchmark experiment.",
    )
    parser.add_argument(
        "--config",
        help="Path to experiment config YAML file.",
    )
    parser.add_argument(
        "--plot",
        metavar="RESULTS_DIR",
        help="Generate total-time-vs-num-files plots from a results directory.",
    )
    parser.add_argument(
        "--plot-latency",
        metavar="MS",
        type=int,
        default=0,
        help="Latency filter (ms) for --plot (default: 0).",
    )
    parser.add_argument(
        "--plot-latency-vs-time",
        metavar="RESULTS_DIR",
        help="Generate latency-vs-time plots from a results directory.",
    )
    parser.add_argument(
        "--plot-output",
        metavar="OUTPUT_DIR",
        help="Directory to save plots (defaults to RESULTS_DIR).",
    )

    args = parser.parse_args(argv)

    if args.plot:
        saved = plot_parallelism_vs_time(args.plot, args.plot_output, args.plot_latency)
        if not saved:
            print("No plottable results found.", file=sys.stderr)
            return 1
        for p in saved:
            print(f"Saved: {p}")
        return 0

    if args.plot_latency_vs_time:
        saved = plot_latency_vs_time(args.plot_latency_vs_time, args.plot_output)
        if not saved:
            print("No plottable results found.", file=sys.stderr)
            return 1
        for p in saved:
            print(f"Saved: {p}")
        return 0

    if not args.config:
        parser.error(
            "--config is required when not using --plot or --plot-latency-vs-time"
        )

    try:
        config = load_config(args.config)
    except (FileNotFoundError, ValueError) as e:
        print(f"Error loading config: {e}", file=sys.stderr)
        return 1

    print(
        f"Loaded config: {config.num_files} files, "
        f"mode={config.key_mode.value}, seed={config.seed}, key_size={config.key_size}"
    )

    try:
        result = run_experiment(config)
    except ExperimentError as e:
        print(f"Experiment failed: {e}", file=sys.stderr)
        return 1

    csv_path = write_results(result)

    successful = sum(1 for r in result.records if r.success)
    failed = len(result.records) - successful
    if successful > 0:
        ok = [r for r in result.records if r.success]
        avg_key = sum(r.key_retrieval_ms for r in ok) / successful
        avg_enc = sum(r.encrypt_ms for r in ok) / successful
        avg_dec = sum(r.decrypt_ms for r in ok) / successful
    else:
        avg_key = avg_enc = avg_dec = 0.0

    print(f"Run complete: {successful} succeeded, {failed} failed")
    print(f"Avg key retrieval: {avg_key:.2f} ms")
    print(f"Avg encrypt: {avg_enc:.4f} ms")
    print(f"Avg decrypt: {avg_dec:.4f} ms")
    print(f"Results written to: {csv_path}")

    return 0


if __name__ == "__main__":
    sys.exit(main())
