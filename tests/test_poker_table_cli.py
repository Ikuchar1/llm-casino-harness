"""End-to-end tests for scripts/run_table_demo.py with a fake chat client (no Ollama)."""

import importlib.util
import json
import sys
from pathlib import Path

from tests.test_poker_table import FakeChatClient

SCRIPT = Path(__file__).resolve().parent.parent / "scripts" / "run_table_demo.py"


def run_cli(monkeypatch, *args, check=lambda model: None):
    spec = importlib.util.spec_from_file_location("run_table_demo_script", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    clients = []

    def make_client(model):
        clients.append(FakeChatClient([f"Playing it safe with {model}.\nACTION: fold"]))
        return clients[-1]

    monkeypatch.setattr(module, "make_client", make_client)
    monkeypatch.setattr(module, "check_ollama", check)
    monkeypatch.setattr(sys, "argv", ["run_table_demo.py", *args])
    return module.main(), clients


def test_the_cli_plays_the_asked_hands_with_the_model_and_writes_the_log_and_transcript(tmp_path, monkeypatch, capsys):
    out = tmp_path / "demo"

    code, clients = run_cli(monkeypatch, "--model", "qwen2.5:7b", "--hands", "3", "--seed", "4", "--out", str(out))

    assert code == 0
    rows = [json.loads(line) for line in (out / "hands.jsonl").read_text().splitlines()]
    assert len(rows) == 3 and rows[0]["players"]["Seat 1"] == "qwen2.5:7b"
    assert all(row["notes_shown"] is None for row in rows)
    assert '"Playing it safe with qwen2.5:7b."' in (out / "transcript.md").read_text()
    assert "hand 3/3" in capsys.readouterr().out


def test_the_memory_flag_turns_on_the_per_seat_notes(tmp_path, monkeypatch):
    code, _ = run_cli(monkeypatch, "--hands", "2", "--seed", "4", "--out", str(tmp_path), "--memory")

    rows = [json.loads(line) for line in (tmp_path / "hands.jsonl").read_text().splitlines()]
    assert code == 0 and rows[1]["notes_shown"].startswith("Seat 2:")


def test_the_cli_stops_before_playing_when_ollama_cannot_serve_the_model(tmp_path, monkeypatch, capsys):
    def unavailable(model):
        raise RuntimeError(f"model {model!r} is not installed")

    code, clients = run_cli(monkeypatch, "--hands", "2", "--seed", "4", "--out", str(tmp_path / "x"), check=unavailable)

    assert code == 1 and clients == []
    assert "not installed" in capsys.readouterr().err
    assert not (tmp_path / "x" / "hands.jsonl").exists()
