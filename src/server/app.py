from __future__ import annotations

import base64
import os
import time
from dataclasses import asdict, dataclass

from flask import Flask, jsonify, request

from server.concurrency import ConcurrencyMiddleware
from server.config import Settings
from shared.models import (
    MAX_KEY_ID_LENGTH,
    VALID_KEY_SIZES,
    KeyResponse,
    SharedKeyResponse,
)


# For now we only store key_size (32 or 64 bytes).  When encryption
# algorithms are implemented, algorithm/mode metadata should be added
# here since different algorithms require different key sizes.
@dataclass(frozen=True)
class StoredKey:
    key_b64: str
    key_size: int


def create_app(settings: Settings) -> Flask:
    app = Flask(__name__)

    unique_keys: dict[str, StoredKey] = {}
    shared_keys: dict[str, StoredKey] = {}

    @app.get("/health")
    def health():
        return (
            jsonify(
                {
                    "status": "ok",
                    "service": settings.service,
                    "version": settings.version,
                }
            ),
            200,
        )

    # Batch create: the orchestrator always provisions many keys at once
    # before running an experiment, so a batch endpoint avoids N
    # round-trips.  A per-key endpoint can be added later if single-key
    # creation is needed.
    @app.post("/keys/create")
    def keys_create():
        body = request.get_json(silent=True)
        if not isinstance(body, dict):
            return (
                jsonify({"error": "request body must be a JSON object"}),
                400,
            )

        key_size = body.get("key_size")
        if key_size not in VALID_KEY_SIZES:
            return (
                jsonify(
                    {"error": (f"'key_size' must be one of {sorted(VALID_KEY_SIZES)}")}
                ),
                400,
            )

        new_file_ids = body.get("keys", [])
        new_shared_ids = body.get("shared_keys", [])

        if not isinstance(new_file_ids, list) or not isinstance(new_shared_ids, list):
            return (
                jsonify({"error": "'keys' and 'shared_keys' must be arrays of IDs"}),
                400,
            )

        conflicts = [fid for fid in new_file_ids if fid in unique_keys]
        conflicts += [sid for sid in new_shared_ids if sid in shared_keys]
        if conflicts:
            return (
                jsonify({"error": f"keys already exist: {conflicts}"}),
                409,
            )

        for file_id in new_file_ids:
            raw = os.urandom(key_size)
            unique_keys[file_id] = StoredKey(
                key_b64=base64.b64encode(raw).decode(),
                key_size=key_size,
            )

        for shared_id in new_shared_ids:
            raw = os.urandom(key_size)
            shared_keys[shared_id] = StoredKey(
                key_b64=base64.b64encode(raw).decode(),
                key_size=key_size,
            )

        return (
            jsonify(
                {
                    "created_keys": len(new_file_ids),
                    "created_shared_keys": len(new_shared_ids),
                    "key_size_bytes": key_size,
                }
            ),
            201,
        )

    @app.delete("/keys/reset")
    def keys_reset():
        unique_keys.clear()
        shared_keys.clear()
        return jsonify({"status": "ok"}), 200

    @app.get("/keys/<file_id>")
    def keys_file(file_id: str):
        if not file_id:
            return jsonify({"error": "file_id is required"}), 400
        if len(file_id) > MAX_KEY_ID_LENGTH:
            return jsonify({"error": "file_id too long"}), 400

        if settings.request_delay_ms > 0:
            time.sleep(settings.request_delay_ms / 1000)

        stored = unique_keys.get(file_id)
        if stored is None:
            return (
                jsonify({"error": f"file_id not found: {file_id}"}),
                404,
            )

        response = KeyResponse(
            file_id=file_id,
            key=stored.key_b64,
            key_size=stored.key_size,
        )
        return jsonify(asdict(response)), 200

    @app.get("/keys/shared/<shared_file_id>")
    def keys_shared(shared_file_id: str):
        if not shared_file_id:
            return (
                jsonify({"error": "shared_file_id is required"}),
                400,
            )
        if len(shared_file_id) > MAX_KEY_ID_LENGTH:
            return jsonify({"error": "shared_file_id too long"}), 400

        if settings.request_delay_ms > 0:
            time.sleep(settings.request_delay_ms / 1000)

        stored = shared_keys.get(shared_file_id)
        if stored is None:
            return (
                jsonify({"error": (f"shared_file_id not found: {shared_file_id}")}),
                404,
            )

        response = SharedKeyResponse(
            key_name=shared_file_id,
            key=stored.key_b64,
            key_size=stored.key_size,
        )
        return jsonify(asdict(response)), 200

    @app.errorhandler(500)
    def handle_500(exc):
        return jsonify({"error": "internal server error"}), 500

    if settings.max_workers is not None:
        app.wsgi_app = ConcurrencyMiddleware(app.wsgi_app, settings.max_workers)

    return app
