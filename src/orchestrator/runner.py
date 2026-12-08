from __future__ import annotations

import base64
import os
import random
import socket
import threading
import time
import uuid
from collections.abc import Iterator
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from dataclasses import dataclass, field
from datetime import UTC, datetime

from werkzeug.serving import make_server

from client.crypto import decrypt, encrypt, kdf
from client.key_client import KeyClient, KeyClientError
from middleware.app import create_app as create_latency_app
from orchestrator.config import ExperimentConfig, KeyMode
from orchestrator.generate import ExperimentData, generate_experiment_data


class ExperimentError(Exception):
    """Raised when an experiment run fails."""


@dataclass(frozen=True)
class TimingRecord:
    """Timing data for a single file operation.

    Attributes:
        file_id:          The file identifier used in this operation.
        key_mode:         Key mode used ("unique" or "shared").
        key_retrieval_ms: Time to retrieve the key from the server, in ms.
        encrypt_ms:       Time to encrypt the plaintext, in ms.
        decrypt_ms:       Time to decrypt the ciphertext, in ms.
        timestamp:        ISO-8601 UTC timestamp when the operation started.
        iv:               Hex-encoded IV/nonce used for encryption (None on failure).
        success:          Whether the operation succeeded.
        error:            Error message if operation failed, else None.
    """

    file_id: str
    key_mode: str
    key_retrieval_ms: float
    encrypt_ms: float
    decrypt_ms: float
    timestamp: str
    iv: str | None = None
    success: bool = True
    error: str | None = None


@dataclass
class ExperimentResult:
    """Complete result of an experiment run.

    Attributes:
        config:       The experiment configuration used.
        records:      Per-file timing records.
        wall_time_ms: Actual elapsed time for the full parallel batch (ms).
        run_id:       Unique identifier for this run (ISO timestamp).
    """

    config: ExperimentConfig
    records: list[TimingRecord] = field(default_factory=list)
    wall_time_ms: float = 0.0
    encrypt_wall_time_ms: float = 0.0
    decrypt_wall_time_ms: float = 0.0
    run_id: str = field(
        default_factory=lambda: (
            f"{datetime.now(UTC).strftime('%Y%m%dT%H%M%S%fZ')}_{uuid.uuid4().hex[:8]}"
        )
    )


def _request_timeout_s(base_timeout_s: float, latency_ms: int) -> float:
    if latency_ms <= 0:
        return base_timeout_s
    return base_timeout_s + (latency_ms / 1000.0) + 1.0


def _round_timing_ms(value: float) -> float:
    """Normalize timing precision for experiment metrics"""
    return round(value, 4)


def _health_check(client: KeyClient) -> None:
    try:
        status = client.health()
    except KeyClientError as e:
        raise ExperimentError(f"Health check failed: {e}") from e

    if status.get("status") != "ok":
        raise ExperimentError(f"Server not healthy: {status}")


def _find_free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return int(s.getsockname()[1])


@contextmanager
def _effective_server_url(config: ExperimentConfig) -> Iterator[str]:
    """
    Yields the effective server URL for orchestrator HTTP requests.
    - spins up an in-process middleware server
    - that wraps the real key server to inject the given latency delay

    This ensures that all orchestrator traffic experiences
    realistic network latency

    @contextmanager is useful for resource management.
    """
    if config.latency_ms <= 0:
        yield config.server_url
        return

    port = _find_free_port()
    delay_request_ms = config.latency_ms // 2
    delay_response_ms = config.latency_ms - delay_request_ms
    app = create_latency_app(
        upstream_base_url=config.server_url,
        delay_request_ms=delay_request_ms,
        delay_response_ms=delay_response_ms,
        upstream_timeout_s=_request_timeout_s(
            base_timeout_s=10.0, latency_ms=config.latency_ms
        ),
    )

    # build the middleware server and start it in a thread.
    server = make_server("127.0.0.1", port, app, threaded=True)

    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()

    try:
        yield f"http://127.0.0.1:{port}"
    finally:
        server.shutdown()
        thread.join(timeout=1.0)


def _generate_plaintext(rng: random.Random, size_bytes: int) -> bytes:
    return rng.randbytes(size_bytes)


def _generate_plaintext_for_file(seed: int, file_id: str, size_bytes: int) -> bytes:
    # Deterministic per-file generator avoids large upfront pre-generation.
    rng = random.Random(f"{seed}:{file_id}")
    return _generate_plaintext(rng, size_bytes)


def _bytes_preview(data: bytes, limit: int = 16) -> str:
    """Return a short hex preview for debugging binary payload mismatches."""
    if len(data) <= limit:
        return data.hex()
    return f"{data[:limit].hex()}..."


def _create_keys(client: KeyClient, data: ExperimentData) -> None:
    """Ask the client to ask the server to generate keys for the experiment."""
    try:
        client.create_keys(
            key_size=data.key_size,
            file_ids=data.key_ids,
            shared_ids=data.shared_ids,
        )
    except KeyClientError as e:
        raise ExperimentError(f"Failed to create keys on server: {e}") from e


def _reset_with_retries(client: KeyClient, retries: int = 5) -> None:
    """Best-effort reset with retries to handle transient server overload."""
    last_error: KeyClientError | None = None
    for attempt in range(1, retries + 1):
        try:
            client.reset()
            return
        except KeyClientError as e:
            last_error = e
            # Progressive backoff gives pending server requests time to drain.
            time.sleep(min(0.5 * attempt, 2.0))
    raise ExperimentError(
        f"Failed to reset keys after {retries} attempts: {last_error}"
    )


@dataclass(frozen=True)
class _PreparedFile:
    file_id: str
    plaintext: bytes
    timestamp: str
    key_mode: str


@dataclass(frozen=True)
class _EncryptedFile:
    prepared: _PreparedFile
    ciphertext: bytes
    decrypt_arg: bytes
    encrypt_ms: float
    encrypt_key_retrieval_ms: float
    kdf_nonce: bytes | None
    iv_hex: str | None


def _derive_kdf_key(shared_key_b64: str, nonce: bytes) -> tuple[str, float]:
    kdf_start = time.perf_counter()
    shared_key_bytes = base64.b64decode(shared_key_b64)
    derived = kdf(shared_key_bytes, nonce)
    key_b64 = base64.b64encode(derived).decode()
    kdf_ms = (time.perf_counter() - kdf_start) * 1000
    return key_b64, kdf_ms


def _prepare_file(
    config: ExperimentConfig,
    file_id: str,
) -> _PreparedFile:
    ts = datetime.now(UTC).isoformat()
    plaintext = _generate_plaintext_for_file(
        config.seed, file_id, config.file_size_bytes
    )
    return _PreparedFile(
        file_id=file_id,
        plaintext=plaintext,
        timestamp=ts,
        key_mode=config.key_mode,
    )


def _encrypt_file(
    client: KeyClient, config: ExperimentConfig, prepared: _PreparedFile
) -> _EncryptedFile:
    key_start = time.perf_counter()
    kdf_nonce: bytes | None = None
    kdf_ms = 0.0
    if config.key_mode == KeyMode.UNIQUE:
        key_resp = client.get_key(prepared.file_id)
        encrypt_key = key_resp.key
    elif config.key_mode == KeyMode.SHARED:
        key_resp = client.get_shared_key(config.shared_key_name, operation="encrypt")
        encrypt_key = key_resp.key
    else:
        key_resp = client.get_shared_key(config.shared_key_name, operation="encrypt")
        kdf_nonce = os.urandom(16)
        encrypt_key, kdf_ms = _derive_kdf_key(key_resp.key, kdf_nonce)
    key_ms = (time.perf_counter() - key_start) * 1000

    disk_sector_number = None
    if config.algorithm == "AES-256-CBC-ESSIV":
        disk_sector_number = os.urandom(16)

    enc_start = time.perf_counter()
    enc_result = encrypt(
        encrypt_key,
        prepared.plaintext,
        config.algorithm,
        disk_sector_number=disk_sector_number,
    )
    enc_ms = ((time.perf_counter() - enc_start) * 1000) + kdf_ms

    decrypt_arg = enc_result.iv if enc_result.iv is not None else disk_sector_number
    if decrypt_arg is None:
        raise ValueError("Missing IV or disk sector number for decryption")

    return _EncryptedFile(
        prepared=prepared,
        ciphertext=enc_result.ciphertext,
        decrypt_arg=decrypt_arg,
        encrypt_ms=_round_timing_ms(enc_ms),
        encrypt_key_retrieval_ms=_round_timing_ms(key_ms),
        kdf_nonce=kdf_nonce,
        iv_hex=enc_result.iv.hex() if enc_result.iv else None,
    )


def _decrypt_file(
    client: KeyClient, config: ExperimentConfig, encrypted: _EncryptedFile
) -> TimingRecord:
    key_start = time.perf_counter()
    kdf_ms = 0.0
    if config.key_mode == KeyMode.UNIQUE:
        key_resp = client.get_key(encrypted.prepared.file_id)
        decrypt_key = key_resp.key
        key_ms = (time.perf_counter() - key_start) * 1000
    elif config.key_mode == KeyMode.SHARED:
        key_resp = client.get_shared_key(config.shared_key_name, operation="decrypt")
        decrypt_key = key_resp.key
        key_ms = (time.perf_counter() - key_start) * 1000
    else:
        key_resp = client.get_shared_key(config.shared_key_name, operation="decrypt")
        key_ms = (time.perf_counter() - key_start) * 1000
        if encrypted.kdf_nonce is None:
            raise ValueError("Missing KDF nonce for decrypt phase")
        decrypt_key, kdf_ms = _derive_kdf_key(key_resp.key, encrypted.kdf_nonce)

    dec_start = time.perf_counter()
    decrypted = decrypt(
        decrypt_key,
        encrypted.ciphertext,
        encrypted.decrypt_arg,
        config.algorithm,
    )
    dec_ms = ((time.perf_counter() - dec_start) * 1000) + kdf_ms

    if decrypted != encrypted.prepared.plaintext:
        expected = encrypted.prepared.plaintext
        raise ValueError(
            "Decrypted plaintext does not match original: "
            f"expected_len={len(expected)}, actual_len={len(decrypted)}, "
            f"expected_hex={_bytes_preview(expected)}, "
            f"actual_hex={_bytes_preview(decrypted)}"
        )

    return TimingRecord(
        file_id=encrypted.prepared.file_id,
        key_mode=encrypted.prepared.key_mode,
        key_retrieval_ms=_round_timing_ms(key_ms),
        encrypt_ms=encrypted.encrypt_ms,
        decrypt_ms=_round_timing_ms(dec_ms),
        timestamp=encrypted.prepared.timestamp,
        iv=encrypted.iv_hex,
    )


def run_experiment(config: ExperimentConfig) -> ExperimentResult:
    """Execute a single experiment run.

    Steps:
        1. Health-check the key server.
        2. Generate file IDs and identifier lists.
        3. Ask the server to create keys (CSPRNG).
        4. For each file: retrieve key, encrypt, decrypt, record timing.

    Returns an ExperimentResult containing all timing records.
    """
    result = ExperimentResult(config=config)
    with _effective_server_url(config) as effective_url:
        timeout_s = _request_timeout_s(base_timeout_s=5.0, latency_ms=config.latency_ms)
        client = KeyClient(
            base_url=effective_url,
            timeout=timeout_s,
            use_cache=config.use_cache,
            cache_ttl=config.cache_ttl,
        )

        _health_check(client)
        data = generate_experiment_data(config)
        _create_keys(client, data)

        try:
            wall_start = time.perf_counter()

            # Phase 0: plaintext preparation (parallel).
            with ThreadPoolExecutor(max_workers=config.num_workers) as executor:
                prep_futures = [
                    executor.submit(_prepare_file, config, file_id)
                    for file_id in data.file_ids
                ]
                prepared = [f.result() for f in prep_futures]

            # Phase 1: encryption (wall clock)
            enc_wall_start = time.perf_counter()
            with ThreadPoolExecutor(max_workers=config.num_workers) as executor:
                enc_futures = [
                    executor.submit(_encrypt_file, client, config, p) for p in prepared
                ]
                encrypted = [f.result() for f in enc_futures]
            result.encrypt_wall_time_ms = (time.perf_counter() - enc_wall_start) * 1000

            # Phase 2: decryption (wall clock)
            dec_wall_start = time.perf_counter()
            with ThreadPoolExecutor(max_workers=config.num_workers) as executor:
                dec_futures = [
                    executor.submit(_decrypt_file, client, config, e) for e in encrypted
                ]
                for i, f in enumerate(dec_futures):
                    try:
                        result.records.append(f.result())
                    except Exception as e:  # capture per-file failure into TimingRecord
                        encrypted_file = encrypted[i]
                        result.records.append(
                            TimingRecord(
                                file_id=encrypted_file.prepared.file_id,
                                key_mode=encrypted_file.prepared.key_mode,
                                key_retrieval_ms=encrypted_file.encrypt_key_retrieval_ms,
                                encrypt_ms=encrypted_file.encrypt_ms,
                                decrypt_ms=0.0,
                                timestamp=encrypted_file.prepared.timestamp,
                                iv=encrypted_file.iv_hex,
                                success=False,
                                error=str(e),
                            )
                        )
            result.decrypt_wall_time_ms = (time.perf_counter() - dec_wall_start) * 1000

            result.wall_time_ms = (time.perf_counter() - wall_start) * 1000
        finally:
            # need to wipe the keys from the server to keep it clean for the next run
            _reset_with_retries(client)

    return result
