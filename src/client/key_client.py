from __future__ import annotations

import threading
import time
from typing import Any, Literal

import requests
from requests.adapters import HTTPAdapter

from shared.models import KeyResponse, SharedKeyResponse


class KeyClientError(Exception):
    """Raised when a key request fails."""


class KeyClient:
    def __init__(
        self,
        base_url: str,
        timeout: float = 100.0,
        use_cache: bool = False,
        cache_ttl: float = 300.0,
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout
        self._use_cache = use_cache
        self._cache_ttl = cache_ttl
        self._encrypt_cache: dict[str, tuple[SharedKeyResponse, float]] = {}
        self._decrypt_cache: dict[str, tuple[SharedKeyResponse, float]] = {}
        self._cache_lock = threading.Lock()
        self._session = requests.Session()
        adapter = HTTPAdapter(pool_connections=256, pool_maxsize=256, max_retries=0)
        self._session.mount("http://", adapter)
        self._session.mount("https://", adapter)

    def create_keys(
        self,
        key_size: int,
        file_ids: list[str] = [],
        shared_ids: list[str] = [],
    ) -> dict:
        """Ask the server to generate keys for the given identifiers."""
        payload: dict[str, Any] = {"key_size": key_size}
        if len(file_ids) != 0:
            payload["keys"] = file_ids
        if len(shared_ids) != 0:
            payload["shared_keys"] = shared_ids
        url = f"{self.base_url}/keys/create"
        return self._post(url, json=payload)

    def get_key(self, file_id: str) -> KeyResponse:
        if not file_id:
            raise ValueError("file_id must not be empty")

        url = f"{self.base_url}/keys/{file_id}"
        response = self._get(url)
        return KeyResponse(
            file_id=response["file_id"],
            key=response["key"],
            key_size=response["key_size"],
        )

    def get_shared_key(
        self, shared_file_id: str, operation: Literal["encrypt", "decrypt"] = "encrypt"
    ) -> SharedKeyResponse:
        if not shared_file_id:
            raise ValueError("shared_file_id must not be empty")
        if operation not in ("encrypt", "decrypt"):
            raise ValueError("operation must be either 'encrypt' or 'decrypt'")

        if self._use_cache:
            cache = (
                self._encrypt_cache if operation == "encrypt" else self._decrypt_cache
            )
            # fast path: no lock (safe under CPython GIL)
            cached = cache.get(shared_file_id)
            if cached is not None:
                response, cached_at = cached
                if time.monotonic() - cached_at <= self._cache_ttl:
                    return response
            with self._cache_lock:  # slow path: double-checked locking
                cached = cache.get(shared_file_id)
                if cached is not None:
                    response, cached_at = cached
                    if time.monotonic() - cached_at <= self._cache_ttl:
                        return response
                result = self._fetch_shared_key(shared_file_id)
                cache[shared_file_id] = (result, time.monotonic())
                return result

        return self._fetch_shared_key(shared_file_id)

    def _fetch_shared_key(self, shared_file_id: str) -> SharedKeyResponse:
        url = f"{self.base_url}/keys/shared/{shared_file_id}"
        response = self._get(url)
        return SharedKeyResponse(
            key_name=response["key_name"],
            key=response["key"],
            key_size=response["key_size"],
        )

    def reset(self) -> dict:
        """Delete all keys from the server."""
        url = f"{self.base_url}/keys/reset"
        result = self._delete(url)
        self._encrypt_cache.clear()
        self._decrypt_cache.clear()
        return result

    def health(self) -> dict:
        url = f"{self.base_url}/health"
        return self._get(url)

    # ------------------------------------------------------------------
    # HTTP helpers
    # ------------------------------------------------------------------

    def _get(self, url: str) -> dict:
        return self._request("GET", url)

    def _post(self, url: str, json: Any = None) -> dict:
        return self._request("POST", url, json=json)

    def _delete(self, url: str) -> dict:
        return self._request("DELETE", url)

    def _request(self, method: str, url: str, **kwargs: Any) -> dict:
        try:
            response = self._session.request(
                method,
                url,
                timeout=self.timeout,
                **kwargs,
            )
        except requests.ConnectionError as e:
            raise KeyClientError(f"Connection failed: {e}") from e
        except requests.Timeout as e:
            raise KeyClientError(f"Request timed out: {e}") from e

        if response.status_code not in (200, 201):
            error_msg = response.json().get("error", "Unknown error")
            raise KeyClientError(f"Server returned {response.status_code}: {error_msg}")

        return response.json()
