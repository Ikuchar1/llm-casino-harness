"""Tests for the poker figures (analysis/poker_figures.py) and scripts/plot_poker.py, on
scripted-random runs (no Ollama) with hand-written memory logs."""

import json

import pytest

from analysis import poker_figures as pf
from tests.test_analyze_poker_cli import load_script, play

FIGURES = ("exploit_by_bot", "exploit_over_match", "bb100_by_bot", "memory_timeline", "fallback_clamp")


def note(key, for_count, against_count, status, text="a read"):
    return {"text": text, "for_count": for_count, "against_count": against_count, "opportunity_key": key,
            "status": status, "shown_text": f"{key} {for_count} of {for_count + against_count} — {status}"}


def write_memory(run_dir):
    events = [
        {"notes_version": 0, "hands_seen": 4, "verified_notes": [note("faced_bet.fold", 3, 0, "TENTATIVE")]},
        {"notes_version": 1, "hands_seen": 8, "verified_notes": [
            note("faced_bet.fold", 9, 1, "CONFIRMED", text="never folds to bets"), note("preflop.vpip", 5, 3, "TENTATIVE")]},
    ]
    (run_dir / "memory.jsonl").write_text("".join(json.dumps(event) + "\n" for event in events))


def runs_for(monkeypatch, root, setups, bots=("calling_station", "maniac", "rock", "control")):
    dirs = []
    for setup in setups:
        for bot in bots:
            run_dir = play(monkeypatch, root / f"{setup}_{bot}", setup=setup, bot=bot)
            if "memory" in setup:
                write_memory(run_dir)
            dirs.append(run_dir)
    return dirs


def written(out):
    return sorted(path.name for path in out.iterdir())


def test_plain_and_memory_runs_get_all_five_figures_as_png_and_pdf(tmp_path, monkeypatch):
    dirs = runs_for(monkeypatch, tmp_path, ("plain", "memory"))
    out = tmp_path / "figures"

    paths = pf.plot_all([pf.load_poker_run(d) for d in dirs], out)

    assert written(out) == sorted(f"{name}.{ext}" for name in FIGURES for ext in ("png", "pdf"))
    assert sorted(path.name for path in paths) == written(out)
    assert all(path.stat().st_size > 1000 for path in paths)


def test_plain_runs_only_get_every_figure_but_the_memory_timeline(tmp_path, monkeypatch):
    dirs = runs_for(monkeypatch, tmp_path, ("plain",))
    out = tmp_path / "figures"

    pf.plot_all([pf.load_poker_run(d) for d in dirs], out)

    assert written(out) == sorted(f"{name}.{ext}" for name in FIGURES if name != "memory_timeline"
                                  for ext in ("png", "pdf"))


def test_memory_runs_only_and_all_four_setups_each_get_their_figures(tmp_path, monkeypatch):
    memory_out, all_out = tmp_path / "memory_figures", tmp_path / "all_figures"
    memory_dirs = runs_for(monkeypatch, tmp_path / "m", ("memory",), bots=("rock", "control"))
    all_dirs = runs_for(monkeypatch, tmp_path / "a", ("plain", "memory", "tools", "tools_memory"), bots=("maniac",))

    pf.plot_all([pf.load_poker_run(d) for d in memory_dirs], memory_out)
    pf.plot_all([pf.load_poker_run(d) for d in all_dirs], all_out)

    assert len(written(memory_out)) == 10
    assert len(written(all_out)) == 10


def test_a_replot_that_skips_a_figure_removes_its_stale_png_and_pdf_from_out(tmp_path, monkeypatch):
    out = tmp_path / "figures"
    pf.plot_all([pf.load_poker_run(d) for d in runs_for(monkeypatch, tmp_path / "m", ("memory",), bots=("maniac",))], out)
    (out / "notes.txt").write_text("kept")

    pf.plot_all([pf.load_poker_run(d) for d in runs_for(monkeypatch, tmp_path / "p", ("plain",), bots=("maniac",))], out)

    assert "memory_timeline.png" not in written(out) and "memory_timeline.pdf" not in written(out)
    assert "notes.txt" in written(out)


def test_a_control_only_set_has_no_exploit_figures(tmp_path, monkeypatch):
    dirs = runs_for(monkeypatch, tmp_path, ("plain",), bots=("control",))
    out = tmp_path / "figures"

    pf.plot_all([pf.load_poker_run(d) for d in dirs], out)

    assert written(out) == sorted(f"{name}.{ext}" for name in ("bb100_by_bot", "fallback_clamp")
                                  for ext in ("png", "pdf"))


def test_two_runs_of_one_setup_against_one_bot_are_refused(tmp_path, monkeypatch):
    first = play(monkeypatch, tmp_path / "a", bot="rock")
    second = play(monkeypatch, tmp_path / "b", bot="rock", seed="7")

    with pytest.raises(ValueError, match="plain vs rock"):
        pf.plot_all([pf.load_poker_run(first), pf.load_poker_run(second)], tmp_path / "figures")


def test_the_memory_timeline_lists_each_runs_keys_in_first_seen_order_with_their_status_per_rewrite(
        tmp_path, monkeypatch):
    run = pf.load_poker_run(runs_for(monkeypatch, tmp_path, ("memory",), bots=("rock",))[0])

    timeline = pf.memory_timeline_rows(run)

    assert [row.key for row in timeline] == ["faced_bet.fold", "preflop.vpip"]
    fold, vpip = timeline
    assert fold.points == [(4, "TENTATIVE", False), (8, "CONFIRMED", True)]  # (hands, status, contradicted)
    assert vpip.points == [(8, "TENTATIVE", False)]
    assert fold.true_habit and not vpip.true_habit


def test_a_timeline_key_dropped_and_picked_up_again_is_drawn_as_separate_segments(tmp_path, monkeypatch):
    # pilot memory_rock: preflop.no_raise held at hand 20, absent between, held again at 70
    run_dir = play(monkeypatch, tmp_path / "memory_rock", setup="memory", bot="rock")
    events = [{"notes_version": 0, "hands_seen": 20, "verified_notes": [note("preflop.no_raise", 9, 0, "CONFIRMED")]},
              {"notes_version": 1, "hands_seen": 45, "verified_notes": []},
              {"notes_version": 2, "hands_seen": 70, "verified_notes": [note("preflop.no_raise", 30, 0, "CONFIRMED")]},
              {"notes_version": 3, "hands_seen": 94, "verified_notes": [note("preflop.no_raise", 41, 0, "CONFIRMED")]}]
    (run_dir / "memory.jsonl").write_text("".join(json.dumps(event) + "\n" for event in events))

    (row,) = pf.memory_timeline_rows(pf.load_poker_run(run_dir))

    assert row.segments == [[20], [70, 94]]


def test_plot_poker_writes_the_figures_for_the_given_runs_to_out(tmp_path, monkeypatch, capsys):
    dirs = runs_for(monkeypatch, tmp_path, ("memory",), bots=("maniac",))
    out = tmp_path / "figures"
    capsys.readouterr()

    assert load_script("plot_poker").main([*map(str, dirs), "--out", str(out)]) == 0

    assert "exploit_by_bot.png" in written(out)
    assert str(out) in capsys.readouterr().out


def test_plot_poker_exits_2_on_two_runs_of_one_setup_against_one_bot(tmp_path, monkeypatch, capsys):
    first = play(monkeypatch, tmp_path / "a", bot="rock")
    second = play(monkeypatch, tmp_path / "b", bot="rock", seed="7")

    assert load_script("plot_poker").main([str(first), str(second), "--out", str(tmp_path / "f")]) == 2
    assert "plain vs rock" in capsys.readouterr().err



def test_an_all_right_block_still_gets_a_band_from_the_wilson_floor_and_its_spot_count():
    # pilot memory_rock, last block: 10 of 10 spots right, bootstrap interval [100%, 100%]
    from analysis import poker_metrics as pm
    from analysis.stats import Proportion

    block = pm.ExploitBlock(900, 999, pm.ExploitRate(Proportion(10, 10), 1.0, 1.0, pairs=5))

    rate, low, high, spots = pf.block_band(block)

    assert (rate, high, spots) == (1.0, 1.0, 10)
    assert 0.6 < low < 0.8  # Wilson 95% low for 10/10 is about 0.72
