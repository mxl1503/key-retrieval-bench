import csv
import json
import tempfile
from pathlib import Path

import pytest

from orchestrator.config import ExperimentConfig, KeyMode
from orchestrator.results import write_results
from orchestrator.runner import ExperimentResult, TimingRecord

pytestmark = pytest.mark.unit


def _make_result(output_dir: str, num_records: int = 3) -> ExperimentResult:
    """Create a minimal ExperimentResult for testing."""
    config = ExperimentConfig(
        key_mode=KeyMode.UNIQUE,
        num_files=num_records,
        output_dir=output_dir,
    )
    records = [
        TimingRecord(
            file_id=f"file_{i}",
            key_mode="unique",
            key_retrieval_ms=1.5 + i,
            encrypt_ms=0.5 + i,
            decrypt_ms=0.1 + i,
            timestamp=f"2026-03-18T00:00:0{i}+00:00",
            iv=f"{i:024x}",
        )
        for i in range(num_records)
    ]
    return ExperimentResult(config=config, records=records, run_id="20260318T000000Z")


class TestWriteResultsCSV:
    def test_csv_file_created(self):
        with tempfile.TemporaryDirectory() as tmp:
            result = _make_result(tmp)
            csv_path = write_results(result)
            assert csv_path.exists()
            assert csv_path.name == "20260318T000000Z_results.csv"

    def test_csv_has_correct_headers(self):
        with tempfile.TemporaryDirectory() as tmp:
            result = _make_result(tmp)
            csv_path = write_results(result)
            with open(csv_path) as f:
                reader = csv.DictReader(f)
                assert reader.fieldnames == [
                    "file_id",
                    "key_mode",
                    "key_retrieval_ms",
                    "encrypt_ms",
                    "decrypt_ms",
                    "timestamp",
                    "iv",
                    "success",
                    "error",
                ]

    def test_csv_has_correct_row_count(self):
        with tempfile.TemporaryDirectory() as tmp:
            result = _make_result(tmp, num_records=5)
            csv_path = write_results(result)
            with open(csv_path) as f:
                rows = list(csv.DictReader(f))
            assert len(rows) == 5

    def test_csv_row_values(self):
        with tempfile.TemporaryDirectory() as tmp:
            result = _make_result(tmp, num_records=1)
            csv_path = write_results(result)
            with open(csv_path) as f:
                rows = list(csv.DictReader(f))
            row = rows[0]
            assert row["file_id"] == "file_0"
            assert row["key_mode"] == "unique"
            assert float(row["key_retrieval_ms"]) == 1.5
            assert row["iv"] == f"{0:024x}"
            assert row["success"] == "True"
            assert row["error"] == ""

    def test_csv_records_errors(self):
        with tempfile.TemporaryDirectory() as tmp:
            config = ExperimentConfig(output_dir=tmp)
            records = [
                TimingRecord(
                    file_id="file_0",
                    key_mode="unique",
                    key_retrieval_ms=5.0,
                    encrypt_ms=0.0,
                    decrypt_ms=0.0,
                    timestamp="2026-03-18T00:00:00+00:00",
                    success=False,
                    error="Connection refused",
                ),
            ]
            result = ExperimentResult(
                config=config, records=records, run_id="20260318T000000Z"
            )
            csv_path = write_results(result)
            with open(csv_path) as f:
                rows = list(csv.DictReader(f))
            assert rows[0]["iv"] == ""
            assert rows[0]["success"] == "False"
            assert rows[0]["error"] == "Connection refused"


class TestWriteResultsConfig:
    def test_config_json_created(self):
        with tempfile.TemporaryDirectory() as tmp:
            result = _make_result(tmp)
            write_results(result)
            assert (Path(tmp) / "configs.json").exists()

    def test_config_json_contains_run_id(self):
        with tempfile.TemporaryDirectory() as tmp:
            result = _make_result(tmp)
            write_results(result)
            data = json.loads((Path(tmp) / "configs.json").read_text())
            assert data["20260318T000000Z"]["run_id"] == "20260318T000000Z"

    def test_config_json_contains_experiment_params(self):
        with tempfile.TemporaryDirectory() as tmp:
            result = _make_result(tmp)
            write_results(result)
            data = json.loads((Path(tmp) / "configs.json").read_text())
            entry = data["20260318T000000Z"]
            assert entry["key_mode"] == "unique"
            assert entry["num_files"] == 3
            assert entry["key_size"] == 32


class TestWriteResultsDirectory:
    def test_creates_output_dir_if_missing(self):
        with tempfile.TemporaryDirectory() as tmp:
            nested = str(Path(tmp) / "sub" / "dir")
            result = _make_result(nested)
            csv_path = write_results(result)
            assert csv_path.exists()

    def test_returns_csv_path(self):
        with tempfile.TemporaryDirectory() as tmp:
            result = _make_result(tmp)
            csv_path = write_results(result)
            assert isinstance(csv_path, Path)
            assert csv_path.suffix == ".csv"
