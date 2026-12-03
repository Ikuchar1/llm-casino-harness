"""scripts/headline.py: the presentation numbers and charts, read from the analysis outputs.

The fixture inputs are made by the real tools, the way hcc/setup.md runs them: the blackjack
ablation report (scripts/ablation_report.py) on small fake run folders, and the poker summary,
--compare and --holm (scripts/analyze_poker.py) on tiny matches played by scripts/run_poker.py
with the fake Ollama of tests/test_poker_pipeline_e2e.py. Nothing here hand-writes an output file.
"""

import json
import shutil
import sys
from pathlib import Path

import pytest

from analysis import poker_metrics as pm
from analysis.ablation_report import NATURAL, SCENARIO, expected_folder
from test_ablation_report import write_run
from test_paired import flags, natural_run, scenario_run
from test_poker_pipeline_e2e import HashedMenuOllama, load_script

SMALL = "qwen2.5:7b"
BIG = "qwen2.5:14b"
LEAK_BOTS = ("calling_station", "maniac", "rock")
BOTS = (*LEAK_BOTS, "control")
PAIRS = 4


def run_poker(monkeypatch, out, model, setup, bot):
    module = load_script("run_poker")
    monkeypatch.setattr(module, "OllamaClient", HashedMenuOllama)
    monkeypatch.setattr(module, "get_model_digest", lambda model: f"sha256:fake-{model}")
    monkeypatch.setattr(module, "get_ollama_version", lambda: "0.9.0")
    monkeypatch.setattr(module, "platform_info", lambda: {"hostname": "node", "gpus": ["Tesla P100"]})
    monkeypatch.setattr(sys, "argv", ["run_poker.py", "--model", model, "--bot", bot, "--pairs", str(PAIRS),
                                      "--seed", "2026", "--setup", setup, "--out", str(out)])
    assert module.main() == 0


def analyze(*argv):
    assert load_script("analyze_poker").main([str(arg) for arg in argv]) == 0


def poker_family(monkeypatch, runs, out, model, a, b, bots, prefix, summary_out, holm_partial=False):
    """Play a and b against the bots, then the summary, one --compare per bot and the --holm."""
    for setup in (a, b):
        for bot in bots:
            run_poker(monkeypatch, runs / setup / bot, model, setup, bot)
    analyze(*(runs / setup / bot for setup in (a, b) for bot in bots), "--out", summary_out)
    for bot in bots:
        analyze("--compare", runs / a / bot, runs / b / bot, "--out", out / f"{prefix}{bot}")
    leak = [out / f"{prefix}{bot}" for bot in bots if bot != "control"]
    analyze("--holm", *leak, *(["--partial"] if holm_partial else []), "--out", summary_out)


@pytest.fixture(scope="module")
def repo(tmp_path_factory):
    """A repo-like root with results/blackjack, results/poker (+ tools) and results/poker_qwen2.5-14b.

    Blackjack: 7b baseline, prob_strat_self and strat (natural + scenario); 14b baseline and prob
    (natural only). Poker 7b: plain/memory and tools/tools_memory against all four bots. Poker 14b:
    plain/memory against calling_station and rock only (a partial Holm, no control)."""
    root = tmp_path_factory.mktemp("repo")
    runs = root / "runs"
    base, conf = flags(a=10, b=1, c=9, d=4)
    scen_base = {f"s{i}": i % 2 == 0 for i in range(12)}
    scen_conf = {f"s{i}": i % 2 == 0 or i < 7 for i in range(12)}
    paths = []
    for config, nat, scn in (("baseline", base, scen_base), ("prob_strat_self", conf, scen_conf),
                             ("strat", base[::-1], scen_base)):
        paths.append(write_run(runs / expected_folder(NATURAL, config, SMALL), natural_run(nat, config=config)))
        paths.append(write_run(runs / expected_folder(SCENARIO, config, SMALL), scenario_run(scn, config=config)))
    # 14b strat played one hand fewer: the report can't pair it with its baseline, keeps it out of
    # the comparisons and says why only in its notes.
    for config, nat in (("baseline", base), ("prob", conf), ("strat", base[:-1])):
        paths.append(write_run(runs / expected_folder(NATURAL, config, BIG), natural_run(nat, config=config, model=BIG)))
    assert load_script("ablation_report").main(
        [*map(str, paths), "--out", str(root / "results" / "blackjack"), "--no-charts", "--no-coverage"]) == 0

    poker_runs = root / "results" / "poker_runs"
    poker = root / "results" / "poker"
    poker14 = root / "results" / "poker_qwen2.5-14b"
    with pytest.MonkeyPatch.context() as monkeypatch:
        poker_family(monkeypatch, poker_runs / "qwen2.5-7b", poker, SMALL, "plain", "memory", BOTS,
                     "compare_", poker)
        poker_family(monkeypatch, poker_runs / "qwen2.5-7b", poker, SMALL, "tools", "tools_memory", BOTS,
                     "compare_tools_", poker / "tools")
        poker_family(monkeypatch, poker_runs / "qwen2.5-14b", poker14, BIG, "plain", "memory",
                     ("calling_station", "rock"), "compare_", poker14, holm_partial=True)
    return root


def headline(root, *argv):
    """`python scripts/headline.py` from the repo root, with the default input and output folders."""
    module = load_script("headline")
    args = ["--blackjack-dir", root / "results" / "blackjack", "--poker-dir", root / "results" / "poker",
            "--poker-14b-dir", root / "results" / "poker_qwen2.5-14b", "--out", root / "results" / "headline",
            *argv]
    return module.main([str(arg) for arg in args])


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def written(repo):
    code = headline(repo)
    out = repo / "results" / "headline"
    return {"code": code, "md": (out / "headline.md").read_text(encoding="utf-8"),
            "json": read_json(out / "headline.json"), "out": out}


def test_the_blackjack_table_gives_each_configs_ev_loss_change_and_comparison_as_the_report_does(repo, written):
    assert written["code"] == 0
    report = read_json(repo / "results" / "blackjack" / "report.json")
    c = report["results"][SMALL]["prob_strat_self"]["natural"]["comparison"]
    rows = [r for r in written["json"]["blackjack"]["rows"]
            if (r["model"], r["config"], r["kind"]) == (SMALL, "prob_strat_self", "natural")]
    assert len(rows) == 1
    row = rows[0]
    assert row["config_ev_loss"] == c["config_ev_loss"]
    assert row["baseline_ev_loss"] == c["baseline_ev_loss"]
    assert (row["ev_loss_change"], row["ev_loss_change_ci"]) == (c["ev_loss_change"], c["ev_loss_change_ci"])
    assert (row["accuracy_difference"], row["accuracy_difference_ci"]) == (c["difference"], c["difference_ci"])
    assert row["p_holm"] == c["p_holm"]
    assert row["source"].endswith("blackjack/report.json")
    low, high = c["ev_loss_change_ci"]
    line = next(line for line in written["md"].splitlines()
                if line.startswith("| Qwen2.5-7B | Prob + Strat + Self | natural |"))
    assert f"{c['ev_loss_change']:+.3f} [{low:+.3f}, {high:+.3f}]" in line
    assert f"{c['config_ev_loss']:.3f}" in line
    # the p is the accuracy test's (McNemar, Holm), not one for the EV change
    assert "| Δ acc pp [95% CI] | p Holm (acc) |" in written["md"]
    assert "blackjack/report.json" in written["md"]
    configs = {(r["model"], r["config"], r["kind"]) for r in written["json"]["blackjack"]["rows"]}
    assert configs == {(SMALL, "prob_strat_self", NATURAL), (SMALL, "prob_strat_self", SCENARIO),
                       (SMALL, "strat", NATURAL), (SMALL, "strat", SCENARIO), (BIG, "prob", NATURAL)}


def family(written, model, setups):
    return next(f for f in written["json"]["poker"]["families"] if (f["model"], f["setups"]) == (model, setups))


def test_the_7b_plain_vs_memory_family_has_one_row_per_leak_bot_with_both_rates_the_difference_and_holm_p(
        repo, written):
    poker = repo / "results" / "poker"
    holm = {row["bot"]: row for row in read_json(poker / "holm.json")["rows"]}
    fam = family(written, SMALL, ["plain", "memory"])
    assert [row["bot"] for row in fam["rows"]] == list(LEAK_BOTS)
    for row in fam["rows"]:
        exploit = read_json(poker / f"compare_{row['bot']}" / "comparison.json")["exploit"]
        assert row["a_rate"] == exploit["before"] and row["b_rate"] == exploit["after"]
        assert (row["difference"], row["low"], row["high"], row["p"]) == (
            exploit["difference"], exploit["low"], exploit["high"], exploit["p"])
        assert row["p_holm"] == holm[row["bot"]]["p_holm"]
        assert row["source"].endswith(f"poker/compare_{row['bot']}/comparison.json")
    assert fam["holm"]["source"].endswith("poker/holm.json") and fam["holm"]["partial"] is False
    md = written["md"]
    section = md.split("## Poker: qwen2.5:7b, plain vs memory")[1].split("\n## ")[0]
    rock = holm["rock"]
    line = next(line for line in section.splitlines() if line.startswith("| Rock |"))
    assert line == (f"| Rock | {100 * rock['before']['rate']:.1f}% | {100 * rock['after']['rate']:.1f}% | "
                    f"{100 * rock['difference']:+.1f} [{100 * rock['low']:+.1f}, {100 * rock['high']:+.1f}] | "
                    f"{rock['p']:.3f} | {rock['p_holm']:.3f} |")
    assert "poker/compare_rock/comparison.json" in section and "poker/holm.json" in section


def test_the_tools_and_14b_families_get_their_own_tables_and_a_partial_holm_or_missing_bot_is_noted(
        repo, written, tmp_path, capsys):
    names = [f["name"] for f in written["json"]["poker"]["families"]]
    assert names == ["qwen2.5:7b, plain vs memory", "qwen2.5:7b, tools vs tools_memory",
                     "qwen2.5:14b, plain vs memory"]
    tools = family(written, SMALL, ["tools", "tools_memory"])
    assert [r["bot"] for r in tools["rows"]] == list(LEAK_BOTS)
    assert all(r["source"].endswith(f"poker/compare_tools_{r['bot']}/comparison.json") for r in tools["rows"])
    assert tools["holm"]["source"].endswith("poker/tools/holm.json")
    big = family(written, BIG, ["plain", "memory"])
    assert [r["bot"] for r in big["rows"]] == ["calling_station", "rock"]
    assert (big["holm"]["partial"], big["holm"]["m"]) == (True, 2)
    section = written["md"].split("## Poker: qwen2.5:14b, plain vs memory")[1].split("\n## ")[0]
    assert "Holm is partial (m = 2)" in section
    assert "| Tools exploit rate | Tools + memory exploit rate |" in written["md"]

    assert headline(repo, "--out", tmp_path) == 0
    printed = capsys.readouterr().out
    assert "note: poker qwen2.5:14b, plain vs memory: no compare for maniac" in printed
    assert "note: poker qwen2.5:14b, tools vs tools_memory: no " in printed
    assert any("no compare for maniac" in note for note in read_json(tmp_path / "headline.json")["notes"])


def test_a_partial_holm_names_the_bots_it_corrected_over_and_the_listed_bot_it_left_out(repo, tmp_path):
    poker = repo / "results" / "poker"
    holm_dir = tmp_path / "holm"
    analyze("--holm", poker / "compare_calling_station", poker / "compare_rock", "--partial", "--out", holm_dir)
    out = tmp_path / "headline"
    assert headline(repo, "--poker-holm-dir", holm_dir, "--out", out) == 0
    md = (out / "headline.md").read_text(encoding="utf-8")
    section = md.split("## Poker: qwen2.5:7b, plain vs memory")[1].split("\n## ")[0]
    assert ("Holm is partial (m = 2): corrected over Calling station and Rock only; "
            "Maniac was not in the Holm set, so it has no p Holm.") in section
    maniac = next(line for line in section.splitlines() if line.startswith("| Maniac |"))
    assert maniac.endswith("| n/a |")
    big = md.split("## Poker: qwen2.5:14b, plain vs memory")[1].split("\n## ")[0]
    assert "Holm is partial (m = 2): corrected over Calling station and Rock only." in big
    assert "not in the Holm set" not in big


def test_a_holm_json_made_from_other_compares_than_the_tables_gives_no_p_holm_and_a_note_to_rerun_it(
        repo, tmp_path, capsys):
    """The rock compare was redone (here: against another run) after results/poker/holm.json was made."""
    poker = repo / "results" / "poker"
    runs = repo / "results" / "poker_runs" / "qwen2.5-7b"
    redone = tmp_path / "poker"
    for bot in ("calling_station", "maniac"):
        shutil.copytree(poker / f"compare_{bot}", redone / f"compare_{bot}")
    analyze("--compare", runs / "plain" / "rock", runs / "tools" / "rock", "--out", redone / "compare_rock")
    holm = {row["bot"]: row for row in read_json(poker / "holm.json")["rows"]}
    rock = read_json(redone / "compare_rock" / "comparison.json")["exploit"]
    assert rock["difference"] != holm["rock"]["difference"]

    out = tmp_path / "headline"
    assert headline(repo, "--poker-dir", redone, "--poker-holm-dir", poker, "--out", out) == 0
    printed = capsys.readouterr().out
    fam = family({"json": read_json(out / "headline.json")}, SMALL, ["plain", "memory"])
    assert {r["bot"]: r["p_holm"] for r in fam["rows"]} == {
        "calling_station": holm["calling_station"]["p_holm"], "maniac": holm["maniac"]["p_holm"], "rock": None}
    note = (f"poker qwen2.5:7b, plain vs memory: {poker / 'holm.json'} has a different rock exploit difference "
            f"than {redone / 'compare_rock' / 'comparison.json'}, so no p Holm for rock; re-run "
            f"analyze_poker.py --holm on the current compares")
    assert f"note: {note}" in printed
    md = (out / "headline.md").read_text(encoding="utf-8")
    assert next(line for line in md.splitlines() if line.startswith("| Rock |")).endswith("| n/a |")
    assert f"- {note}" in md


def test_each_family_has_one_line_on_the_control_from_its_compare(repo, written):
    path = repo / "results" / "poker" / "compare_control" / "comparison.json"
    comparison = read_json(path)
    control = family(written, SMALL, ["plain", "memory"])["control"]
    assert control["source"] == str(path)
    assert control["bb_per_100_difference"] == comparison["bb_per_100_difference"]
    assert control["bootstrap_p"] == comparison["bootstrap_p"]
    assert (control["bootstrap_low"], control["bootstrap_high"]) == (
        comparison["bootstrap_low"], comparison["bootstrap_high"])
    assert control["habits"]["bluff_rate"]["difference"] == comparison["habits"]["bluff_rate"]["difference"]
    assert "call_down_rate" not in control["habits"]  # no spots, no difference
    bb = comparison["bb_per_100_difference"]
    section = written["md"].split("## Poker: qwen2.5:7b, plain vs memory")[1].split("\n## ")[0]
    line = next(line for line in section.splitlines() if line.startswith("Control"))
    # the interval that goes with the bootstrap p is the bootstrap's own, as analyze_poker prints it
    assert (f"bb/100 {bb['mean']:+.1f} [{comparison['bootstrap_low']:+.1f}, {comparison['bootstrap_high']:+.1f}] "
            f"(paired bootstrap 95% CI, bootstrap p ") in line
    assert "bluff_rate" in line and "uncorrected" in line and "poker/compare_control/comparison.json" in line
    assert family(written, BIG, ["plain", "memory"])["control"] is None


def test_the_memory_table_gives_each_memory_runs_correct_read_contradicted_and_lock_in_from_the_summary(
        repo, written):
    path = repo / "results" / "poker" / "summary.json"
    runs = {run["bot"]: run for run in read_json(path)["runs"] if run["setup"] == "memory"}
    rows = [r for r in written["json"]["memory"] if (r["model"], r["setup"]) == (SMALL, "memory")]
    assert [r["bot"] for r in rows] == list(BOTS)
    for r in rows:
        memory = runs[r["bot"]]["memory"]
        assert r["correct_read"] == memory["correct_read"]
        assert r["contradiction"] == memory["contradiction"]
        lock_in = memory["lock_in"]
        assert r["lock_in"] == {key: lock_in[key] for key in
                                ("contrary_reads", "mean_hands_locked", "censored", "censored_mean_hands_locked")}
        assert r["source"] == str(path)
    assert {(r["model"], r["setup"]) for r in written["json"]["memory"]} == {
        (SMALL, "memory"), (SMALL, "tools_memory"), (BIG, "memory")}
    section = written["md"].split("## Memory")[1].split("\n## ")[0]
    rock = runs["rock"]["memory"]
    line = next(line for line in section.splitlines() if line.startswith("| qwen2.5:7b | memory | Rock |"))
    assert f"{100 * rock['correct_read']['rate']:.1f}% ({rock['correct_read']['k']}/{rock['correct_read']['n']})" in line
    assert f"{rock['contradiction']['k']}/{rock['contradiction']['n']}" in line
    assert "poker/summary.json" in section and "poker/tools/summary.json" in section


def test_two_slide_charts_are_drawn_as_png_and_pdf_with_one_poker_panel_per_family(written):
    charts = written["json"]["charts"]
    assert charts["blackjack_ev_loss"]["files"] == ["blackjack_ev_loss.png", "blackjack_ev_loss.pdf"]
    assert charts["poker_exploit_diff"]["files"] == ["poker_exploit_diff.png", "poker_exploit_diff.pdf"]
    assert charts["poker_exploit_diff"]["panels"] == [f["name"] for f in written["json"]["poker"]["families"]]
    for chart in charts.values():
        for name in chart["files"]:
            path = written["out"] / name
            assert path.is_file() and path.stat().st_size > 0, path
    from PIL import Image  # matplotlib's own dependency
    width, height = Image.open(written["out"] / "poker_exploit_diff.png").size
    assert width / height == pytest.approx(16 / 9, rel=0.15)
    assert "![" in written["md"] and "poker_exploit_diff.png" in written["md"]


def test_a_missing_blackjack_report_or_poker_dir_is_skipped_with_a_note(repo, tmp_path, capsys):
    out = tmp_path / "headline"
    assert headline(repo, "--blackjack-dir", tmp_path / "nope", "--poker-14b-dir", tmp_path / "nope14",
                    "--out", out) == 0
    printed = capsys.readouterr().out
    assert f"note: blackjack: no {tmp_path / 'nope' / 'report.json'}, skipped" in printed
    assert "note: poker qwen2.5:14b, plain vs memory: no " in printed
    data = read_json(out / "headline.json")
    assert data["blackjack"] is None and "blackjack_ev_loss" not in data["charts"]
    assert [f["model"] for f in data["poker"]["families"]] == [SMALL, SMALL]
    assert "## Blackjack" not in (out / "headline.md").read_text()


def test_every_skip_note_and_the_blackjack_reports_notes_and_missing_runs_are_printed_and_listed_in_the_md(
        repo, tmp_path, capsys):
    out = tmp_path / "headline"
    assert headline(repo, "--out", out) == 0
    printed = capsys.readouterr().out
    md = (out / "headline.md").read_text(encoding="utf-8")
    notes_section = md.split("## Notes")[1]
    report = read_json(repo / "results" / "blackjack" / "report.json")
    unpaired = [note for note in report["notes"] if note.startswith(f"{BIG} strat natural: not compared")]
    assert unpaired, report["notes"]
    for note in report["notes"]:
        assert f"note: blackjack report: {note}" in printed
        assert f"- blackjack report: {note}" in notes_section
    assert report["missing"]
    for entry in report["missing"]:
        line = (f"blackjack report: missing run {entry['model']} {entry['config']} {entry['kind']} "
                f"(expected {entry['expected_folder']})")
        assert f"note: {line}" in printed and f"- {line}" in notes_section
    assert "- poker qwen2.5:14b, plain vs memory: no compare for maniac" in notes_section
    assert "- poker qwen2.5:14b, tools vs tools_memory: no " in notes_section
    data = read_json(out / "headline.json")
    assert any(note.startswith("blackjack report: ") for note in data["notes"])


def test_no_blackjack_report_and_no_poker_family_at_all_exits_2(tmp_path, capsys):
    out = tmp_path / "headline"
    assert headline(tmp_path, "--out", out) == 2
    assert "nothing to report" in capsys.readouterr().err
    assert not (out / "headline.md").exists()


def stale_copy(repo, tmp_path, relative, version):
    """A copy of the 7b plain/memory poker results with one file's metrics_version replaced (None: removed)."""
    poker = tmp_path / "poker"
    shutil.copytree(repo / "results" / "poker", poker)
    path = poker / relative
    data = read_json(path)
    if version is None:
        del data["metrics_version"]
    else:
        data["metrics_version"] = version
    path.write_text(json.dumps(data), encoding="utf-8")
    return poker, path


def test_a_poker_comparison_json_from_an_older_metrics_version_is_refused_with_exit_1(repo, tmp_path, capsys):
    poker, path = stale_copy(repo, tmp_path, "compare_maniac/comparison.json", "poker-metrics-v2")
    out = tmp_path / "headline"

    assert headline(repo, "--poker-dir", poker, "--out", out) == 1

    err = capsys.readouterr().err
    assert str(path) in err and "poker-metrics-v2" in err and pm.METRICS_VERSION in err and "--compare" in err
    assert not (out / "headline.md").exists()


def test_a_holm_json_from_an_older_metrics_version_is_refused_with_exit_1(repo, tmp_path, capsys):
    poker, path = stale_copy(repo, tmp_path, "holm.json", "poker-metrics-v2")

    assert headline(repo, "--poker-dir", poker, "--out", tmp_path / "headline") == 1

    err = capsys.readouterr().err
    assert str(path) in err and "poker-metrics-v2" in err and pm.METRICS_VERSION in err and "--holm" in err


def test_a_poker_comparison_json_with_no_recorded_metrics_version_is_refused_with_exit_1(repo, tmp_path, capsys):
    poker, path = stale_copy(repo, tmp_path, "compare_control/comparison.json", None)

    assert headline(repo, "--poker-dir", poker, "--out", tmp_path / "headline") == 1

    err = capsys.readouterr().err
    assert str(path) in err and "no recorded metrics version" in err and pm.METRICS_VERSION in err


def test_the_pilot_layout_reads_the_7b_summary_and_holm_from_their_own_folders(repo, tmp_path):
    """results/poker_pilot_mac/pilot2/v3/: compare_<bot>/ next to analysis/summary.json and holm/holm.json."""
    poker = repo / "results" / "poker"
    pilot = tmp_path / "v3"
    for bot in BOTS:
        shutil.copytree(poker / f"compare_{bot}", pilot / f"compare_{bot}")
    (pilot / "analysis").mkdir()
    shutil.copy(poker / "summary.json", pilot / "analysis" / "summary.json")
    (pilot / "holm").mkdir()
    shutil.copy(poker / "holm.json", pilot / "holm" / "holm.json")
    out = tmp_path / "headline"
    assert headline(repo, "--blackjack-dir", tmp_path / "none", "--poker-dir", pilot,
                    "--poker-14b-dir", tmp_path / "none14", "--poker-summary-dir", pilot / "analysis",
                    "--poker-holm-dir", pilot / "holm", "--out", out) == 0
    data = read_json(out / "headline.json")
    [fam] = data["poker"]["families"]
    assert [r["bot"] for r in fam["rows"]] == list(LEAK_BOTS)
    assert fam["control"]["source"] == str(pilot / "compare_control" / "comparison.json")
    assert all(r["p_holm"] is not None for r in fam["rows"])
    assert fam["holm"]["source"] == str(pilot / "holm" / "holm.json")
    assert {r["source"] for r in data["memory"]} == {str(pilot / "analysis" / "summary.json")}
