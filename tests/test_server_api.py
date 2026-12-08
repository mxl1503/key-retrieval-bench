import base64

import pytest

from tests.utils import create_keys_via_client, reset_keys_via_client

pytestmark = pytest.mark.unit


def _assert_base64_key(key_b64: str, expected_bytes: int) -> None:
    raw = base64.b64decode(key_b64, validate=True)
    assert len(raw) == expected_bytes


# --- Health ---


def test_health(client):
    res = client.get("/health")
    assert res.status_code == 200
    payload = res.get_json()

    assert isinstance(payload, dict)
    assert isinstance(payload.get("status"), str)
    assert isinstance(payload.get("service"), str)
    assert isinstance(payload.get("version"), str)


# --- POST /keys/create ---


def test_keys_create_unique_keys(client):
    res = create_keys_via_client(client, keys=["file1", "file2"])
    assert res.status_code == 201
    payload = res.get_json()
    assert payload["created_keys"] == 2
    assert payload["created_shared_keys"] == 0
    assert payload["key_size_bytes"] == 32


def test_keys_create_shared_keys(client):
    res = create_keys_via_client(client, shared_keys=["master"])
    assert res.status_code == 201
    payload = res.get_json()
    assert payload["created_keys"] == 0
    assert payload["created_shared_keys"] == 1


def test_keys_create_both(client):
    res = create_keys_via_client(client, keys=["f1"], shared_keys=["master"])
    assert res.status_code == 201
    payload = res.get_json()
    assert payload["created_keys"] == 1
    assert payload["created_shared_keys"] == 1


def test_keys_create_empty(client):
    res = create_keys_via_client(client, keys=[], shared_keys=[])
    assert res.status_code == 201
    payload = res.get_json()
    assert payload["created_keys"] == 0
    assert payload["created_shared_keys"] == 0


def test_keys_create_no_body(client):
    res = client.post("/keys/create")
    assert res.status_code == 400
    assert "error" in res.get_json()


def test_keys_create_invalid_body(client):
    res = client.post("/keys/create", data="not json", content_type="text/plain")
    assert res.status_code == 400
    assert "error" in res.get_json()


def test_keys_create_bad_keys_type(client):
    body = {"key_size": 32, "keys": "not a list"}
    res = client.post("/keys/create", json=body)
    assert res.status_code == 400
    assert "error" in res.get_json()


def test_keys_create_missing_key_size(client):
    res = client.post("/keys/create", json={"keys": ["f1"]})
    assert res.status_code == 400
    assert "key_size" in res.get_json()["error"]


def test_keys_create_invalid_key_size(client):
    res = client.post("/keys/create", json={"key_size": 16, "keys": ["f1"]})
    assert res.status_code == 400
    assert "key_size" in res.get_json()["error"]


def test_keys_create_conflict(client):
    create_keys_via_client(client, keys=["dup"])
    res = create_keys_via_client(client, keys=["dup"])
    assert res.status_code == 409
    assert "already exist" in res.get_json()["error"]


def test_keys_create_64_bytes(client):
    create_keys_via_client(client, key_size=64, keys=["xts_file"])
    res = client.get("/keys/xts_file")
    assert res.status_code == 200
    _assert_base64_key(res.get_json()["key"], 64)


def test_keys_create_32_bytes(client):
    create_keys_via_client(client, keys=["gcm_file"])
    res = client.get("/keys/gcm_file")
    assert res.status_code == 200
    _assert_base64_key(res.get_json()["key"], 32)


# --- DELETE /keys/reset ---


def test_keys_reset(client):
    create_keys_via_client(client, keys=["to_delete"])
    assert client.get("/keys/to_delete").status_code == 200

    res = reset_keys_via_client(client)
    assert res.status_code == 200
    assert res.get_json()["status"] == "ok"

    assert client.get("/keys/to_delete").status_code == 404


def test_keys_reset_allows_recreate(client):
    create_keys_via_client(client, keys=["reuse"])
    reset_keys_via_client(client)
    res = create_keys_via_client(client, keys=["reuse"])
    assert res.status_code == 201


# --- GET /keys/<file_id> ---


def test_keys_file_create_and_retrieve(client):
    create_keys_via_client(client, keys=["file123"])

    res = client.get("/keys/file123")
    assert res.status_code == 200
    payload = res.get_json()

    assert payload["file_id"] == "file123"
    assert payload["key_size"] == 32
    _assert_base64_key(payload["key"], 32)


def test_keys_file_different_ids_different_keys(client):
    create_keys_via_client(client, keys=["aaa", "bbb"])

    r1 = client.get("/keys/aaa")
    r2 = client.get("/keys/bbb")
    assert r1.get_json()["key"] != r2.get_json()["key"]


def test_keys_file_not_found(client):
    res = client.get("/keys/unknown-file")
    assert res.status_code == 404
    payload = res.get_json()
    assert "error" in payload
    assert "unknown-file" in payload["error"]


def test_keys_file_rejects_too_long(client):
    res = client.get("/keys/" + ("a" * 1025))
    assert res.status_code == 400
    payload = res.get_json()
    assert isinstance(payload.get("error"), str)


# --- GET /keys/shared/<shared_file_id> ---


def test_keys_shared_create_and_retrieve(client):
    create_keys_via_client(client, shared_keys=["master"])

    res = client.get("/keys/shared/master")
    assert res.status_code == 200
    payload = res.get_json()

    assert payload["key_name"] == "master"
    assert payload["key_size"] == 32
    _assert_base64_key(payload["key"], 32)


def test_keys_shared_not_found(client):
    res = client.get("/keys/shared/no-such-key")
    assert res.status_code == 404
    payload = res.get_json()
    assert "error" in payload
    assert "no-such-key" in payload["error"]


def test_keys_shared_rejects_too_long(client):
    res = client.get("/keys/shared/" + ("a" * 1025))
    assert res.status_code == 400
    payload = res.get_json()
    assert isinstance(payload.get("error"), str)
