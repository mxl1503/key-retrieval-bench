from __future__ import annotations

import os
from dataclasses import dataclass, field
from enum import StrEnum
from pathlib import Path

import yaml

from shared.models import VALID_KEY_SIZES


class KeyMode(StrEnum):
    UNIQUE = "unique"
    SHARED = "shared"
    KDF = "kdf"


@dataclass(frozen=True)
class ExperimentConfig:
    """Configuration for a single experiment run.

    Sprint 1 fields (functional now):
        server_url:      Base URL of the key server.
        key_mode:        Key management mode — "unique" or "shared".
        num_files:       Number of file IDs to generate and request keys for.
        file_size_bytes: Size of plaintext to encrypt per file (bytes).
        shared_key_name: Identifier for the shared master key (shared mode only).
        key_size:        Key size in bytes (32 for AES-256, 64 for XTS).
        seed:            Integer seed for deterministic plaintext generation.
        output_dir:      Directory where results CSV and config snapshot are written.

    Sprint 2 fields:
        algorithm:       Cipher to use (e.g. "AES-256-GCM").
        num_workers:     Client-side parallel workers.
        latency_ms:      Simulated network delay in milliseconds.
    """

    server_url: str = "http://localhost:8000"
    key_mode: KeyMode = KeyMode.UNIQUE
    num_files: int = 10
    file_size_bytes: int = 1024 * 1024
    shared_key_name: str = "master"
    key_size: int = 32
    seed: int = 42
    output_dir: str = "results"

    algorithm: str = field(default="AES-256-GCM", metadata={"sprint": 2})
    num_workers: int = field(default=1, metadata={"sprint": 2})
    latency_ms: int = field(default=0, metadata={"sprint": 2})
    use_cache: bool = field(default=False, metadata={"sprint": 2})
    cache_ttl: float = field(default=300.0, metadata={"sprint": 2})

    def __post_init__(self) -> None:
        if self.num_files < 1:
            raise ValueError("num_files must be at least 1")
        if self.file_size_bytes < 0:
            raise ValueError("file_size_bytes must be non-negative")
        if self.key_size not in VALID_KEY_SIZES:
            raise ValueError(f"key_size must be one of {sorted(VALID_KEY_SIZES)}")
        if self.algorithm == "AES-256-XTS" and self.key_size != 64:
            raise ValueError("AES-256-XTS requires key_size: 64")
        if self.seed < 0:
            raise ValueError("seed must be non-negative")
        if self.num_workers < 1:
            raise ValueError("num_workers must be at least 1")
        if self.latency_ms < 0:
            raise ValueError("latency_ms must be non-negative")
        if not self.server_url:
            raise ValueError("server_url must not be empty")


def load_config(path: str | Path) -> ExperimentConfig:
    """Load an ExperimentConfig from a YAML file.

    Accepts either a plain config file or a consolidated file with a key selector:
        load_config("experiments/parallelism/configs.yaml::aes_256_gcm_workers_1")
    """
    path_str = str(path)
    key: str | None = None
    if "::" in path_str:
        path_str, key = path_str.split("::", 1)
    path = Path(path_str)

    if not path.exists():
        raise FileNotFoundError(f"Config file not found: {path}")

    with open(path) as f:
        raw = yaml.safe_load(f)

    if not isinstance(raw, dict):
        raise ValueError(f"Config file must contain a YAML mapping, got {type(raw)}")

    if key is not None:
        if key not in raw:
            raise ValueError(
                f"Key {key!r} not found in {path}. Available: {sorted(raw)}"
            )
        raw = raw[key]
        if not isinstance(raw, dict):
            raise ValueError(f"Entry {key!r} must be a YAML mapping, got {type(raw)}")

    if "key_mode" in raw:
        raw["key_mode"] = KeyMode(raw["key_mode"])

    valid_fields = {f.name for f in ExperimentConfig.__dataclass_fields__.values()}
    filtered = {k: v for k, v in raw.items() if k in valid_fields}

    # Allow KEY_SERVER_URL to override server_url from the YAML
    url_override = os.environ.get("KEY_SERVER_URL")
    if url_override:
        filtered["server_url"] = url_override

    return ExperimentConfig(**filtered)
