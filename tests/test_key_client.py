import base64
import threading
import time
from unittest.mock import patch

import pytest

from client.key_client import KeyClient, KeyClientError
from shared.models import KeyResponse, SharedKeyResponse
from tests.utils import create_keys_via_http, reset_keys_via_http

pytestmark = pytest.mark.integration


@pytest.fixture()
def key_client(live_server):
    reset_keys_via_http(live_server)
    create_keys_via_http(
        live_server,
        keys=["file123", "aaa", "bbb", "base64-test"],
        shared_keys=["shared123"],
    )
    return KeyClient(base_url=live_server)


def test_get_key_success(key_client):
    resp = key_client.get_key("file123")
    assert isinstance(resp, KeyResponse)
    assert resp.file_id == "file123"
    assert resp.key_size == 32
    assert resp.key


def test_get_key_different_file_ids(key_client):
    r1 = key_client.get_key("aaa")
    r2 = key_client.get_key("bbb")
    assert r1.file_id == "aaa"
    assert r2.file_id == "bbb"
    assert r1.key != r2.key


def test_get_key_empty_file_id_raises(key_client):
    with pytest.raises(ValueError, match="file_id must not be empty"):
        key_client.get_key("")


def test_get_key_too_long_file_id(key_client):
    with pytest.raises(KeyClientError, match="400"):
        key_client.get_key("a" * 1025)


def test_get_key_not_found(key_client):
    with pytest.raises(KeyClientError, match="404"):
        key_client.get_key("nonexistent-file")


def test_get_shared_key_success(key_client):
    resp = key_client.get_shared_key("shared123")
    assert isinstance(resp, SharedKeyResponse)
    assert resp.key_name == "shared123"
    assert resp.key_size == 32
    assert resp.key


def test_get_shared_key_empty_raises(key_client):
    with pytest.raises(ValueError, match="shared_file_id must not be empty"):
        key_client.get_shared_key("")


def test_get_shared_key_too_long(key_client):
    with pytest.raises(KeyClientError, match="400"):
        key_client.get_shared_key("a" * 1025)


def test_get_shared_key_not_found(key_client):
    with pytest.raises(KeyClientError, match="404"):
        key_client.get_shared_key("nonexistent-shared")


def test_get_shared_key_invalid_operation_raises(key_client):
    with pytest.raises(
        ValueError,
        match="operation must be either 'encrypt' or 'decrypt'",
    ):
        key_client.get_shared_key("shared123", operation="invalid")


def test_health(key_client):
    resp = key_client.health()
    assert resp["status"] == "ok"
    assert isinstance(resp["service"], str) and resp["service"]


def test_connection_refused():
    client = KeyClient(base_url="http://127.0.0.1:19999")
    with pytest.raises(KeyClientError, match="Connection failed"):
        client.get_key("any")


def test_key_is_valid_base64(key_client):
    resp = key_client.get_key("base64-test")
    raw = base64.b64decode(resp.key)
    assert len(raw) == 32


@pytest.fixture()
def cached_key_client(live_server):
    reset_keys_via_http(live_server)
    create_keys_via_http(
        live_server,
        keys=["file123", "aaa", "bbb", "base64-test"],
        shared_keys=["shared123"],
    )
    return KeyClient(base_url=live_server, use_cache=True)


def test_shared_key_cached_on_repeated_requests(cached_key_client):
    with patch.object(
        cached_key_client, "_request", wraps=cached_key_client._request
    ) as mock_req:
        r1 = cached_key_client.get_shared_key("shared123")
        r2 = cached_key_client.get_shared_key("shared123")
        r3 = cached_key_client.get_shared_key("shared123")

    assert mock_req.call_count == 1
    assert r1 == r2 == r3


def test_shared_key_not_cached_when_disabled(key_client):
    with patch.object(key_client, "_request", wraps=key_client._request) as mock_req:
        key_client.get_shared_key("shared123")
        key_client.get_shared_key("shared123")
        key_client.get_shared_key("shared123")

    assert mock_req.call_count == 3


def test_unique_key_never_cached(cached_key_client):
    with patch.object(
        cached_key_client, "_request", wraps=cached_key_client._request
    ) as mock_req:
        cached_key_client.get_key("file123")
        cached_key_client.get_key("file123")
        cached_key_client.get_key("file123")

    assert mock_req.call_count == 3


def test_shared_key_cache_thread_safe(cached_key_client):
    results = []
    errors = []

    def fetch():
        try:
            results.append(cached_key_client.get_shared_key("shared123"))
        except Exception as e:
            errors.append(e)

    threads = [threading.Thread(target=fetch) for _ in range(10)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()

    assert not errors
    assert len(results) == 10
    assert all(r == results[0] for r in results)


@pytest.fixture()
def ttl_key_client(live_server):
    reset_keys_via_http(live_server)
    create_keys_via_http(
        live_server,
        keys=["file123", "aaa", "bbb", "base64-test"],
        shared_keys=["shared123"],
    )
    return KeyClient(base_url=live_server, use_cache=True, cache_ttl=0.5)


def test_shared_key_cache_expires_after_ttl(ttl_key_client):
    with patch.object(
        ttl_key_client, "_request", wraps=ttl_key_client._request
    ) as mock_req:
        ttl_key_client.get_shared_key("shared123")
        ttl_key_client.get_shared_key("shared123")  # cached
        assert mock_req.call_count == 1

        time.sleep(0.6)  # wait for TTL to expire

        ttl_key_client.get_shared_key("shared123")  # should re-fetch
        assert mock_req.call_count == 2


def test_shared_key_cache_serves_before_ttl(ttl_key_client):
    with patch.object(
        ttl_key_client, "_request", wraps=ttl_key_client._request
    ) as mock_req:
        ttl_key_client.get_shared_key("shared123")
        time.sleep(0.2)  # well within TTL
        ttl_key_client.get_shared_key("shared123")

    assert mock_req.call_count == 1


def test_shared_key_cache_isolated_by_operation(cached_key_client):
    with patch.object(
        cached_key_client, "_request", wraps=cached_key_client._request
    ) as mock_req:
        cached_key_client.get_shared_key("shared123", operation="encrypt")
        cached_key_client.get_shared_key("shared123", operation="encrypt")
        cached_key_client.get_shared_key("shared123", operation="decrypt")
        cached_key_client.get_shared_key("shared123", operation="decrypt")

    assert mock_req.call_count == 2


def test_reset_clears_cache(live_server):
    client = KeyClient(base_url=live_server, use_cache=True)
    create_keys_via_http(live_server, shared_keys=["shared-reset"])

    with patch.object(client, "_request", wraps=client._request) as mock_req:
        client.get_shared_key("shared-reset")
        assert mock_req.call_count == 1

    client.reset()
    create_keys_via_http(live_server, shared_keys=["shared-reset"])

    with patch.object(client, "_request", wraps=client._request) as mock_req:
        client.get_shared_key("shared-reset")
        assert mock_req.call_count == 1  # re-fetched, not from old cache


def test_create_keys(live_server):
    reset_keys_via_http(live_server)
    client = KeyClient(base_url=live_server)
    result = client.create_keys(32, file_ids=["new1", "new2"])
    assert result["created_keys"] == 2
    assert result["key_size_bytes"] == 32


def test_create_keys_invalid_key_size(live_server):
    reset_keys_via_http(live_server)
    client = KeyClient(base_url=live_server)
    with pytest.raises(KeyClientError, match="400"):
        client.create_keys(16, file_ids=["f1"])


def test_create_keys_conflict(key_client, live_server):
    with pytest.raises(KeyClientError, match="409"):
        key_client.create_keys(32, file_ids=["file123"])


def test_reset(live_server):
    client = KeyClient(base_url=live_server)
    reset_keys_via_http(live_server)
    client.create_keys(32, file_ids=["temp"])
    result = client.reset()
    assert result["status"] == "ok"
    with pytest.raises(KeyClientError, match="404"):
        client.get_key("temp")
