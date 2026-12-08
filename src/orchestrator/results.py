from __future__ import annotations

import csv
import json
from dataclasses import asdict
from pathlib import Path

from orchestrator.runner import ExperimentResult

_CSV_FIELDS = [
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


def write_results(result: ExperimentResult) -> Path:
    """Write experiment results to disk.

    Creates/updates inside config.output_dir:
        <run_id>_results.csv   — one row per file operation
        configs.json           — all run configs keyed by run_id

    Returns the path to the CSV file.
    """
    out_dir = Path(result.config.output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    csv_path = out_dir / f"{result.run_id}_results.csv"

    with open(csv_path, "w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=_CSV_FIELDS)
        writer.writeheader()
        for record in result.records:
            row = asdict(record)
            writer.writerow({k: row[k] for k in _CSV_FIELDS})

    config_dict = asdict(result.config)
    config_dict["run_id"] = result.run_id
    config_dict["wall_time_ms"] = result.wall_time_ms
    config_dict["encrypt_wall_time_ms"] = result.encrypt_wall_time_ms
    config_dict["decrypt_wall_time_ms"] = result.decrypt_wall_time_ms

    configs_path = out_dir / "configs.json"
    configs: dict = {}
    if configs_path.exists():
        configs = json.loads(configs_path.read_text())
    configs[result.run_id] = config_dict
    configs_path.write_text(json.dumps(configs, indent=2))

    return csv_path
