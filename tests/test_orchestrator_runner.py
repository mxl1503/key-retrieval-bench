import time
from unittest.mock import patch

import pytest

from client.key_client import KeyClient
from orchestrator.config import ExperimentConfig, KeyMode
from orchestrator.runner import (
    ExperimentError,
    ExperimentResult,
    run_experiment,
)

pytestmark = pytest.mark.integration

# ---------------------------------------------------------------------------
# Tests
# ---------------------------------------------------------------------------


class TestRunExperimentUniqueMode:
    def test_returns_experiment_result(self, live_server):
        config = ExperimentConfig(
            server_url=live_server,
            key_mode=KeyMode.UNIQUE,
            num_files=5,
        )
        result = run_experiment(config)
        assert isinstance(result, ExperimentResult)

    def test_records_one_per_file(self, live_server):
        config = ExperimentConfig(
            server_url=live_server,
            key_mode=KeyMode.UNIQUE,
            num_files=10,
        )
        result = run_experiment(config)
        assert len(result.records) == 10

    def test_all_records_succeed(self, live_server):
        config = ExperimentConfig(
            server_url=live_server,
            key_mode=KeyMode.UNIQUE,
            num_files=5,
        )
        result = run_experiment(config)
        assert all(r.success for r in result.records)
        assert all(r.error is None for r in result.records)

    def test_timing_is_positive(self, live_server):
        config = ExperimentConfig(
            server_url=live_server,
            key_mode=KeyMode.UNIQUE,
            num_files=5,
        )
        result = run_experiment(config)
        assert all(r.key_retrieval_ms > 0 for r in result.records)

    def test_records_have_correct_key_mode(self, live_server):
        config = ExperimentConfig(
            server_url=live_server,
            key_mode=KeyMode.UNIQUE,
            num_files=3,
        )
        result = run_experiment(config)
        assert all(r.key_mode == "unique" for r in result.records)

    def test_file_ids_match(self, live_server):
        config = ExperimentConfig(
            server_url=live_server,
            key_mode=KeyMode.UNIQUE,
            num_files=5,
        )
        result = run_experiment(config)
        file_ids = [r.file_id for r in result.records]
        assert file_ids == [f"file_{i}" for i in range(5)]

    def test_essiv_mode_succeeds_without_recorded_iv(self, live_server):
        config = ExperimentConfig(
            server_url=live_server,
            key_mode=KeyMode.UNIQUE,
            num_files=3,
            algorithm="AES-256-CBC-ESSIV",
        )
        result = run_experiment(config)

        assert all(r.success for r in result.records)
        assert all(r.iv is None for r in result.records)


class TestRunExperimentSharedMode:
    def test_shared_mode_succeeds(self, live_server):
        config = ExperimentConfig(
            server_url=live_server,
            key_mode=KeyMode.SHARED,
            num_files=5,
        )
        result = run_experiment(config)
        assert len(result.records) == 5
        assert all(r.success for r in result.records)
        assert all(r.key_mode == "shared" for r in result.records)

    def test_shared_mode_ivs_are_unique(self, live_server):
        config = ExperimentConfig(
            server_url=live_server,
            key_mode=KeyMode.SHARED,
            num_files=10,
        )
        result = run_experiment(config)
        ivs = [r.iv for r in result.records]
        assert len(set(ivs)) == len(ivs)


class TestRunExperimentConfig:
    def test_config_is_preserved_in_result(self, live_server):
        config = ExperimentConfig(
            server_url=live_server,
            num_files=3,
        )
        result = run_experiment(config)
        assert result.config is config

    def test_run_id_is_set(self, live_server):
        config = ExperimentConfig(
            server_url=live_server,
            num_files=1,
        )
        result = run_experiment(config)
        assert result.run_id is not None
        assert len(result.run_id) > 0


class TestRunExperimentErrors:
    def test_fails_if_server_unreachable(self):
        config = ExperimentConfig(
            server_url="http://127.0.0.1:1",
            num_files=1,
        )
        with pytest.raises(ExperimentError, match="Health check failed"):
            run_experiment(config)


class TestRunExperimentParallelism:
    def test_parallel_produces_correct_record_count(self, live_server):
        config = ExperimentConfig(
            server_url=live_server,
            key_mode=KeyMode.UNIQUE,
            num_files=10,
            num_workers=4,
            seed=42,
        )
        result = run_experiment(config)
        assert len(result.records) == 10

    def test_parallel_all_records_succeed(self, live_server):
        config = ExperimentConfig(
            server_url=live_server,
            key_mode=KeyMode.UNIQUE,
            num_files=10,
            num_workers=4,
            seed=42,
        )
        result = run_experiment(config)
        assert all(r.success for r in result.records)

    def test_parallel_file_ids_match_sequential(self, live_server):
        sequential = run_experiment(
            ExperimentConfig(
                server_url=live_server,
                key_mode=KeyMode.UNIQUE,
                num_files=8,
                num_workers=1,
                seed=42,
            )
        )
        parallel = run_experiment(
            ExperimentConfig(
                server_url=live_server,
                key_mode=KeyMode.UNIQUE,
                num_files=8,
                num_workers=4,
                seed=42,
            )
        )
        assert [r.file_id for r in sequential.records] == [
            r.file_id for r in parallel.records
        ]

    def test_parallel_faster_than_sequential_with_latency(self, live_server):
        original_request = KeyClient._request

        def slow_request(self, method, url, **kwargs):
            time.sleep(0.05)
            return original_request(self, method, url, **kwargs)

        with patch.object(KeyClient, "_request", slow_request):
            t0 = time.perf_counter()
            run_experiment(
                ExperimentConfig(
                    server_url=live_server,
                    key_mode=KeyMode.UNIQUE,
                    num_files=8,
                    num_workers=1,
                    seed=42,
                )
            )
            sequential_ms = (time.perf_counter() - t0) * 1000

            t0 = time.perf_counter()
            run_experiment(
                ExperimentConfig(
                    server_url=live_server,
                    key_mode=KeyMode.UNIQUE,
                    num_files=8,
                    num_workers=4,
                    seed=42,
                )
            )
            parallel_ms = (time.perf_counter() - t0) * 1000

        assert parallel_ms < sequential_ms / 2

    def test_high_concurrency_stable(self, live_server):
        config = ExperimentConfig(
            server_url=live_server,
            key_mode=KeyMode.UNIQUE,
            num_files=20,
            num_workers=10,
            seed=42,
        )
        result = run_experiment(config)
        assert len(result.records) == 20
        assert all(r.success for r in result.records)
