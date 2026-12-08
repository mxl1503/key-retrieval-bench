import socket
import threading
import time
from collections.abc import Iterator
from contextlib import contextmanager
from typing import Any

import requests
from werkzeug.serving import make_server

from server.config import Settings

DEFAULT_KEY_SIZE = 32


def make_test_settings(
    *,
    max_workers: int | None = None,
    request_delay_ms: int = 0,
) -> Settings:
    return Settings(
        service="test-service",
        version="0.0.1",
        max_workers=max_workers,
        request_delay_ms=request_delay_ms,
    )


def find_free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


def wait_for_server(base_url: str, timeout: float = 2.0) -> None:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        try:
            response = requests.get(f"{base_url}/health", timeout=0.5)
            if response.status_code == 200:
                return
        except requests.RequestException:
            time.sleep(0.1)

    raise RuntimeError(f"Live server at {base_url} did not become ready in time")


def create_keys_body(
    key_size: int = DEFAULT_KEY_SIZE,
    keys: list[str] | None = None,
    shared_keys: list[str] | None = None,
) -> dict[str, Any]:
    body: dict[str, Any] = {"key_size": key_size}
    if keys is not None:
        body["keys"] = keys
    if shared_keys is not None:
        body["shared_keys"] = shared_keys
    return body


def create_keys_via_client(
    client,
    key_size: int = DEFAULT_KEY_SIZE,
    keys: list[str] | None = None,
    shared_keys: list[str] | None = None,
):
    """POST to /keys/create using Flask test client."""
    body = create_keys_body(key_size, keys, shared_keys)
    return client.post("/keys/create", json=body)


def create_keys_via_http(
    base_url: str,
    key_size: int = DEFAULT_KEY_SIZE,
    keys: list[str] | None = None,
    shared_keys: list[str] | None = None,
):
    """POST to /keys/create using requests (live server)."""
    return requests.post(
        f"{base_url}/keys/create",
        json=create_keys_body(key_size, keys, shared_keys),
        timeout=5,
    )


@contextmanager
def serve_app(app) -> Iterator[str]:
    """Start a threaded WSGI server for the given app and yield its base URL."""
    port = find_free_port()
    server = make_server("127.0.0.1", port, app, threaded=True)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield f"http://127.0.0.1:{port}"
    finally:
        server.shutdown()
        thread.join(timeout=1.0)


def reset_keys_via_client(client):
    return client.delete("/keys/reset")


def reset_keys_via_http(base_url: str):
    return requests.delete(f"{base_url}/keys/reset", timeout=5)
