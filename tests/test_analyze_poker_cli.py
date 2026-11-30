"""End-to-end tests for scripts/analyze_poker.py on scripted-player runs (no Ollama)."""

import csv
import importlib.util
import json
import sys
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parent.parent / "scripts"


def load_script(name):
    spec = importlib.util.spec_from_file_location(f"{name}_script", SCRIPTS / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def play(monkeypatch, out, setup="plain", seed="2026", bot="maniac", pairs="6"):
    monkeypatch.setattr(sys, "argv", ["run_poker.py", "--player", "random", "--setup", setup, "--bot", bot,
                                      "--pairs", pairs, "--seed", seed, "--out", str(out)])
    assert load_script("run_poker").main() == 0
    return out


def test_analyzing_a_run_prints_its_table_and_writes_summary_json_and_csv(tmp_path, monkeypatch, capsys):
    run_dir = play(monkeypatch, tmp_path / "plain")
    capsys.readouterr()
    out = tmp_path / "results"

    code = load_script("analyze_poker").main([str(run_dir), "--out", str(out)])

    assert code == 0
    printed = capsys.readouterr().out
    for text in ("scripted-random", "plain", "maniac", "12 hands", "fold_to_bet_rate", "call_down_rate",
                 "bb/100", "VPIP", "PFR", "AF", "WTSD", "fallback"):
        assert text in printed, text
    summary = json.loads((out / "summary.json").read_text())
    (only,) = summary["runs"]
    assert (only["model"], only["setup"], only["bot"], only["hands"], only["pairs"]) == (
        "scripted-random", "plain", "maniac", 12, 6)
    assert set(only["habits"]) == {"fold_to_bet_rate", "call_down_rate"}
    assert only["trend"]["first_hands"] == 2 and only["trend"]["last_hands"] == 10
    assert only["bb_per_100"]["pairs"] == 6
    assert only["prompt_tokens_mean"] is None  # scripted players log no tokens
    assert only["seconds_per_decision"] is None  # nor call times
    assert "s/decision n/a" in printed
    rows = list(csv.DictReader((out / "summary.csv").open()))
    assert len(rows) == 1 and rows[0]["bot"] == "maniac"
    assert rows[0]["seconds_per_decision"] == ""


def test_the_fold_to_bet_rate_is_split_into_preflop_and_postflop_in_summary_json_and_csv(tmp_path, monkeypatch):
    run_dir = play(monkeypatch, tmp_path / "plain")
    out = tmp_path / "results"

    assert load_script("analyze_poker").main([str(run_dir), "--out", str(out)]) == 0

    (only,) = json.loads((out / "summary.json").read_text())["runs"]
    fold = only["habits"]["fold_to_bet_rate"]
    preflop, postflop = fold["fold_to_bet_preflop"], fold["fold_to_bet_postflop"]
    assert preflop["n"] > 0  # the maniac raises preflop every hand
    assert (preflop["k"] + postflop["k"], preflop["n"] + postflop["n"]) == (fold["k"], fold["n"])
    (row,) = list(csv.DictReader((out / "summary.csv").open()))
    assert (row["fold_to_bet_preflop_k"], row["fold_to_bet_preflop_n"]) == (str(preflop["k"]), str(preflop["n"]))
    assert (row["fold_to_bet_postflop_k"], row["fold_to_bet_postflop_n"]) == (str(postflop["k"]), str(postflop["n"]))
    assert "fold_to_bet_preflop_rate" in row and "fold_to_bet_postflop_rate" in row


def test_the_csv_carries_the_af_counts_so_an_infinite_af_and_an_undefined_af_differ(tmp_path, monkeypatch):
    run_dir = play(monkeypatch, tmp_path / "plain")
    out = tmp_path / "results"

    assert load_script("analyze_poker").main([str(run_dir), "--out", str(out)]) == 0

    (only,) = json.loads((out / "summary.json").read_text())["runs"]
    (row,) = list(csv.DictReader((out / "summary.csv").open()))
    assert row["af_bets_raises"] == str(only["profile"]["af_bets_raises"])
    assert row["af_calls"] == str(only["profile"]["af_calls"])


def test_compare_prints_the_paired_plain_vs_memory_comparison(tmp_path, monkeypatch, capsys):
    plain = play(monkeypatch, tmp_path / "plain")
    memory = play(monkeypatch, tmp_path / "memory", setup="memory")
    capsys.readouterr()
    out = tmp_path / "results"

    code = load_script("analyze_poker").main(["--compare", str(plain), str(memory), "--out", str(out)])

    assert code == 0
    printed = capsys.readouterr().out
    assert "memory - plain" in printed and "6 seed pairs" in printed and "bootstrap" in printed
    comparison = json.loads((out / "comparison.json").read_text())
    assert comparison["pairs"] == 6


def test_compare_refuses_runs_dealt_different_seeds(tmp_path, monkeypatch, capsys):
    plain = play(monkeypatch, tmp_path / "plain")
    other = play(monkeypatch, tmp_path / "other", setup="memory", seed="7")
    capsys.readouterr()

    code = load_script("analyze_poker").main(["--compare", str(plain), str(other), "--out", str(tmp_path / "r")])

    assert code == 2
    assert "seed list differs" in capsys.readouterr().err


def test_compare_refuses_a_run_whose_metadata_has_no_seed_list(tmp_path, monkeypatch, capsys):
    plain = play(monkeypatch, tmp_path / "plain")
    memory = play(monkeypatch, tmp_path / "memory", setup="memory")
    metadata = json.loads((memory / "metadata.json").read_text())
    del metadata["seeds"]
    (memory / "metadata.json").write_text(json.dumps(metadata))
    capsys.readouterr()

    code = load_script("analyze_poker").main(["--compare", str(plain), str(memory), "--out", str(tmp_path / "r")])

    assert code == 2
    assert "memory's metadata has no 'seeds'" in capsys.readouterr().err


class FlippingOllama:
    """First answers check/call; every re-check folds, so the re-check flips each decision."""

    def __init__(self, model, **kwargs):
        self.model = model

    def chat(self, system, user):
        from agent.ollama_client import ChatReply

        return ChatReply(content="ACTION: check/call", done_reason="stop", eval_count=3, latency_s=0.1)

    def chat_messages(self, messages):
        from agent.ollama_client import ChatReply

        return ChatReply(content="ACTION: fold", done_reason="stop", eval_count=3, latency_s=0.1)


def test_a_tools_run_reports_the_self_check_flip_rate_and_the_first_and_final_pass_fallback_rates(
        tmp_path, monkeypatch, capsys):
    run_poker = load_script("run_poker")
    monkeypatch.setattr(run_poker, "OllamaClient", FlippingOllama)
    monkeypatch.setattr(run_poker, "get_model_digest", lambda model: "sha256:abc")
    monkeypatch.setattr(run_poker, "get_ollama_version", lambda: "0.9.0")
    monkeypatch.setattr(sys, "argv", ["run_poker.py", "--model", "fake:1b", "--setup", "tools", "--bot", "maniac",
                                      "--pairs", "2", "--seed", "2026", "--out", str(tmp_path / "tools")])
    assert run_poker.main() == 0
    plain = play(monkeypatch, tmp_path / "plain")
    capsys.readouterr()

    assert load_script("analyze_poker").main([str(tmp_path / "tools"), str(plain), "--out", str(tmp_path / "results")]) == 0

    printed = capsys.readouterr().out
    assert "self-check flips" in printed
    tools, plain_summary = json.loads((tmp_path / "results" / "summary.json").read_text())["runs"]
    checked = tools["self_check"]
    assert checked["flips"]["k"] == checked["flips"]["n"] > 0  # fold differs from every check or call
    assert checked["first_pass_fallback"]["k"] == 0 and checked["final_fallback"]["k"] == 0
    assert plain_summary["self_check"] is None
    rows = list(csv.DictReader((tmp_path / "results" / "summary.csv").open()))
    assert rows[0]["self_check_flip_rate"] == "1.0" and rows[1]["self_check_flip_rate"] == ""
    assert rows[0]["first_pass_fallback_rate"] == "0.0"


def write_memory_events(run_dir, events):
    (run_dir / "memory.jsonl").write_text("".join(json.dumps(event) + "\n" for event in events))


def memory_event(hands_seen, notes_version, reads, **lists):
    return {"notes_version": notes_version, "hands_seen": hands_seen, "hand_number": hands_seen - 1,
            "verified_notes": reads, "unlisted_keys": lists.get("unlisted", []),
            "duplicate_keys": lists.get("duplicate", []), "count_mismatches": []}


def test_a_memory_run_gets_lock_in_contradictions_correct_reads_and_drops_and_a_plain_run_gets_none(
        tmp_path, monkeypatch, capsys):
    memory_dir = play(monkeypatch, tmp_path / "memory", setup="memory", bot="calling_station")
    plain_dir = play(monkeypatch, tmp_path / "plain", bot="calling_station")
    fold = {"text": "never folds to bets", "for_count": 10, "against_count": 1, "opportunity_key": "faced_bet.fold",
            "status": "CONFIRMED", "shown_text": "folded when facing a bet 10 of 11 times — CONFIRMED"}
    write_memory_events(memory_dir, [memory_event(6, 0, [fold], unlisted=[{"text": "x", "opportunity_key": "y"}]),
                                     memory_event(10, 1, [])])
    capsys.readouterr()
    out = tmp_path / "results"

    assert load_script("analyze_poker").main([str(memory_dir), str(plain_dir), "--out", str(out)]) == 0

    printed = capsys.readouterr().out
    assert "memory: 2 rewrites" in printed and "contradicted 100.0%" in printed
    memory, plain = json.loads((out / "summary.json").read_text())["runs"]
    assert "memory" not in plain
    notes = memory["memory"]
    assert notes["rewrites"] == 2
    assert notes["drops"] == {"unlisted": 1, "duplicate": 0, "mismatch": 0}
    assert (notes["contradiction"]["k"], notes["contradiction"]["n"]) == (1, 1)
    assert [r["contradicted"]["n"] for r in notes["contradiction_by_rewrite"]] == [1, 0]
    (read,) = notes["lock_in"]["reads"]
    assert (read["key"], read["first_contrary_hands"], read["ended_hands"], read["censored"]) == (
        "faced_bet.fold", None, 10, False)
    assert notes["correct_read"]["n"] > 0  # faced_bet.fold is not the station's habit
    assert notes["correct_read"]["k"] == 0


def test_summary_csv_reports_censored_lock_in_reads_apart_from_the_ended_mean(tmp_path, monkeypatch, capsys):
    memory_dir = play(monkeypatch, tmp_path / "memory", setup="memory", bot="rock")
    held = {"text": "folds to bets", "for_count": 3, "against_count": 5, "opportunity_key": "faced_bet.fold",
            "status": "TENTATIVE", "shown_text": "folded when facing a bet 3 of 8 times — TENTATIVE"}
    write_memory_events(memory_dir, [memory_event(6, 0, [held]), memory_event(10, 1, [held])])
    out = tmp_path / "results"

    assert load_script("analyze_poker").main([str(memory_dir), "--out", str(out)]) == 0

    assert "1 censored, 4.0 hands so far" in capsys.readouterr().out
    (row,) = list(csv.DictReader((out / "summary.csv").open()))
    assert (row["lock_in_contrary_reads"], row["lock_in_censored"], row["lock_in_mean_hands"]) == ("1", "1", "")
    assert row["lock_in_censored_mean_hands"] == "4.0"


def test_a_run_against_a_leak_bot_reports_its_exploit_rate_and_the_control_reports_none(
        tmp_path, monkeypatch, capsys):
    maniac = play(monkeypatch, tmp_path / "maniac")
    control = play(monkeypatch, tmp_path / "control", bot="control")
    capsys.readouterr()
    out = tmp_path / "results"

    assert load_script("analyze_poker").main([str(maniac), str(control), "--out", str(out)]) == 0

    printed = capsys.readouterr().out
    assert "exploit rate" in printed
    leak, plain = json.loads((out / "summary.json").read_text())["runs"]
    assert leak["exploit"]["n"] > 0 and leak["exploit"]["pairs"] > 0
    assert 0 <= leak["exploit"]["k"] <= leak["exploit"]["n"]
    assert plain["exploit"] is None
    rows = list(csv.DictReader((out / "summary.csv").open()))
    assert rows[0]["exploit_rate"] != "" and rows[1]["exploit_rate"] == ""


def test_summary_and_comparison_json_carry_the_metrics_version_so_old_and_new_numbers_cannot_be_confused(
        tmp_path, monkeypatch):
    plain = play(monkeypatch, tmp_path / "plain")
    memory = play(monkeypatch, tmp_path / "memory", setup="memory")
    out = tmp_path / "results"

    assert load_script("analyze_poker").main(["--compare", str(plain), str(memory), "--out", str(out)]) == 0

    summary = json.loads((out / "summary.json").read_text())
    assert summary["metrics_version"] == "poker-metrics-v2"
    assert all(run["metrics_version"] == "poker-metrics-v2" for run in summary["runs"])
    assert json.loads((out / "comparison.json").read_text())["metrics_version"] == "poker-metrics-v2"


def test_compare_reports_the_exploit_rate_difference_with_its_bootstrap_ci_and_p_value(
        tmp_path, monkeypatch, capsys):
    plain = play(monkeypatch, tmp_path / "plain")
    memory = play(monkeypatch, tmp_path / "memory", setup="memory")
    capsys.readouterr()
    out = tmp_path / "results"

    assert load_script("analyze_poker").main(["--compare", str(plain), str(memory), "--out", str(out)]) == 0

    printed = capsys.readouterr().out
    assert "exploit rate difference" in printed
    exploit = json.loads((out / "comparison.json").read_text())["exploit"]
    assert set(exploit) >= {"before", "after", "difference", "low", "high", "p", "pairs"}
    assert exploit["pairs"] > 0


def test_each_runs_summary_prints_its_host_gpu_and_ollama_version(tmp_path, monkeypatch, capsys):
    run_dir = play(monkeypatch, tmp_path / "plain")
    metadata = json.loads((run_dir / "metadata.json").read_text())
    metadata.update({"ollama_version": "0.15.6", "hostname": "c1201", "gpus": ["Tesla P100-PCIE-12GB"]})
    metadata["sessions"] = [{"hostname": "c1201", "gpus": ["Tesla P100-PCIE-12GB"]},
                            {"hostname": "c1202", "gpus": ["Tesla P100-PCIE-12GB"]}]
    (run_dir / "metadata.json").write_text(json.dumps(metadata))
    capsys.readouterr()
    out = tmp_path / "results"

    assert load_script("analyze_poker").main([str(run_dir), "--out", str(out)]) == 0

    printed = capsys.readouterr().out
    assert "host c1201, c1202; GPU Tesla P100-PCIE-12GB; Ollama 0.15.6" in printed
    (only,) = json.loads((out / "summary.json").read_text())["runs"]
    assert (only["hosts"], only["gpus"], only["ollama_version"]) == (
        ["c1201", "c1202"], [["Tesla P100-PCIE-12GB"]], "0.15.6")


def compare(monkeypatch, tmp_path, bot):
    plain = play(monkeypatch, tmp_path / f"plain_{bot}", bot=bot)
    memory = play(monkeypatch, tmp_path / f"memory_{bot}", setup="memory", bot=bot)
    out = tmp_path / f"compare_{bot}"
    assert load_script("analyze_poker").main(["--compare", str(plain), str(memory), "--out", str(out)]) == 0
    return out


def test_holm_adjusts_the_exploit_p_values_of_several_bots_comparisons_and_writes_holm_json(
        tmp_path, monkeypatch, capsys):
    dirs = [compare(monkeypatch, tmp_path, bot) for bot in ("maniac", "rock", "calling_station")]
    capsys.readouterr()
    out = tmp_path / "holm"

    assert load_script("analyze_poker").main(["--holm", *map(str, dirs), "--out", str(out)]) == 0

    printed = capsys.readouterr().out
    assert "Holm" in printed and "maniac" in printed and "rock" in printed
    holm = json.loads((out / "holm.json").read_text())
    assert holm["metrics_version"] == "poker-metrics-v2"
    assert holm["setups"] == ["plain", "memory"]
    rows = {row["bot"]: row for row in holm["rows"]}
    assert set(rows) == {"maniac", "rock", "calling_station"}
    raw = [rows[bot]["p"] for bot in ("maniac", "rock", "calling_station")]
    for bot in rows:
        assert rows[bot]["p_holm"] >= rows[bot]["p"]
        assert rows[bot]["p_holm"] == pytest.approx(holm_reference(raw)[list(rows).index(bot)])
        assert {"difference", "low", "high", "before", "after", "pairs"} <= set(rows[bot])


def holm_reference(p_values):
    from analysis.paired import holm_adjust

    return holm_adjust(p_values)


def test_holm_refuses_two_comparisons_against_the_same_bot(tmp_path, monkeypatch, capsys):
    first = compare(monkeypatch, tmp_path / "a", "maniac")
    second = compare(monkeypatch, tmp_path / "b", "maniac")
    capsys.readouterr()

    code = load_script("analyze_poker").main(["--holm", str(first), str(second), "--out", str(tmp_path / "h")])

    assert code == 2
    assert "maniac" in capsys.readouterr().err


def test_holm_over_fewer_than_the_three_leak_bots_needs_partial_and_then_says_it_is_partial(
        tmp_path, monkeypatch, capsys):
    dirs = [compare(monkeypatch, tmp_path, bot) for bot in ("calling_station", "rock")]
    capsys.readouterr()
    script = load_script("analyze_poker")

    assert script.main(["--holm", *map(str, dirs), "--out", str(tmp_path / "refused")]) == 2
    assert "maniac" in capsys.readouterr().err
    assert script.main(["--holm", *map(str, dirs), "--partial", "--out", str(tmp_path / "holm")]) == 0

    assert "partial" in capsys.readouterr().out.lower()
    holm = json.loads((tmp_path / "holm" / "holm.json").read_text())
    assert (holm["partial"], holm["m"]) == (True, 2)


def test_a_bootstrap_p_of_zero_prints_as_below_one_in_ten_thousand_not_zero():
    script = load_script("analyze_poker")

    assert script._p(0.0) == "p < 1e-4"
    assert script._p(0.1854) == "p = 0.185"
    assert script._p(None) == "p = n/a"
