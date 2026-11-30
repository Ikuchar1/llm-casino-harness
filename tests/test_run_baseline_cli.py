"""Tests for scripts/run_baseline.py, with Ollama replaced by fakes (no real model calls)."""

import importlib.util
import json
import sys
from pathlib import Path

import pytest

from agent.config import HarnessConfig, get_config
from agent.ollama_client import ChatReply
from agent.prompt import ODDS_HEADER, SELF_EVAL_VERSION, build_system_prompt
from agent.strategy_info import STRATEGY_INFO_VERSION, principles_block
from blackjack.rules import DEFAULT_RULES

SCRIPT = Path(__file__).resolve().parent.parent / "scripts" / "run_baseline.py"


def load_script():
    spec = importlib.util.spec_from_file_location("run_baseline_script", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class FakeClient:
    """Stands in for OllamaClient: always stands."""

    def __init__(self, model):
        self.model = model

    def chat(self, system, user):
        return ChatReply(content="Standing.\nACTION: stand", done_reason="stop", eval_count=5, latency_s=0.1)

    def chat_messages(self, messages):
        return ChatReply(content="Still standing.\nACTION: stand", done_reason="stop", eval_count=6, latency_s=0.2)


def test_metadata_records_the_ollama_host_url(tmp_path, monkeypatch):
    module = load_script()
    monkeypatch.setattr(module, "OllamaClient", FakeClient)
    monkeypatch.setattr(module, "get_model_digest", lambda model: "sha256:fake")
    monkeypatch.setattr(module, "get_ollama_version", lambda: "0.0-test")
    monkeypatch.setenv("OLLAMA_HOST", "127.0.0.1:20123")
    monkeypatch.setattr(sys, "argv", ["run_baseline.py", "--hands", "2", "--seed", "2026", "--out", str(tmp_path / "run")])

    assert module.main() == 0

    metadata = json.loads((tmp_path / "run" / "metadata.json").read_text())
    assert metadata["ollama_url"] == "http://127.0.0.1:20123"
    assert metadata["n_hands"] == 2


def test_metadata_records_the_platform(tmp_path, monkeypatch):
    module = load_script()
    monkeypatch.setattr(module, "OllamaClient", FakeClient)
    monkeypatch.setattr(module, "get_model_digest", lambda model: "sha256:fake")
    monkeypatch.setattr(module, "get_ollama_version", lambda: "0.0-test")
    fake = {"hostname": "c1234", "platform": "Linux-x86_64", "gpus": ["NVIDIA L40S"], "slurm_job_id": "42"}
    monkeypatch.setattr(module, "platform_info", lambda: fake)
    monkeypatch.setattr(sys, "argv", ["run_baseline.py", "--hands", "1", "--seed", "2026", "--out", str(tmp_path / "run")])

    assert module.main() == 0

    metadata = json.loads((tmp_path / "run" / "metadata.json").read_text())
    assert {k: metadata[k] for k in fake} == fake


# --- --config ------------------------------------------------------------------------


def run_with(module, monkeypatch, tmp_path, *extra, ollama_version="0.0-test"):
    monkeypatch.setattr(module, "OllamaClient", FakeClient)
    monkeypatch.setattr(module, "get_model_digest", lambda model: "sha256:fake")
    monkeypatch.setattr(module, "get_ollama_version", lambda: ollama_version)
    out = tmp_path / "run"
    monkeypatch.setattr(sys, "argv", ["run_baseline.py", "--hands", "2", "--seed", "2026", "--out", str(out), *extra])
    return module.main(), out


def test_default_config_is_baseline(tmp_path, monkeypatch):
    module = load_script()
    code, out = run_with(module, monkeypatch, tmp_path)
    assert code == 0
    metadata = json.loads((out / "metadata.json").read_text())
    assert metadata["harness_config"] == "baseline"
    assert metadata["harness_flags"] == get_config("baseline").flags()
    assert metadata["run_id"].startswith("baseline_")


def test_prob_config_is_recorded_and_puts_odds_in_the_prompt(tmp_path, monkeypatch):
    module = load_script()
    code, out = run_with(module, monkeypatch, tmp_path, "--config", "prob")
    assert code == 0
    metadata = json.loads((out / "metadata.json").read_text())
    assert metadata["harness_config"] == "prob"
    assert metadata["harness_flags"] == get_config("prob").flags()
    assert metadata["run_id"].startswith("prob_")
    rows = [json.loads(line) for line in (out / "decisions.jsonl").read_text().splitlines()]
    assert rows and all(r["harness_config"] == "prob" and ODDS_HEADER in r["prompt"]["user"] for r in rows)


def test_resume_refuses_a_different_config(tmp_path, monkeypatch):
    module = load_script()
    run_with(module, monkeypatch, tmp_path)
    with pytest.raises(SystemExit, match="harness_config"):
        run_with(module, monkeypatch, tmp_path, "--config", "prob")


def test_unbuilt_config_fails_before_writing_anything(tmp_path, monkeypatch, capsys):
    module = load_script()
    monkeypatch.setattr(module, "get_config", lambda name: HarnessConfig("baseline", memory=True))
    code, out = run_with(module, monkeypatch, tmp_path)
    assert code == 2
    assert "not built yet" in capsys.readouterr().err
    assert not out.exists()


def test_baseline_metadata_keeps_the_baseline_system_prompt_and_no_component_versions(tmp_path, monkeypatch):
    module = load_script()
    code, out = run_with(module, monkeypatch, tmp_path)
    metadata = json.loads((out / "metadata.json").read_text())
    assert metadata["system_prompt"] == build_system_prompt(DEFAULT_RULES)
    assert "strategy_info_version" not in metadata and "self_eval_version" not in metadata
    rows = [json.loads(line) for line in (out / "decisions.jsonl").read_text().splitlines()]
    assert all("self_eval" not in r for r in rows)


def test_prob_strat_self_records_versions_principles_and_self_eval_rows(tmp_path, monkeypatch):
    module = load_script()
    code, out = run_with(module, monkeypatch, tmp_path, "--config", "prob_strat_self")
    assert code == 0
    metadata = json.loads((out / "metadata.json").read_text())
    assert metadata["strategy_info_version"] == STRATEGY_INFO_VERSION
    assert metadata["self_eval_version"] == SELF_EVAL_VERSION
    assert metadata["system_prompt"] == build_system_prompt(DEFAULT_RULES) + "\n\n" + principles_block()
    rows = [json.loads(line) for line in (out / "decisions.jsonl").read_text().splitlines()]
    assert rows and all(r["self_eval"]["second_raw"] == "Still standing.\nACTION: stand" for r in rows)
    assert all(r["prompt"]["system"] == metadata["system_prompt"] for r in rows)


def test_unknown_config_is_rejected(tmp_path, monkeypatch):
    module = load_script()
    with pytest.raises(SystemExit):
        run_with(module, monkeypatch, tmp_path, "--config", "memory")


# --- resume checks the component text versions -----------------------------------------


def rewrite_metadata(out, **changes):
    path = out / "metadata.json"
    metadata = json.loads(path.read_text())
    metadata.update(changes)
    path.write_text(json.dumps(metadata))


def test_resume_refuses_an_older_self_eval_version(tmp_path, monkeypatch):
    module = load_script()
    run_with(module, monkeypatch, tmp_path, "--config", "self")
    rewrite_metadata(tmp_path / "run", self_eval_version="self-eval-v1")
    with pytest.raises(SystemExit, match="self_eval_version"):
        run_with(module, monkeypatch, tmp_path, "--config", "self")


def test_resume_refuses_an_older_strategy_info_version(tmp_path, monkeypatch):
    module = load_script()
    run_with(module, monkeypatch, tmp_path, "--config", "prob_strat_self")
    rewrite_metadata(tmp_path / "run", strategy_info_version="strategy-info-v0")
    with pytest.raises(SystemExit, match="strategy_info_version"):
        run_with(module, monkeypatch, tmp_path, "--config", "prob_strat_self")


@pytest.mark.parametrize("config", ["self", "prob_strat_self"])
def test_resume_accepts_matching_component_versions(tmp_path, monkeypatch, config):
    module = load_script()
    run_with(module, monkeypatch, tmp_path, "--config", config)
    code, out = run_with(module, monkeypatch, tmp_path, "--config", config)
    assert code == 0
    assert len(json.loads((out / "metadata.json").read_text())["sessions"]) == 2


def test_resume_of_a_baseline_run_without_component_version_keys_still_works(tmp_path, monkeypatch):
    # Baseline runs (including those from before these keys existed) never record them.
    module = load_script()
    run_with(module, monkeypatch, tmp_path)
    metadata = json.loads((tmp_path / "run" / "metadata.json").read_text())
    assert "self_eval_version" not in metadata and "strategy_info_version" not in metadata
    code, _ = run_with(module, monkeypatch, tmp_path)
    assert code == 0


def test_resume_after_the_ollama_version_changed_exits_1_plays_nothing_and_keeps_the_recorded_version(
        tmp_path, monkeypatch, capsys):
    module = load_script()
    run_with(module, monkeypatch, tmp_path)
    hands_before = (tmp_path / "run" / "hands.jsonl").read_text()

    code, out = run_with(module, monkeypatch, tmp_path, "--hands", "4", ollama_version="0.0-newer")

    assert code == 1
    assert "ollama_version changed" in capsys.readouterr().err
    metadata = json.loads((out / "metadata.json").read_text())
    assert metadata["ollama_version"] == "0.0-test" and len(metadata["sessions"]) == 1
    assert (out / "hands.jsonl").read_text() == hands_before


def test_resume_with_the_same_ollama_version_keeps_running(tmp_path, monkeypatch):
    module = load_script()
    run_with(module, monkeypatch, tmp_path)

    code, out = run_with(module, monkeypatch, tmp_path)

    assert code == 0
    assert json.loads((out / "metadata.json").read_text())["ollama_version"] == "0.0-test"
