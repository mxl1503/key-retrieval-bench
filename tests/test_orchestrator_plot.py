import csv
import json
import tempfile
from pathlib import Path

from orchestrator.plot import load_runs, plot_parallelism_vs_time

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _write_run(
    tmp: str,
    run_id: str,
    latency_ms: int,
    algorithm: str,
    key_mode: str,
    num_workers: int,
    wall_time_ms: float,
    num_files: int = 10,
    include_failures: bool = False,
) -> None:
    """Write a paired CSV + config JSON for one synthetic experiment run."""
    out = Path(tmp)

    config = {
        "latency_ms": latency_ms,
        "algorithm": algorithm,
        "key_mode": key_mode,
        "num_files": num_files,
        "num_workers": num_workers,
        "wall_time_ms": wall_time_ms,
        "seed": 42,
    }
    (out / f"{run_id}_config.json").write_text(json.dumps(config))

    with open(out / f"{run_id}_results.csv", "w", newline="") as f:
        writer = csv.DictWriter(
            f,
            fieldnames=[
                "file_id",
                "key_mode",
                "key_retrieval_ms",
                "encrypt_ms",
                "decrypt_ms",
                "timestamp",
                "success",
                "error",
            ],
        )
        writer.writeheader()
        for i in range(num_files):
            writer.writerow(
                {
                    "file_id": f"file_{i}",
                    "key_mode": key_mode,
                    "key_retrieval_ms": latency_ms + 0.5,
                    "encrypt_ms": 0.2,
                    "decrypt_ms": 1.0,
                    "timestamp": "2026-04-09T00:00:00+00:00",
                    "success": "True",
                    "error": "",
                }
            )
        if include_failures:
            writer.writerow(
                {
                    "file_id": "file_fail",
                    "key_mode": key_mode,
                    "key_retrieval_ms": 0.0,
                    "encrypt_ms": 0.0,
                    "decrypt_ms": 0.0,
                    "timestamp": "2026-04-09T00:00:00+00:00",
                    "success": "False",
                    "error": "timeout",
                }
            )


# ---------------------------------------------------------------------------
# load_runs
# ---------------------------------------------------------------------------


class TestLoadRuns:
    def test_returns_empty_for_empty_dir(self):
        with tempfile.TemporaryDirectory() as tmp:
            assert load_runs(tmp) == []

    def test_loads_single_run(self):
        with tempfile.TemporaryDirectory() as tmp:
            _write_run(tmp, "run1", 0, "AES-256-GCM", "unique", 4, 250.0)
            runs = load_runs(tmp)
            assert len(runs) == 1
            r = runs[0]
            assert r["latency_ms"] == 0
            assert r["algorithm"] == "AES-256-GCM"
            assert r["num_workers"] == 4
            assert r["wall_time_ms"] == 250.0

    def test_skips_run_with_no_csv(self):
        with tempfile.TemporaryDirectory() as tmp:
            config = {
                "latency_ms": 0,
                "algorithm": "AES-256-GCM",
                "key_mode": "unique",
                "num_workers": 1,
                "wall_time_ms": 100.0,
            }
            (Path(tmp) / "orphan_config.json").write_text(json.dumps(config))
            assert load_runs(tmp) == []

    def test_skips_run_with_all_failures(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp)
            config = {
                "latency_ms": 0,
                "algorithm": "AES-256-GCM",
                "key_mode": "unique",
                "num_workers": 1,
                "wall_time_ms": 0.0,
            }
            (out / "run1_config.json").write_text(json.dumps(config))
            with open(out / "run1_results.csv", "w", newline="") as f:
                writer = csv.DictWriter(
                    f,
                    fieldnames=[
                        "file_id",
                        "key_mode",
                        "key_retrieval_ms",
                        "encrypt_ms",
                        "decrypt_ms",
                        "timestamp",
                        "success",
                        "error",
                    ],
                )
                writer.writeheader()
                writer.writerow(
                    {
                        "file_id": "f0",
                        "key_mode": "unique",
                        "key_retrieval_ms": 0,
                        "encrypt_ms": 0,
                        "decrypt_ms": 0,
                        "timestamp": "",
                        "success": "False",
                        "error": "err",
                    }
                )
            assert load_runs(tmp) == []


# ---------------------------------------------------------------------------
# plot_parallelism_vs_time
# ---------------------------------------------------------------------------


class TestPlotParallelismVsTime:
    def test_returns_empty_for_no_data(self):
        with tempfile.TemporaryDirectory() as tmp:
            assert plot_parallelism_vs_time(tmp) == []

    def test_returns_empty_when_no_runs_match_latency(self):
        with tempfile.TemporaryDirectory() as tmp:
            _write_run(tmp, "run1", 50, "AES-256-GCM", "unique", 1, 100.0)
            assert plot_parallelism_vs_time(tmp, latency_ms=0) == []

    def test_output_dir_respected(self):
        with (
            tempfile.TemporaryDirectory() as results,
            tempfile.TemporaryDirectory() as output,
        ):
            _write_run(results, "run1", 0, "AES-256-GCM", "unique", 1, 100.0)
            saved = plot_parallelism_vs_time(results, output)
            assert all(p.parent == Path(output) for p in saved)
