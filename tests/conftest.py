import os
import threading

import pytest

from server.app import create_app
from tests.utils import (
    find_free_port,
    make_test_settings,
    reset_keys_via_http,
    wait_for_server,
)


@pytest.fixture()
def client():
    app = create_app(settings=make_test_settings())
    app.testing = True
    return app.test_client()


@pytest.fixture(scope="module")
def live_server():
    external = os.environ.get("LIVE_SERVER_URL")
    if external:
        wait_for_server(external, timeout=30.0)
        yield external
        return

    app = create_app(settings=make_test_settings())
    port = find_free_port()

    threading.Thread(
        target=lambda: app.run(host="127.0.0.1", port=port, use_reloader=False),
        daemon=True,
    ).start()

    base = f"http://127.0.0.1:{port}"
    wait_for_server(base)

    yield base


@pytest.fixture(autouse=True)
def _reset_server(request):
    """Reset keys before each test that uses the live_server fixture."""
    live = (
        request.getfixturevalue("live_server")
        if "live_server" in request.fixturenames
        else None
    )
    if live is not None:
        reset_keys_via_http(live)
