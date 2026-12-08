from __future__ import annotations

import json
import time

import requests
from flask import Flask, Response, request
from requests.adapters import HTTPAdapter

# Following headers are excluded because they are not relevant
# to the request/response between the client and the server.
# This is to prevent protocol errors and ensures correct behavior.
HOP_BY_HOP_HEADERS = {
    "connection",
    "keep-alive",
    "proxy-authenticate",
    "proxy-authorization",
    "te",
    "trailers",
    "transfer-encoding",
    "upgrade",
    "host",
    "content-length",
}


def _build_upstream_url(upstream_base_url: str, path: str) -> str:
    upstream = upstream_base_url.rstrip("/")
    if path:
        upstream = f"{upstream}/{path}"
    query = request.query_string.decode()
    if query:
        upstream = f"{upstream}?{query}"
    return upstream


def _request_headers() -> dict[str, str]:
    return {
        key: value
        for key, value in request.headers.items()
        if key.lower() not in HOP_BY_HOP_HEADERS
    }


def _response_headers(response: requests.Response) -> dict[str, str]:
    return {
        key: value
        for key, value in response.headers.items()
        if key.lower() not in HOP_BY_HOP_HEADERS
    }


def create_app(
    upstream_base_url: str,
    delay_request_ms: int = 0,
    delay_response_ms: int = 0,
    upstream_timeout_s: float = 30.0,
) -> Flask:
    app = Flask(__name__)

    # Reuse TCP connections to upstream. Without pooling, high concurrency
    # (many parallel GETs through this proxy) exhausts ephemeral ports and
    # triggers Errno 49 (Can't assign requested address) on macOS.
    _upstream_session = requests.Session()
    adapter = HTTPAdapter(pool_connections=256, pool_maxsize=256, max_retries=0)
    _upstream_session.mount("http://", adapter)
    _upstream_session.mount("https://", adapter)

    @app.route("/", defaults={"path": ""}, methods=["GET", "POST", "DELETE"])
    @app.route("/<path:path>", methods=["GET", "POST", "DELETE"])
    def proxy(path: str):
        if delay_request_ms > 0:
            time.sleep(delay_request_ms / 1000.0)

        upstream_url = _build_upstream_url(upstream_base_url, path)
        try:
            upstream_response = _upstream_session.request(
                method=request.method,
                url=upstream_url,
                params=request.args,
                data=request.get_data(),
                headers=_request_headers(),
                timeout=upstream_timeout_s,
                allow_redirects=False,
            )
        except requests.RequestException as e:
            body = json.dumps({"error": f"upstream proxy failed: {e}"})
            return Response(body, status=502, mimetype="application/json")

        if delay_response_ms > 0:
            time.sleep(delay_response_ms / 1000.0)

        return Response(
            response=upstream_response.content,
            status=upstream_response.status_code,
            headers=_response_headers(upstream_response),
        )

    return app
