from __future__ import annotations

from dataclasses import dataclass, field

from orchestrator.config import ExperimentConfig, KeyMode


@dataclass(frozen=True)
class ExperimentData:
    """Generated experiment data ready for use by the orchestrator.

    Attributes:
        file_ids:   Ordered list of file identifiers to request keys for.
        key_size:   Key size in bytes forwarded to the server for key creation.
        key_ids:    List of unique-key identifiers to create on the server.
        shared_ids: List of shared-key identifiers to create on the server.
    """

    file_ids: list[str]
    key_size: int
    key_ids: list[str] = field(default_factory=list)
    shared_ids: list[str] = field(default_factory=list)


def generate_experiment_data(config: ExperimentConfig) -> ExperimentData:
    """Build file IDs and the identifier lists the server needs to create keys.

    For unique key mode:
        - key_ids contains one entry per file ID.

    For shared key mode:
        - shared_ids contains the single shared key name.
        - File IDs are still generated so the orchestrator knows what to iterate.
    """
    file_ids = [f"file_{i}" for i in range(config.num_files)]

    key_ids: list[str] = []
    shared_ids: list[str] = []

    if config.key_mode == KeyMode.UNIQUE:
        key_ids = list(file_ids)
    elif config.key_mode in (KeyMode.SHARED, KeyMode.KDF):
        shared_ids = [config.shared_key_name]

    return ExperimentData(
        file_ids=file_ids,
        key_size=config.key_size,
        key_ids=key_ids,
        shared_ids=shared_ids,
    )
