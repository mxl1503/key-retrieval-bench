import pytest

from client.key_client import KeyClient
from shared.models import KeyResponse
from tests.utils import create_keys_via_http, reset_keys_via_http

pytestmark = pytest.mark.integration


def test_client_can_request_and_receive_key(live_server):
    reset_keys_via_http(live_server)
    create_keys_via_http(live_server, keys=["file123"])

    client = KeyClient(base_url=live_server)

    response = client.get_key("file123")

    assert isinstance(response, KeyResponse)
    assert response.key_size == 32
    assert response.key
