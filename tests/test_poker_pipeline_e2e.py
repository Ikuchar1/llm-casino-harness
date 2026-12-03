"""The poker pipeline end to end, the way hcc/setup.md runs it, on tiny matches (no Ollama, no network).

scripts/run_poker.py plays the 3 leak bots and the control in the plain and memory setups into
results/poker_runs/<model>/<setup>/<bot>/ (the hcc/poker_run.sbatch layout), with a fake Ollama
client that picks a menu item from a hash of the prompt. Then scripts/analyze_poker.py summarizes
the 8 runs, --compare pairs plain with memory per bot, --holm adjusts the 3 leak-bot compares, and
scripts/plot_poker.py draws the figures. run_poker.py is called in-process (its Ollama seam is a
module attribute); the analysis and plot scripts through their main(argv).
"""

import hashlib
import importlib.util
import json
import re
import sys
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parent.parent / "scripts"

MODEL = "qwen2.5:7b"
MODEL_DIR = "qwen2.5-7b"
SETUPS = ("plain", "memory")
LEAK_BOTS = ("calling_station", "maniac", "rock")
BOTS = (*LEAK_BOTS, "control")
SEED = 2026
PAIRS = 6
FIGURES = ("exploit_by_bot", "exploit_over_match", "bb100_by_bot", "memory_timeline", "fallback_clamp")

_MENU_ITEM = re.compile(r"^\d+\. (\S+) - ", re.MULTILINE)


def load_script(name):
    spec = importlib.util.spec_from_file_location(f"{name}_e2e", SCRIPTS / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class HashedMenuOllama:
    """Stands in for OllamaClient: answers a decision prompt with a menu item picked from a hash
    of the prompt (the same prompt always gets the same answer, so a resume replays exactly),
    and a notes rewrite with a reply that has no notes."""

    def __init__(self, model, **kwargs):
        self.model = model

    def chat(self, system, user):
        from agent.ollama_client import ChatReply

        menu = _MENU_ITEM.findall(user.split("Legal actions:")[-1]) if "Legal actions:" in user else []
        if menu:
            pick = menu[int(hashlib.sha256(user.encode()).hexdigest(), 16) % len(menu)]
            content = f"ACTION: {pick}"
        else:
            content = "no notes yet"
        return ChatReply(content=content, done_reason="stop", eval_count=5, latency_s=0.01, prompt_eval_count=400)

    def chat_messages(self, messages):
        return self.chat(messages[0]["content"], messages[-1]["content"])


def run_poker(monkeypatch, out, setup, bot, pairs):
    """`run_poker.py --model qwen2.5:7b --bot <bot> --pairs N --seed 2026 --setup <setup> --out <out>`."""
    module = load_script("run_poker")
    monkeypatch.setattr(module, "OllamaClient", HashedMenuOllama)
    monkeypatch.setattr(module, "get_model_digest", lambda model: "sha256:fake7b")
    monkeypatch.setattr(module, "get_ollama_version", lambda: "0.9.0")
    monkeypatch.setattr(module, "platform_info", lambda: {"hostname": "node", "gpus": ["Tesla P100"]})
    monkeypatch.setattr(sys, "argv", ["run_poker.py", "--model", MODEL, "--bot", bot, "--pairs", str(pairs),
                                      "--seed", str(SEED), "--setup", setup, "--out", str(out)])
    return module.main()


def analyze(*argv):
    return load_script("analyze_poker").main([str(arg) for arg in argv])


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def pipeline(tmp_path_factory):
    """Every command of the hcc/setup.md poker section once, from a fresh repo-like root."""
    root = tmp_path_factory.mktemp("repo")
    runs = root / "results" / "poker_runs" / MODEL_DIR
    poker = root / "results" / "poker"
    codes = {}
    with pytest.MonkeyPatch.context() as monkeypatch:
        for setup in SETUPS:
            for bot in BOTS:
                codes[("run", setup, bot)] = run_poker(monkeypatch, runs / setup / bot, setup, bot, PAIRS)
    run_dirs = [runs / setup / bot for setup in SETUPS for bot in BOTS]
    codes["summary"] = analyze(*run_dirs, "--out", poker)
    for bot in BOTS:
        codes[("compare", bot)] = analyze("--compare", runs / "plain" / bot, runs / "memory" / bot,
                                          "--out", poker / f"compare_{bot}")
    codes["holm"] = analyze("--holm", *(poker / f"compare_{bot}" for bot in LEAK_BOTS), "--out", poker)
    codes["plot"] = load_script("plot_poker").main([*map(str, run_dirs), "--out", str(poker / "figures")])
    return {"root": root, "runs": runs, "poker": poker, "codes": codes}


def test_every_match_plays_its_hands_into_the_hcc_folder_layout(pipeline):
    for setup in SETUPS:
        for bot in BOTS:
            run = pipeline["runs"] / setup / bot
            assert pipeline["codes"][("run", setup, bot)] == 0, (setup, bot)
            metadata = read_json(run / "metadata.json")
            assert (metadata["model"], metadata["setup"], metadata["bot"]) == (MODEL, setup, bot)
            hands = (run / "hands.jsonl").read_text().splitlines()
            assert [json.loads(line)["hand_number"] for line in hands] == list(range(2 * PAIRS))
            assert (run / "memory.jsonl").exists() == (setup == "memory")
            model_rows = [row for row in map(json.loads, (run / "decisions.jsonl").read_text().splitlines())
                          if row["player"] == "model"]
            assert not any(row["fallback"] for row in model_rows), (setup, bot)  # the fake answers from the menu
            assert len({row["action"] for row in model_rows}) > 1, (setup, bot)


def test_the_summary_covers_all_eight_matches(pipeline):
    assert pipeline["codes"]["summary"] == 0
    summary = read_json(pipeline["poker"] / "summary.json")
    assert sorted((run["setup"], run["bot"]) for run in summary["runs"]) == sorted(
        (setup, bot) for setup in SETUPS for bot in BOTS)
    assert all(run["hands"] == 2 * PAIRS for run in summary["runs"])
    assert len((pipeline["poker"] / "summary.csv").read_text().splitlines()) == 1 + len(SETUPS) * len(BOTS)


def test_the_pairing_guards_accept_plain_and_memory_dealt_the_same_seeds(pipeline):
    for bot in BOTS:
        assert pipeline["codes"][("compare", bot)] == 0, bot
        comparison = read_json(pipeline["poker"] / f"compare_{bot}" / "comparison.json")
        assert (comparison["bot"], comparison["setups"], comparison["model"]) == (bot, ["plain", "memory"], MODEL)
        assert comparison["model_digest"] == "sha256:fake7b"
        assert (comparison["pairs"], comparison["unmatched_pairs"]) == (PAIRS, 0)
        assert (comparison["exploit"] is None) == (bot == "control")


def test_holm_adjusts_the_three_leak_bot_compares(pipeline):
    assert pipeline["codes"]["holm"] == 0
    holm = read_json(pipeline["poker"] / "holm.json")
    assert holm["setups"] == ["plain", "memory"]
    assert sorted(row["bot"] for row in holm["rows"]) == sorted(LEAK_BOTS)
    assert all(row["p_holm"] is not None and row["p_holm"] >= row["p"] for row in holm["rows"])


def test_holm_refuses_the_control_compare(pipeline, tmp_path, capsys):
    poker = pipeline["poker"]
    compares = [poker / f"compare_{bot}" for bot in BOTS]

    assert analyze("--holm", *compares, "--out", tmp_path) == 2

    assert "no exploit rate p-value for control" in capsys.readouterr().err
    assert not (tmp_path / "holm.json").exists()


def test_the_figures_are_drawn_as_png_and_pdf(pipeline):
    assert pipeline["codes"]["plot"] == 0
    figures = pipeline["poker"] / "figures"
    for name in FIGURES:
        for ext in ("png", "pdf"):
            path = figures / f"{name}.{ext}"
            assert path.is_file() and path.stat().st_size > 0, path


def rows_without_run_id(path):
    """A JSONL log without the run_id, which carries the start time."""
    return [{key: value for key, value in json.loads(line).items() if key != "run_id"}
            for line in path.read_text().splitlines()]


def test_a_memory_match_stopped_after_half_its_pairs_resumes_to_the_same_hands_as_one_uninterrupted_run(
        pipeline, tmp_path, monkeypatch):
    resumed = tmp_path / "results" / "poker_runs" / MODEL_DIR / "memory" / "rock"
    assert run_poker(monkeypatch, resumed, "memory", "rock", PAIRS // 2) == 0
    assert len(rows_without_run_id(resumed / "hands.jsonl")) == PAIRS

    assert run_poker(monkeypatch, resumed, "memory", "rock", PAIRS) == 0

    assert len(read_json(resumed / "metadata.json")["sessions"]) == 2
    whole = pipeline["runs"] / "memory" / "rock"
    assert rows_without_run_id(resumed / "hands.jsonl") == rows_without_run_id(whole / "hands.jsonl")
    assert rows_without_run_id(resumed / "memory.jsonl") == rows_without_run_id(whole / "memory.jsonl")
