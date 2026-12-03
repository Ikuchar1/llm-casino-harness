"""Booth-readiness tests for the demo server and the blackjack export: a second device on the
LAN, a results file with a broken last line, a busy port, and an export with no runs."""

import http.client
import importlib.util
import json
import threading
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent


def load(name):
    spec = importlib.util.spec_from_file_location(f"{name}_booth_script", ROOT / "scripts" / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


server_mod = load("demo_server")
export = load("export_demo_data")

BOARD_DATA = {"scenarios": [{
    "id": "a", "legal": ["hit", "stand"], "basic": "hit",
    "seats": {"baseline": {"status": "answered", "correct": True}, "full": {"status": "answered", "correct": True}},
}]}
VISIT = {"deals": [{"id": "a", "action": "hit"}]}


@pytest.fixture
def demo(tmp_path):
    """A running server on a scratch port with scratch data and results files."""
    data_path, results_path = tmp_path / "demo_data.json", tmp_path / "visitor_results.jsonl"
    data_path.write_text(json.dumps(BOARD_DATA))
    server = server_mod.make_server("127.0.0.1", 0, data_path, results_path,
                                    poker_data_path=tmp_path / "no_poker.json",
                                    poker_results_path=tmp_path / "poker_visitor_results.jsonl")
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield server, results_path
    server.shutdown()
    server.server_close()


def post(server, path, body, host=None, origin=None):
    """POST over a raw connection so the Host header can name another address (as a LAN visitor's would)."""
    port = server.server_address[1]
    conn = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
    headers = {"Content-Type": "application/json"}
    if origin is not None:
        headers["Origin"] = origin
    if host is not None:
        conn.putrequest("POST", path, skip_host=True)
        conn.putheader("Host", host)
        payload = json.dumps(body).encode()
        for name, value in {**headers, "Content-Length": str(len(payload))}.items():
            conn.putheader(name, value)
        conn.endheaders(payload)
    else:
        conn.request("POST", path, body=json.dumps(body), headers=headers)
    status = conn.getresponse().status
    conn.close()
    return status


# ---------- a second device on the LAN ----------


@pytest.mark.parametrize("lan_host", ["10.1.75.111", "192.168.1.20", "booth-mac.local"])
def test_a_visitor_on_another_device_can_post_from_the_lan_address(demo, lan_host):
    server, results_path = demo
    port = server.server_address[1]
    address = f"{lan_host}:{port}"
    assert post(server, "/api/results", VISIT, host=address, origin=f"http://{address}") == 200
    assert len(server_mod.read_results(results_path)) == 1


@pytest.mark.parametrize("host,origin", [
    ("10.1.75.111:{port}", "http://10.9.9.9:{port}"),     # Origin names another machine
    ("10.1.75.111:{port}", "http://10.1.75.111:1"),       # another port
    ("10.1.75.111:1", "http://10.1.75.111:1"),            # Host names a port this server is not on
    ("evil.example:{port}", "http://evil.example:{port}"),  # DNS rebinding: a domain pointed here
])
def test_a_lan_origin_that_does_not_match_this_server_is_still_refused(demo, host, origin):
    server, results_path = demo
    port = server.server_address[1]
    assert post(server, "/api/results", VISIT, host=host.format(port=port), origin=origin.format(port=port)) == 403
    assert not results_path.exists()


# ---------- a results file whose last line was cut off ----------


def test_a_visitor_after_a_cut_off_last_line_is_still_counted(demo):
    server, results_path = demo
    results_path.write_text('{"deals": ["a"], "correct": [true]}\n{"deals": ["a"], "corr')
    assert post(server, "/api/results", VISIT) == 200
    assert post(server, "/api/results", VISIT) == 200
    assert len(server_mod.read_results(results_path)) == 3


# ---------- startup ----------


class FakeServer:
    """Stands in for the real server in main(): no socket, stops at once."""

    class store:
        @staticmethod
        def board():
            return {"visitors": 0}

    def serve_forever(self):
        raise KeyboardInterrupt

    def server_close(self):
        pass


def run_main(tmp_path, monkeypatch, *extra):
    data_path = tmp_path / "demo_data.json"
    data_path.write_text(json.dumps(BOARD_DATA))
    return server_mod.main(["--port", "8123", "--data", str(data_path), "--results", str(tmp_path / "r.jsonl"),
                            "--poker-data", str(tmp_path / "missing.json"), *extra])


def test_startup_line_names_the_lan_address_when_serving_other_devices(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(server_mod, "make_server", lambda *a, **k: FakeServer())
    monkeypatch.setattr(server_mod, "lan_addresses", lambda: ["10.1.75.111"])
    assert run_main(tmp_path, monkeypatch, "--host", "0.0.0.0") == 0
    assert "http://10.1.75.111:8123/" in capsys.readouterr().out


def test_startup_line_names_no_lan_address_when_serving_this_machine_only(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(server_mod, "make_server", lambda *a, **k: FakeServer())
    monkeypatch.setattr(server_mod, "lan_addresses", lambda: ["10.1.75.111"])
    assert run_main(tmp_path, monkeypatch) == 0
    assert "10.1.75.111" not in capsys.readouterr().out


def test_a_busy_port_says_so_in_one_line_and_exits_non_zero(tmp_path, monkeypatch, capsys):
    busy = server_mod.make_server("127.0.0.1", 0, tmp_path / "d.json", tmp_path / "r.jsonl")
    port = busy.server_address[1]
    try:
        data_path = tmp_path / "demo_data.json"
        data_path.write_text(json.dumps(BOARD_DATA))
        code = server_mod.main(["--port", str(port), "--data", str(data_path), "--results", str(tmp_path / "r.jsonl"),
                                "--poker-data", str(tmp_path / "missing.json")])
    finally:
        busy.server_close()
    err = capsys.readouterr().err
    assert code != 0
    assert f"Port {port} is busy — another demo server running? Find it with: lsof -ti :{port} -sTCP:LISTEN" in err
    assert "Traceback" not in err


# ---------- the export with no runs on this machine ----------


def test_export_with_no_ready_deals_refuses_to_overwrite_the_demo_data(tmp_path, capsys):
    out = tmp_path / "demo_data.json"
    out.write_text('{"committed": true}\n')
    code = export.main(["--baseline", str(tmp_path / "no_baseline"), "--full", str(tmp_path / "no_full"),
                        "--out", str(out)])
    assert code != 0
    assert out.read_text() == '{"committed": true}\n'
    err = capsys.readouterr().err
    assert "0 ready deals" in err and "--force" in err


def test_export_with_no_ready_deals_writes_when_forced(tmp_path):
    out = tmp_path / "demo_data.json"
    assert export.main(["--baseline", str(tmp_path / "no_baseline"), "--full", str(tmp_path / "no_full"),
                        "--out", str(out), "--force"]) == 0
    assert json.loads(out.read_text())["counts"]["ready"] == 0
