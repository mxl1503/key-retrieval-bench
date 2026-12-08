import time
from concurrent.futures import ThreadPoolExecutor

import pytest
import requests

from middleware.app import create_app as create_middleware_app
from server.app import create_app as create_server_app
from server.concurrency import ConcurrencyMiddleware
from server.config import Settings
from tests.utils import create_keys_via_http, make_test_settings, serve_app

# --- Structural ---


@pytest.mark.unit
def test_create_app_installs_middleware_when_max_workers_set():
    settings = Settings(service="t", version="0", max_workers=4)
    app = create_server_app(settings)
    assert isinstance(app.wsgi_app, ConcurrencyMiddleware)


@pytest.mark.unit
def test_create_app_no_middleware_when_max_workers_unset():
    app = create_server_app(make_test_settings())
    assert not isinstance(app.wsgi_app, ConcurrencyMiddleware)


# --- Behavioural: server with request_delay_ms (TPM simulation) ---


@pytest.mark.integration
def test_throttled_server_serialises_requests():
    """With max_workers=2 and request_delay_ms=100, 20 requests should
    complete in ~1.0s (10 batches of 2), not ~0.1s (unlimited)."""
    max_workers = 2
    num_requests = 20
    delay_ms = 100

    settings = Settings(
        service="t",
        version="0",
        max_workers=max_workers,
        request_delay_ms=delay_ms,
    )
    app = create_server_app(settings)

    with serve_app(app) as base:
        create_keys_via_http(base, keys=[f"thr_{i}" for i in range(num_requests)])

        def fetch(i: int) -> int:
            return requests.get(f"{base}/keys/thr_{i}", timeout=10).status_code

        wall_start = time.perf_counter()
        with ThreadPoolExecutor(max_workers=num_requests) as ex:
            statuses = list(ex.map(fetch, range(num_requests)))
        wall_elapsed = time.perf_counter() - wall_start

        assert statuses == [200] * num_requests
        expected = (delay_ms / 1000) * (num_requests / max_workers)
        assert wall_elapsed >= expected * 0.8, (
            f"Finished too fast ({wall_elapsed:.3f}s); "
            f"concurrency limit may not be working"
        )
        assert wall_elapsed <= expected * 1.5, (
            f"Took too long ({wall_elapsed:.3f}s); "
            f"requests may be running sequentially instead of "
            f"{max_workers} at a time"
        )


@pytest.mark.integration
def test_unlimited_server_does_not_serialise():
    """Without max_workers, 20 requests with request_delay_ms=100 all
    run in parallel and complete in ~0.1s."""
    num_requests = 20
    delay_ms = 100

    settings = Settings(service="t", version="0", request_delay_ms=delay_ms)
    app = create_server_app(settings)

    with serve_app(app) as base:
        create_keys_via_http(base, keys=[f"unlim_{i}" for i in range(num_requests)])

        def fetch(i: int) -> int:
            return requests.get(f"{base}/keys/unlim_{i}", timeout=10).status_code

        wall_start = time.perf_counter()
        with ThreadPoolExecutor(max_workers=num_requests) as ex:
            statuses = list(ex.map(fetch, range(num_requests)))
        wall_elapsed = time.perf_counter() - wall_start

        assert statuses == [200] * num_requests
        assert wall_elapsed < (delay_ms / 1000) * 3, (
            f"Took too long ({wall_elapsed:.3f}s); requests should have run in parallel"
        )


def test_request_delay_not_applied_to_health():
    """Health endpoint must respond quickly even with a large request delay."""
    settings = Settings(service="t", version="0", request_delay_ms=5000)
    app = create_server_app(settings)

    with serve_app(app) as base:
        wall_start = time.perf_counter()
        resp = requests.get(f"{base}/health", timeout=2)
        wall_elapsed = time.perf_counter() - wall_start

        assert resp.status_code == 200
        assert wall_elapsed < 1.0, (
            f"Health took {wall_elapsed:.3f}s; request_delay_ms should not apply"
        )


# --- Integration: concurrency middleware + latency middleware ---


@pytest.mark.integration
def test_concurrency_does_not_serialise_latency():
    """With max_workers=2 on the server and 100ms latency in the
    proxy, 20 concurrent requests should complete in roughly the
    latency time (~100ms + overhead), not serialised through
    the server's concurrency limit."""
    max_workers = 2
    num_requests = 20

    settings = Settings(service="t", version="0", max_workers=max_workers)
    server_app = create_server_app(settings)

    with serve_app(server_app) as server_url:
        create_keys_via_http(
            server_url,
            keys=[f"lat_{i}" for i in range(num_requests)],
        )

        middleware_app = create_middleware_app(
            upstream_base_url=server_url,
            delay_request_ms=50,
            delay_response_ms=50,
            upstream_timeout_s=5.0,
        )

        with serve_app(middleware_app) as proxy_url:

            def fetch(i: int) -> int:
                return requests.get(f"{proxy_url}/keys/lat_{i}", timeout=10).status_code

            wall_start = time.perf_counter()
            with ThreadPoolExecutor(max_workers=num_requests) as ex:
                statuses = list(ex.map(fetch, range(num_requests)))
            elapsed_ms = (time.perf_counter() - wall_start) * 1000

            assert statuses == [200] * num_requests
            # Latency is ~100ms and happens in the proxy,
            # not behind the server semaphore, so all 20
            # requests should overlap and finish well under
            # serialised time (20 * 100ms = 2000ms).
            assert elapsed_ms < 500, (
                f"Took {elapsed_ms:.0f}ms; latency should not "
                f"be serialised by the server concurrency limit"
            )
            assert elapsed_ms >= 100, (
                f"Finished in {elapsed_ms:.0f}ms; expected at least ~100ms from latency"
            )
