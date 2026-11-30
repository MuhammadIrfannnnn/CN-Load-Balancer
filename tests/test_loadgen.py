import io
import json
import threading
import urllib.request
import urllib.error

import pytest

import loadgen.server as api


class FakeProcess:
    def __init__(self):
        self.returncode = None
        self.stdout = io.StringIO("Mock WRK benchmark results")

    def poll(self):
        return self.returncode

    def send_signal(self, sig):
        self.returncode = 0

    def wait(self, timeout=None):
        self.returncode = 0
        return 0

    def terminate(self):
        self.returncode = -1


@pytest.fixture
def api_server():
    with api.lock:
        api.process = None
        api.result = None

    server = api.ThreadingHTTPServer(
        ("127.0.0.1", 0),
        api.Handler
    )

    thread = threading.Thread(
        target=server.serve_forever,
        daemon=True
    )
    thread.start()

    host, port = server.server_address
    base_url = f"http://{host}:{port}"

    yield base_url

    server.shutdown()
    server.server_close()
    thread.join()

    with api.lock:
        api.process = None
        api.result = None


def send_request(url, method="GET", data=None):
    body = None

    if data is not None:
        body = json.dumps(data).encode()

    request = urllib.request.Request(
        url,
        data=body,
        method=method,
        headers={"Content-Type": "application/json"}
    )

    try:
        with urllib.request.urlopen(request) as response:
            return response.status, json.loads(response.read())

    except urllib.error.HTTPError as error:
        return error.code, json.loads(error.read())


def test_initial_status(api_server):
    status, data = send_request(api_server + "/status")

    assert status == 200
    assert data["running"] is False
    assert data["result"] is None


@pytest.mark.parametrize("payload", [
    {"threads": 0, "connections": 10, "duration": 30},
    {"threads": 9, "connections": 10, "duration": 30},
    {"threads": 2, "connections": 0, "duration": 30},
    {"threads": 2, "connections": 51, "duration": 30},
    {"threads": 2, "connections": 10, "duration": 0},
    {"threads": 2, "connections": 10, "duration": 121},
    {"threads": True, "connections": 10, "duration": 30},
])
def test_invalid_settings(api_server, payload):
    status, data = send_request(
        api_server + "/start",
        "POST",
        payload
    )

    assert status == 400
    assert "error" in data


def test_start_traffic(api_server, monkeypatch):
    fake_process = FakeProcess()
    captured = {}

    def fake_popen(command, **kwargs):
        captured["command"] = command
        return fake_process

    monkeypatch.setattr(api.subprocess, "Popen", fake_popen)

    status, data = send_request(
        api_server + "/start",
        "POST",
        {"threads": 2, "connections": 10, "duration": 30}
    )

    assert status == 202
    assert data["message"] == "Traffic generation started"
    assert captured["command"] == [
        "wrk",
        "-t2",
        "-c10",
        "-d30s",
        "--latency",
        api.TARGET
    ]


def test_prevent_simultaneous_tests(api_server, monkeypatch):
    fake_process = FakeProcess()

    monkeypatch.setattr(
        api.subprocess,
        "Popen",
        lambda *args, **kwargs: fake_process
    )

    payload = {
        "threads": 1,
        "connections": 2,
        "duration": 5
    }

    first_status, _ = send_request(
        api_server + "/start", "POST", payload
    )

    second_status, data = send_request(
        api_server + "/start", "POST", payload
    )

    assert first_status == 202
    assert second_status == 409
    assert "already running" in data["error"]


def test_stop_traffic(api_server, monkeypatch):
    fake_process = FakeProcess()

    monkeypatch.setattr(
        api.subprocess,
        "Popen",
        lambda *args, **kwargs: fake_process
    )

    payload = {
        "threads": 1,
        "connections": 2,
        "duration": 5
    }

    send_request(api_server + "/start", "POST", payload)

    status, data = send_request(
        api_server + "/stop",
        "POST"
    )

    assert status == 200
    assert data["message"] == "Traffic generation stopped"
    assert "Mock WRK benchmark results" in data["result"]


def test_stop_when_idle(api_server):
    status, data = send_request(
        api_server + "/stop",
        "POST"
    )

    assert status == 400
    assert data["error"] == "No traffic test is running"


def test_unknown_endpoint(api_server):
    status, data = send_request(api_server + "/unknown")

    assert status == 404
    assert data["error"] == "Not found"


@pytest.fixture
def reset_network_state():
    api.network_state.update({
        "profile": "normal",
        "delay": 0,
        "loss": 0,
        "bandwidth": 1000,
        "active": False
    })


def test_network_initial_status(api_server, reset_network_state):
    status, data = send_request(api_server + "/network/status")

    assert status == 200
    assert data["profile"] == "normal"
    assert data["active"] is False


def test_network_profiles(api_server):
    status, data = send_request(api_server + "/network/profiles")

    assert status == 200
    assert set(data) == {"normal", "good", "moderate", "poor"}


@pytest.mark.parametrize("profile,delay,loss,bandwidth", [
    ("good", 20, 0, 50),
    ("moderate", 100, 2, 10),
    ("poor", 200, 5, 2),
])
def test_apply_network_profile(
    api_server, reset_network_state, monkeypatch,
    profile, delay, loss, bandwidth
):
    captured = {}

    def fake_apply(d, l, b):
        captured.update({"delay": d, "loss": l, "bandwidth": b})

    monkeypatch.setattr(api, "apply_network_conditions", fake_apply)

    status, data = send_request(
        api_server + "/network/apply",
        "POST",
        {"profile": profile}
    )

    assert status == 200
    assert captured == {
        "delay": delay,
        "loss": loss,
        "bandwidth": bandwidth
    }
    assert data["profile"] == profile
    assert data["active"] is True


def test_apply_custom_network_conditions(
    api_server, reset_network_state, monkeypatch
):
    captured = {}

    def fake_apply(delay, loss, bandwidth):
        captured.update({
            "delay": delay,
            "loss": loss,
            "bandwidth": bandwidth
        })

    monkeypatch.setattr(api, "apply_network_conditions", fake_apply)

    status, data = send_request(
        api_server + "/network/apply",
        "POST",
        {
            "profile": "custom",
            "delay": 75,
            "loss": 1,
            "bandwidth": 25
        }
    )

    assert status == 200
    assert captured == {
        "delay": 75,
        "loss": 1,
        "bandwidth": 25
    }
    assert data["profile"] == "custom"


def test_apply_normal_profile(
    api_server, reset_network_state, monkeypatch
):
    called = []
    monkeypatch.setattr(
        api, "reset_network_conditions",
        lambda: called.append(True)
    )

    status, data = send_request(
        api_server + "/network/apply",
        "POST",
        {"profile": "normal"}
    )

    assert status == 200
    assert called == [True]
    assert data["profile"] == "normal"
    assert data["active"] is False


def test_reset_network(
    api_server, reset_network_state, monkeypatch
):
    api.network_state.update({
        "profile": "poor",
        "delay": 200,
        "loss": 5,
        "bandwidth": 2,
        "active": True
    })

    called = []
    monkeypatch.setattr(
        api, "reset_network_conditions",
        lambda: called.append(True)
    )

    status, data = send_request(
        api_server + "/network/reset",
        "POST"
    )

    assert status == 200
    assert called == [True]
    assert data["profile"] == "normal"
    assert data["active"] is False
    assert data["delay"] == 0
    assert data["loss"] == 0
    assert data["bandwidth"] == 1000


@pytest.mark.parametrize("payload", [
    {"profile": "unknown"},
    {"profile": "custom", "delay": -1, "loss": 0, "bandwidth": 10},
    {"profile": "custom", "delay": 301, "loss": 0, "bandwidth": 10},
    {"profile": "custom", "delay": 10, "loss": 11, "bandwidth": 10},
    {"profile": "custom", "delay": 10, "loss": 0, "bandwidth": 0},
    {"profile": "custom", "delay": True, "loss": 0, "bandwidth": 10},
    {"profile": "custom", "delay": 10, "loss": 0, "bandwidth": True},
])
def test_invalid_network_settings(
    api_server, reset_network_state, payload
):
    status, data = send_request(
        api_server + "/network/apply",
        "POST",
        payload
    )

    assert status == 400
    assert "error" in data


def test_prevent_network_change_during_traffic(
    api_server, reset_network_state, monkeypatch
):
    fake_process = FakeProcess()

    monkeypatch.setattr(
        api.subprocess,
        "Popen",
        lambda *args, **kwargs: fake_process
    )

    monkeypatch.setattr(
        api, "apply_network_conditions",
        lambda *args: pytest.fail("Network conditions should not change")
    )

    send_request(
        api_server + "/start",
        "POST",
        {"threads": 1, "connections": 2, "duration": 5}
    )

    status, data = send_request(
        api_server + "/network/apply",
        "POST",
        {"profile": "moderate"}
    )

    assert status == 409
    assert "Stop traffic generation" in data["error"]
