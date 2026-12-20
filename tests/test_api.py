import datetime as dt
import threading

import pytest
import requests

from mock_api.server import make_server
from shipfast.api import ApiClient, ApiError


@pytest.fixture
def server():
    server = make_server(port=0, slow_seconds=1.0)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield server
    server.shutdown()
    server.server_close()


def make_client(server, waits, key="dev-key"):
    return ApiClient(f"http://127.0.0.1:{server.server_port}", key, timeout=0.5, sleep=waits.append)


class FakeResponse:
    def __init__(self, status, headers=None):
        self.status_code = status
        self.headers = headers or {}

    def json(self):
        return {"ok": True}


def test_all_customers(server):
    waits = []
    customers = make_client(server, waits).get_all_customers()
    assert len(customers) == 2500
    assert waits == [0.5, 0.5]


def test_wrong_key_is_not_retried(server):
    waits = []
    with pytest.raises(ApiError) as error:
        make_client(server, waits, key="wrong").get_rates(dt.date(2026, 11, 3))
    assert error.value.status == 401
    assert waits == []
    assert len(server.state.log) == 1


def test_sunday_uses_saturday_and_is_cached(server):
    client = make_client(server, [])
    sunday = client.get_rates(dt.date(2026, 11, 8))
    requests_sent = len(server.state.log)
    assert client.get_rates(dt.date(2026, 11, 8)) == sunday
    assert client.get_rates(dt.date(2026, 11, 7)) == sunday
    assert len(server.state.log) == requests_sent


def test_usd_needs_no_request(server):
    assert make_client(server, []).get_rate(dt.date(2026, 11, 3), "USD") == 1.0
    assert server.state.log == []


def test_backoff_then_error(monkeypatch):
    monkeypatch.setattr(requests, "get", lambda *args, **kwargs: FakeResponse(503))
    waits = []
    with pytest.raises(ApiError) as error:
        ApiClient("http://api", "key", sleep=waits.append).get_json("/rates")
    assert error.value.status == 503
    assert waits == [0.5, 1.0, 2.0, 4.0]


def test_retry_after(monkeypatch):
    answers = [FakeResponse(429, {"Retry-After": "7"}), FakeResponse(200)]
    monkeypatch.setattr(requests, "get", lambda *args, **kwargs: answers.pop(0))
    waits = []
    assert ApiClient("http://api", "key", sleep=waits.append).get_json("/rates") == {"ok": True}
    assert waits == [7.0]


def test_connection_error_has_no_status(monkeypatch):
    def fail(*args, **kwargs):
        raise requests.ConnectionError

    monkeypatch.setattr(requests, "get", fail)
    with pytest.raises(ApiError) as error:
        ApiClient("http://api", "key", sleep=lambda seconds: None).get_json("/rates")
    assert error.value.status is None
