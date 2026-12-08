from __future__ import annotations

import time
from collections.abc import Iterator
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager

import pytest
import requests

from middleware.app import create_app as create_middleware_app
from server.app import create_app as create_server_app
from tests.utils import create_keys_via_http, make_test_settings, serve_app

pytestmark = pytest.mark.integration


def _upstream_app():
    return create_server_app(settings=make_test_settings())


@contextmanager
def _middleware(delay_request_ms: int = 0, delay_response_ms: int = 0) -> Iterator[str]:
    with serve_app(_upstream_app()) as upstream_url:
        middleware_app = create_middleware_app(
            upstream_base_url=upstream_url,
            delay_request_ms=delay_request_ms,
            delay_response_ms=delay_response_ms,
            upstream_timeout_s=5.0,
        )
        with serve_app(middleware_app) as middleware_url:
            yield middleware_url


# - verifies middleware relays upstream response and injects delay
# total delay = 80ms, we check if delay is >= 70ms
def test_middleware_adds_latency_and_relays_response():
    with _middleware(delay_request_ms=40, delay_response_ms=40) as url:
        start = time.perf_counter()
        response = requests.get(f"{url}/health", timeout=5.0)
        elapsed_ms = (time.perf_counter() - start) * 1000

        assert response.status_code == 200
        assert response.json()["status"] == "ok"
        assert elapsed_ms >= 70


# verifies concurrent requests overlap instead of serializing
# total delay = 200ms, we check if delay is >= 180ms
def test_middleware_handles_parallel_requests_without_serializing():
    with _middleware(delay_request_ms=100, delay_response_ms=100) as url:
        request_count = 6

        def do_request() -> int:
            resp = requests.get(f"{url}/health", timeout=5.0)
            return resp.status_code

        start = time.perf_counter()
        with ThreadPoolExecutor(max_workers=request_count) as executor:
            statuses = list(executor.map(lambda _: do_request(), range(request_count)))
        elapsed_ms = (time.perf_counter() - start) * 1000

        assert statuses == [200] * request_count
        # If requests were serialized, this would be near 1200ms (6 * 200ms).
        assert elapsed_ms < 1000
        assert elapsed_ms >= 180


def test_middleware_relays_404_for_missing_key():
    with _middleware() as url:
        resp = requests.get(f"{url}/keys/nonexistent", timeout=5.0)
        assert resp.status_code == 404
        assert "nonexistent" in resp.json()["error"]


def test_middleware_relays_400_for_invalid_body():
    with _middleware() as url:
        resp = requests.post(
            f"{url}/keys/create",
            data="not json",
            headers={"Content-Type": "text/plain"},
            timeout=5.0,
        )
        assert resp.status_code == 400
        assert "error" in resp.json()


def test_middleware_relays_409_for_duplicate_keys():
    with _middleware() as url:
        create_keys_via_http(url, keys=["dup"])
        resp = create_keys_via_http(url, keys=["dup"])
        assert resp.status_code == 409
        assert "already exist" in resp.json()["error"]


def test_middleware_relays_post_create_and_delete_reset():
    with _middleware() as url:
        resp = create_keys_via_http(url, keys=["proxied"])
        assert resp.status_code == 201
        assert resp.json()["created_keys"] == 1

        resp = requests.get(f"{url}/keys/proxied", timeout=5.0)
        assert resp.status_code == 200
        assert resp.json()["file_id"] == "proxied"

        resp = requests.delete(f"{url}/keys/reset", timeout=5.0)
        assert resp.status_code == 200
        assert resp.json()["status"] == "ok"

        resp = requests.get(f"{url}/keys/proxied", timeout=5.0)
        assert resp.status_code == 404
