import csv
import json
import tempfile
from pathlib import Path

import pytest

from orchestrator.__main__ import main
from orchestrator.config import ExperimentConfig, KeyMode
from orchestrator.results import write_results
from orchestrator.runner import run_experiment
from tests.utils import reset_keys_via_http

pytestmark = pytest.mark.integration


# ---------------------------------------------------------------------------
# Full pipeline: run_experiment -> write_results
# ---------------------------------------------------------------------------
class TestEndToEndUniqueMode:
    def test_full_pipeline_produces_csv_and_config(self, live_server):
        with tempfile.TemporaryDirectory() as tmp:
            config = ExperimentConfig(
                server_url=live_server,
                key_mode=KeyMode.UNIQUE,
                num_files=5,
                output_dir=tmp,
            )

            result = run_experiment(config)
            csv_path = write_results(result)

            assert csv_path.exists()
            with open(csv_path) as f:
                rows = list(csv.DictReader(f))
            assert len(rows) == 5
            assert all(row["key_mode"] == "unique" for row in rows)
            assert all(row["success"] == "True" for row in rows)
            assert all(float(row["key_retrieval_ms"]) > 0 for row in rows)

            configs_path = Path(tmp) / "configs.json"
            assert configs_path.exists()
            run_id = csv_path.name.replace("_results.csv", "")
            data = json.loads(configs_path.read_text())[run_id]
            assert data["key_mode"] == "unique"
            assert data["num_files"] == 5
            assert data["key_size"] == 32

    # verifies orchestrator routes through middleware when latency_ms > 0
    def test_latency_is_applied_via_middleware(self, live_server):
        config = ExperimentConfig(
            server_url=live_server,
            key_mode=KeyMode.UNIQUE,
            num_files=3,
            seed=42,
            latency_ms=120,
        )
        result = run_experiment(config)

        # all requests should still succeed through middleware
        assert all(r.success for r in result.records)
        # each retrieval should include most of the injected round-trip delay
        # total delay = 120ms, we check if delay is >= 100ms
        assert all(r.key_retrieval_ms >= 100 for r in result.records)


class TestEndToEndSharedMode:
    def test_full_pipeline_shared_mode(self, live_server):
        with tempfile.TemporaryDirectory() as tmp:
            config = ExperimentConfig(
                server_url=live_server,
                key_mode=KeyMode.SHARED,
                num_files=8,
                output_dir=tmp,
            )

            result = run_experiment(config)
            csv_path = write_results(result)

            with open(csv_path) as f:
                rows = list(csv.DictReader(f))
            assert len(rows) == 8
            assert all(row["key_mode"] == "shared" for row in rows)
            assert all(row["success"] == "True" for row in rows)

            ivs = [row["iv"] for row in rows]
            assert all(iv != "" for iv in ivs)
            assert len(set(ivs)) == len(ivs)


class TestEndToEndCLI:
    def test_cli_produces_output_files(self, live_server):
        with tempfile.TemporaryDirectory() as tmp:
            config_path = Path(tmp) / "config.yaml"
            results_dir = Path(tmp) / "results"
            config_path.write_text(
                f'server_url: "{live_server}"\n'
                f'key_mode: "unique"\n'
                f"num_files: 3\n"
                f'output_dir: "{results_dir}"\n'
            )

            exit_code = main(["--config", str(config_path)])
            assert exit_code == 0

            output_files = list(results_dir.iterdir())
            csv_files = [f for f in output_files if f.suffix == ".csv"]
            json_files = [f for f in output_files if f.suffix == ".json"]
            assert len(csv_files) == 1
            assert len(json_files) == 1

            with open(csv_files[0]) as f:
                rows = list(csv.DictReader(f))
            assert len(rows) == 3

    def test_cli_returns_1_for_missing_config(self):
        exit_code = main(["--config", "/nonexistent.yaml"])
        assert exit_code == 1

    def test_cli_returns_1_for_unreachable_server(self):
        with tempfile.TemporaryDirectory() as tmp:
            config_path = Path(tmp) / "bad.yaml"
            config_path.write_text('server_url: "http://127.0.0.1:1"\nnum_files: 1\n')
            exit_code = main(["--config", str(config_path)])
            assert exit_code == 1


class TestEndToEndReproducibility:
    def test_same_config_produces_consistent_structure(self, live_server):
        """Two runs produce identical file_id/key_mode structure.

        Keys differ each run due to CSPRNG.
        """
        with (
            tempfile.TemporaryDirectory() as tmp1,
            tempfile.TemporaryDirectory() as tmp2,
        ):
            config1 = ExperimentConfig(
                server_url=live_server,
                num_files=5,
                output_dir=tmp1,
            )

            result1 = run_experiment(config1)
            reset_keys_via_http(live_server)

            config2 = ExperimentConfig(
                server_url=live_server,
                num_files=5,
                output_dir=tmp2,
            )

            result2 = run_experiment(config2)

            ids1 = [r.file_id for r in result1.records]
            ids2 = [r.file_id for r in result2.records]
            assert ids1 == ids2

            modes1 = [r.key_mode for r in result1.records]
            modes2 = [r.key_mode for r in result2.records]
            assert modes1 == modes2

            assert all(r.success for r in result1.records)
            assert all(r.success for r in result2.records)
