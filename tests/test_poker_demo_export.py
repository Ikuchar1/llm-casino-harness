"""Tests for scripts/export_poker_demo_data.py: poker run logs -> demo/poker_data.json.

The fixtures are small matches played by the real engine and leak bots in tmp_path, with
a scripted stand-in for the model, written as the runner's row shapes. One optional
test runs the export on the real results/ folders when they are present.
"""

import copy
import importlib.util
import json
from pathlib import Path

import pytest

from analysis.poker_metrics import exploit_spots
from poker.bots import make_bot
from poker.cards import make_deck
from poker.engine import play_duplicate
from poker.run_log import decision_rows, hand_row

ROOT = Path(__file__).resolve().parent.parent
REAL_RUNS = ROOT / "results" / "poker_runs" / "qwen2.5-7b"
PRESENTER = ROOT / "demo" / "poker_presenter_spots.json"


def load(name):
    spec = importlib.util.spec_from_file_location(f"{name}_script", ROOT / "scripts" / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


export = load("export_poker_demo_data")

BOTS = ("calling_station", "maniac", "rock")
SEEDS = [101, 202, 303, 404]  # 4 seed pairs = hands 0..7


# ---------- fixture matches ----------


class Scripted:
    def __init__(self, policy):
        self.policy = policy

    def decide(self, state):
        return self.policy(state)


def passive(state):
    """Never folds, never raises: calls a bet, checks otherwise."""
    return "call" if state.to_call else "check"


def opener(state):
    """Raises half pot when it can open preflop, else plays passive."""
    if state.street == "preflop" and not any(a.action not in ("fold", "check", "call") for a in state.history):
        return "raise_half_pot"
    return passive(state)


def play_rows(bot, policy=passive, seeds=SEEDS):
    """(hand rows, decision rows) of a duplicate match, model on the button first."""
    players = {"model": Scripted(policy), "bot": make_bot(bot)}
    hands, decisions = [], []
    for index, seed in enumerate(seeds):
        for record in play_duplicate(seed, players, "model", first_hand_number=2 * index):
            hands.append(hand_row(record))
            decisions.extend(decision_rows(record))
    return hands, decisions


def llm_fields(row, setup):
    """The runner's LLM detail on a model row (None on bot rows)."""
    if row["player"] != "model":
        return {"raw_response": None, "parse_status": None, "tools": None, "self_check": None, "notes_version": None}
    reply = f"I will {row['action']} here.\nACTION: {row['action']}"
    fields = {"raw_response": reply, "parse_status": "ok", "tools": None, "self_check": None, "notes_version": None}
    if setup == "tools_memory":
        fields["tools"] = {"equity": 0.42, "pot_odds": 0.25, "chart_play": "call" if row["street"] == "preflop" else None}
        fields["self_check"] = {
            "first_action": "fold", "second_raw": f"Re-checked: {row['action']} is fine.\nACTION: {row['action']}",
            "final_action": row["action"], "flipped": row["action"] != "fold",
        }
        fields["notes_version"] = 0 if row["hand_number"] >= 2 else None
    return fields


MEMORY_ROW = {
    "notes_version": 0, "hand_number": 1, "hands_seen": 2,
    "verified_notes": [
        {"text": "model words", "shown_text": "raised preflop 2 of 2 hands — TENTATIVE"},
        {"text": "more words", "shown_text": "continued (called or raised) when facing a bet 3 of 3 times — TENTATIVE"},
    ],
}


def write_run(folder, setup, bot, hands, decisions):
    folder.mkdir(parents=True, exist_ok=True)
    metadata = {"run_id": f"poker_{setup}_fake_vs_{bot}", "model": "fake:7b", "setup": setup, "bot": bot,
                "base_seed": 2026, "n_hands": len(hands), "sessions": [{"status": "completed"}],
                "ended_at": "2026-11-30T00:00:00"}
    (folder / "metadata.json").write_text(json.dumps(metadata))
    with open(folder / "decisions.jsonl", "w") as f:
        for row in decisions:
            f.write(json.dumps({"setup": setup, "bot": bot, **row, **llm_fields(row, setup)}) + "\n")
    with open(folder / "hands.jsonl", "w") as f:
        for row in hands:
            f.write(json.dumps({"setup": setup, "bot": bot, **row}) + "\n")
    if setup == "tools_memory":
        (folder / "memory.jsonl").write_text(json.dumps(MEMORY_ROW) + "\n")


POLICIES = {"calling_station": opener, "maniac": passive, "rock": opener}


@pytest.fixture
def runs(tmp_path):
    """tmp_path/runs/{plain,tools_memory}/{bot}/ with identical play in both setups, plus a control."""
    root = tmp_path / "runs"
    for bot in (*BOTS, "control"):
        hands, decisions = play_rows(bot, POLICIES.get(bot, passive))
        for setup in ("plain", "tools_memory"):
            write_run(root / setup / bot, setup, bot, hands, decisions)
    return root


def no_presenter(tmp_path):
    path = tmp_path / "presenter.json"
    path.write_text(json.dumps({"format": "poker-presenter-v1", "spots": []}))
    return path


def build(runs, tmp_path, presenter=None, per_bot=100, sample_seed=7):
    return export.build_poker_demo_data(runs, presenter or no_presenter(tmp_path), per_bot=per_bot,
                                        sample_seed=sample_seed)


def model_spots(rows, bot):
    return {(r["seed"], r["hand_number"], r["decision_index"]): right for r, right in exploit_spots(rows, bot)}


def rewrite(path, change):
    """Apply change(row) to every row of a JSONL file."""
    rows = [json.loads(line) for line in path.read_text().splitlines()]
    path.write_text("".join(json.dumps(change(row) or row) + "\n" for row in rows))


# ---------- eligibility ----------


def test_eligible_spots_are_exploit_spots_in_both_setups(runs, tmp_path):
    data = build(runs, tmp_path)
    plain = export.read_match(runs / "plain" / "maniac")
    expected = sorted(model_spots(list(plain["model_rows"].values()), "maniac"))
    assert expected, "the fixture should have maniac spots (the model faces its preflop raise)"
    got = sorted((s["seed"], s["hand_number"], s["decision_index"]) for s in data["spots"] if s["bot"] == "maniac")
    assert got == expected
    assert data["counts"]["eligible"]["maniac"] == len(expected)


def test_a_state_mismatch_between_setups_is_not_eligible(runs, tmp_path):
    plain = export.read_match(runs / "plain" / "maniac")
    key = sorted(model_spots(list(plain["model_rows"].values()), "maniac"))[0]

    def change(row):
        if (row["seed"], row["hand_number"], row["decision_index"]) == key:
            row["pot"] += 1

    rewrite(runs / "tools_memory" / "maniac" / "decisions.jsonl", change)
    data = build(runs, tmp_path)
    keys = {(s["seed"], s["hand_number"], s["decision_index"]) for s in data["spots"] if s["bot"] == "maniac"}
    assert key not in keys
    assert keys  # the rest are still there


def test_a_spot_in_only_one_setup_is_not_eligible(runs, tmp_path):
    plain = export.read_match(runs / "plain" / "maniac")
    key = sorted(model_spots(list(plain["model_rows"].values()), "maniac"))[0]
    rewrite(runs / "tools_memory" / "maniac" / "decisions.jsonl",
            lambda row: None if (row["seed"], row["hand_number"], row["decision_index"]) != key
            else {**row, "player": "bot"})
    keys = {(s["seed"], s["hand_number"], s["decision_index"]) for s in build(runs, tmp_path)["spots"]}
    assert key not in keys


def test_the_control_bot_is_excluded(runs, tmp_path):
    data = build(runs, tmp_path)
    assert {s["bot"] for s in data["spots"]} <= set(BOTS)
    assert set(data["sources"]) == {"plain", "tools_memory"}
    assert set(data["sources"]["plain"]) == set(BOTS)


# ---------- sampling ----------


def test_sampling_is_deterministic_sorted_and_capped():
    keys = [(seed, hand, 1) for hand, seed in enumerate(range(500, 540))]
    first = export.sample_pool(keys, 10, 3)
    assert first == export.sample_pool(list(reversed(keys)), 10, 3)
    assert first == sorted(first, key=lambda k: (k[1], k[2]))
    assert len(first) == 10 and set(first) <= set(keys)
    assert export.sample_pool(keys, 10, 4) != first
    assert export.sample_pool(keys[:5], 10, 3) == sorted(keys[:5], key=lambda k: (k[1], k[2]))


def test_pool_spots_are_marked_and_limited_per_bot(runs, tmp_path):
    data = build(runs, tmp_path, per_bot=2)
    for bot in BOTS:
        mine = [s for s in data["spots"] if s["bot"] == bot]
        assert len(mine) == min(2, data["counts"]["eligible"][bot])
        assert all(s["pool"] and not s["presenter"] for s in mine)
    assert data["sample_seed"] == 7


# ---------- presenter spots ----------


def presenter_file(tmp_path, spots):
    path = tmp_path / "picks.json"
    path.write_text(json.dumps({"format": "poker-presenter-v1", "spots": spots}))
    return path


def test_presenter_spots_are_added_and_flagged(runs, tmp_path):
    plain = export.read_match(runs / "plain" / "maniac")
    keys = sorted(model_spots(list(plain["model_rows"].values()), "maniac"), key=lambda k: (k[1], k[2]))
    pool = export.sample_pool(keys, 1, 7)
    outside = next(k for k in keys if k not in pool)
    picks = [{"bot": "maniac", "seed": outside[0], "hand_number": outside[1], "decision_index": outside[2]},
             {"bot": "maniac", "seed": pool[0][0], "hand_number": pool[0][1], "decision_index": pool[0][2]}]
    data = build(runs, tmp_path, presenter=presenter_file(tmp_path, picks), per_bot=1)
    by_key = {(s["seed"], s["hand_number"], s["decision_index"]): s for s in data["spots"] if s["bot"] == "maniac"}
    # presenter is the pick's 1-based rank in the picks file (the order docs/poker-presenter-picks.md numbers)
    assert by_key[outside]["presenter"] == 1 and not by_key[outside]["pool"]
    assert by_key[pool[0]]["presenter"] == 2 and by_key[pool[0]]["pool"]
    assert data["counts"]["presenter"]["maniac"] == 2
    assert data["counts"]["pool"]["maniac"] == 1


def test_an_ineligible_presenter_spot_fails_loudly(runs, tmp_path):
    picks = [{"bot": "maniac", "seed": SEEDS[0], "hand_number": 0, "decision_index": 0}]  # model's button open
    with pytest.raises(ValueError, match="presenter"):
        build(runs, tmp_path, presenter=presenter_file(tmp_path, picks))


# ---------- buttons and verdicts ----------


def menu_row(to_call, actions, **extra):
    amounts = {"fold": 0, "check": 0, "call": to_call, "raise_half_pot": 8, "raise_pot": 12, "all_in": 200}
    return {"to_call": to_call, "menu": [{"action": a, "amount": amounts[a]} for a in actions], **extra}


def test_buttons_map_to_menu_actions():
    full = export.button_actions(menu_row(2, ["fold", "call", "raise_half_pot", "raise_pot", "all_in"]))
    assert full == {"fold": "fold", "call": "call", "raise": "raise_half_pot"}
    checked = export.button_actions(menu_row(0, ["check", "raise_half_pot", "raise_pot", "all_in"]))
    assert checked == {"fold": None, "call": "check", "raise": "raise_half_pot"}


def test_raise_maps_to_all_in_when_it_is_the_only_aggressive_option():
    assert export.button_actions(menu_row(2, ["fold", "call", "all_in"]))["raise"] == "all_in"


def test_raise_is_disabled_with_no_aggressive_option():
    assert export.button_actions(menu_row(2, ["fold", "call"]))["raise"] is None


def test_raise_maps_to_the_smallest_aggressive_amount():
    row = {"to_call": 2, "menu": [{"action": "fold", "amount": 0}, {"action": "call", "amount": 2},
                                  {"action": "raise_pot", "amount": 12}, {"action": "raise_half_pot", "amount": 30}]}
    assert export.button_actions(row)["raise"] == "raise_pot"


def test_button_verdicts_match_exploit_spots_on_the_real_action(runs, tmp_path):
    checked = 0
    for bot in BOTS:
        plain = export.read_match(runs / "plain" / bot)
        for row, right in exploit_spots(list(plain["model_rows"].values()), bot):
            verdicts = export.button_verdicts(row, bot)
            assert verdicts[export.button_of(row["action"])] == right
            checked += 1
    assert checked


def test_verdicts_swap_the_action_without_touching_the_row():
    row = {"player": "model", "seat": "big_blind", "street": "preflop", "hole_cards": ["7c", "2d"], "board": [],
           "to_call": 2, "action": "fold", "amount": 0,
           "history": [{"street": "preflop", "seat": "button", "action": "min_raise", "amount": 4}],
           "menu": [{"action": "fold", "amount": 0}, {"action": "call", "amount": 2},
                    {"action": "raise_half_pot", "amount": 8}, {"action": "all_in", "amount": 200}]}
    before = copy.deepcopy(row)
    # Facing the maniac's raise preflop, no two cards are under 30% equity: only folding is wrong.
    assert export.button_verdicts(row, "maniac") == {"fold": False, "call": True, "raise": True}
    assert row == before


def test_each_spot_has_buttons_verdicts_and_a_reason(runs, tmp_path):
    for spot in build(runs, tmp_path)["spots"]:
        assert set(spot["buttons"]) == {"fold", "call", "raise"}
        for button in spot["buttons"].values():
            assert (button["action"] is None) == (button["right"] is None)
        assert spot["buttons"]["call"]["label"] in ("Call", "Check")
        assert spot["reason"].startswith("Against this bot")


# ---------- the opponent stat line ----------


def test_stat_line_uses_only_hands_committed_before_this_one(runs):
    match = export.read_match(runs / "tools_memory" / "maniac")
    stats = export.stat_lines(match, "maniac")
    # Hands 0 and 1 are the first pair: nothing is committed yet.
    assert stats(0)["n"] == 0 and stats(1)["n"] == 0
    assert "no history" in stats(0)["text"]
    # Hands 2 and 3 see hands 0 and 1 only (both got the maniac to act).
    assert stats(2) == stats(3)
    assert stats(2)["n"] == 2
    # Changing hand 2 or later can't change what hand 2 sees.
    rewrite(runs / "tools_memory" / "maniac" / "decisions.jsonl",
            lambda row: {**row, "action": "fold"} if row["hand_number"] >= 2 and row["player"] == "bot" else row)
    assert export.stat_lines(export.read_match(runs / "tools_memory" / "maniac"), "maniac")(2) == stats(2)


@pytest.mark.parametrize("bot, words", [
    ("calling_station", "called"),
    ("maniac", "bet or raised"),
    ("rock", "put money in before the flop"),
])
def test_stat_line_targets_each_bots_habit(runs, bot, words):
    stats = export.stat_lines(export.read_match(runs / "tools_memory" / bot), bot)
    line = stats(6)
    assert words in line["text"]
    assert line["n"] > 0 and 0 <= line["k"] <= line["n"]


@pytest.mark.parametrize("k, n, shown", [
    (683, 684, 99),   # rounds to 100, but it is not every time
    (684, 684, 100),
    (8, 8, 100),
    (1, 2, 50),
    (2, 3, 67),
    (0, 5, 0),
])
def test_stat_percent_says_100_only_when_it_is_every_time(k, n, shown):
    assert export.percent(k, n) == shown


def test_stat_line_shows_the_capped_percent(runs, monkeypatch):
    monkeypatch.setattr(export, "percent", lambda k, n: 42)
    line = export.stat_lines(export.read_match(runs / "tools_memory" / "maniac"), "maniac")(6)
    assert line["text"].endswith("(42%).")


# ---------- runout ----------


def test_runout_matches_make_deck_and_the_logged_hands(runs):
    for bot in BOTS:
        for hand in export.read_match(runs / "plain" / bot)["hands"].values():
            model_seat = "button" if hand["button"] == "model" else "big_blind"
            runout = export.runout(hand["seed"], model_seat)
            deck = make_deck(hand["seed"])
            assert runout["board"] == [deck[5], deck[6], deck[7], deck[9], deck[11]]
            assert runout["bot_hole"] == hand["hole_cards"]["bot"]
            assert runout["model_hole"] == hand["hole_cards"]["model"]
            assert runout["board"][:len(hand["board"])] == hand["board"]


# ---------- seats ----------


def test_seats_carry_action_reasoning_result_and_coached_extras(runs, tmp_path):
    data = build(runs, tmp_path)
    spot = next(s for s in data["spots"] if s["hand_number"] >= 2)
    hands = export.read_match(runs / "plain" / spot["bot"])["hands"]
    plain, coached = spot["seats"]["plain"], spot["seats"]["coached"]
    assert plain["reasoning"] == f"I will {plain['action']} here."
    assert plain["recheck"] is None
    assert coached["reasoning"] == f"I will {coached['action']} here."
    assert coached["recheck"] == f"Re-checked: {coached['action']} is fine."
    assert plain["chips"] == hands[spot["hand_number"]]["chip_delta"]["model"]
    assert plain["no_move"] is False
    assert "equity" not in plain
    assert coached["equity"] == 0.42 and coached["pot_odds"] == 0.25
    assert coached["self_check"]["first_action"] == "fold"
    assert coached["notes"] == [n["shown_text"] for n in MEMORY_ROW["verified_notes"]]


def test_coached_before_the_first_rewrite_has_no_notes(runs, tmp_path):
    spots = [s for s in build(runs, tmp_path)["spots"] if s["hand_number"] < 2]
    assert spots
    assert all(s["seats"]["coached"]["notes"] == [] for s in spots)


def test_a_fallback_shows_as_no_move(runs, tmp_path):
    plain = export.read_match(runs / "plain" / "maniac")
    key = sorted(model_spots(list(plain["model_rows"].values()), "maniac"))[0]
    rewrite(runs / "plain" / "maniac" / "decisions.jsonl",
            lambda row: {**row, "fallback": True, "parse_status": "unparseable"}
            if (row["seed"], row["hand_number"], row["decision_index"]) == key else row)
    spot = next(s for s in build(runs, tmp_path)["spots"]
                if (s["bot"], s["seed"], s["hand_number"], s["decision_index"]) == ("maniac", *key))
    assert spot["seats"]["plain"]["no_move"] is True
    assert spot["seats"]["plain"]["right"] is False
    assert spot["seats"]["coached"]["no_move"] is False


def test_strip_action_line():
    assert export.strip_action_line("Fold it.\n\n**ACTION: fold**") == "Fold it."
    assert export.strip_action_line("Call.\nACTION: call\n") == "Call."
    assert export.strip_action_line(None) == ""
    assert export.strip_action_line("Raise for value. ACTION: raise_pot") == "Raise for value."
    # Only the last marker is the answer (as the parser reads it); earlier text stays.
    assert export.strip_action_line("Best action: think.\nSo raise.\nACTION - raise_pot\nDone") == \
        "Best action: think.\nSo raise.\n\nDone"


def test_why_line_is_the_main_clause_of_the_first_sentence_in_the_third_person():
    reply = ("Given that you have a strong hand with Q8s and considering the opponent's tendency to fold, "
             "raising to half the pot could extract value from your opponent. Also, the pot is small.")
    assert export.why_line(reply) == "Raising to half the pot could extract value from its opponent."
    assert export.why_line("Given your pair, calling would put you at a disadvantage as you have few chips.") == \
        "Calling would put it at a disadvantage as it has few chips."
    assert export.why_line("Given that you're ahead, it's wise to bet since you hold the nuts.") == \
        "It's wise to bet since it holds the nuts."
    assert export.why_line("Given that the flop is Qd, Js, 8s, you are likely ahead and I will bet.") == \
        "It is likely ahead and it will bet."
    assert export.why_line("Calling keeps you in since you still have chips and you really are ahead.") == \
        "Calling keeps it in since it still has chips and it really is ahead."


def test_why_line_without_a_given_clause_keeps_the_first_sentence():
    assert export.why_line("Checking is fine here because you are behind. More text.") == \
        "Checking is fine here because it is behind."
    assert export.why_line("") == ""
    assert export.why_line("raise for value") == "Raise for value."


def test_why_line_is_short():
    long = "Given that you have a pair, " + "raising here would put a great deal of pressure on the opponent " * 4 + "today."
    why = export.why_line(long)
    assert len(why) <= export.WHY_MAX + 1 and why.endswith("…")
    assert not why[:-1].endswith(" ")


def test_seats_carry_a_why_line(runs, tmp_path):
    spot = build(runs, tmp_path)["spots"][0]
    for seat in ("plain", "coached"):
        entry = spot["seats"][seat]
        assert entry["why"] == export.why_line(entry["reasoning"])


def test_action_log_reads_from_the_visitors_seat():
    row = {"seat": "big_blind", "is_button": False, "history": [
        {"street": "preflop", "seat": "button", "action": "min_raise", "amount": 4},
        {"street": "preflop", "seat": "big_blind", "action": "call", "amount": 2},
        {"street": "flop", "seat": "big_blind", "action": "check", "amount": 0},
        {"street": "flop", "seat": "button", "action": "raise_two_thirds_pot", "amount": 5},
        {"street": "flop", "seat": "big_blind", "action": "raise_half_pot", "amount": 15},
        {"street": "flop", "seat": "button", "action": "all_in", "amount": 196},
    ]}
    texts = [entry["text"] for entry in export.action_log(row)]
    assert texts == [
        "Opponent posts 1 (small blind), you post 2 (big blind)",
        "Opponent raises to 4", "You call 2",
        "You check", "Opponent bets 5", "You raise to 15", "Opponent goes all in (196)",
    ]


def test_spot_shows_the_visitors_view(runs, tmp_path):
    spot = build(runs, tmp_path)["spots"][0]
    row = export.read_match(runs / "plain" / spot["bot"])["model_rows"][
        (spot["seed"], spot["hand_number"], spot["decision_index"])]
    assert spot["id"] == f"{spot['bot']}-{spot['hand_number']}-{spot['decision_index']}"
    view = spot["view"]
    assert view["hole_cards"] == row["hole_cards"] and view["board"] == row["board"]
    assert (view["pot"], view["to_call"], view["stack"], view["opponent_stack"]) == (
        row["pot"], row["to_call"], row["stack"], row["opponent_stack"])
    assert view["is_button"] == row["is_button"]
    assert spot["reveal"]["name"] and spot["reveal"]["habit"]
    assert spot["stat"]["text"]


# ---------- the file ----------


def test_cli_writes_the_file(runs, tmp_path, capsys):
    out = tmp_path / "out" / "poker_data.json"
    code = export.main(["--runs", str(runs), "--presenter", str(no_presenter(tmp_path)), "--out", str(out)])
    assert code == 0
    data = json.loads(out.read_text())
    assert data["format"] == "poker-demo-data-v1"
    assert data["metrics_version"] == "poker-metrics-v3"
    assert data["model"] == "fake:7b"
    assert data["counts"]["spots"] == len(data["spots"])
    assert not out.with_suffix(".json.tmp").exists()
    assert "Wrote" in capsys.readouterr().out


def test_cli_reports_an_ineligible_presenter_spot(runs, tmp_path, capsys):
    picks = presenter_file(tmp_path, [{"bot": "rock", "seed": 1, "hand_number": 0, "decision_index": 0}])
    code = export.main(["--runs", str(runs), "--presenter", str(picks), "--out", str(tmp_path / "x.json")])
    assert code == 1
    assert "presenter" in capsys.readouterr().err


# ---------- the real runs (skipped when results/ is not here) ----------


@pytest.mark.skipif(not (REAL_RUNS / "plain" / "rock").is_dir(), reason="results/poker_runs not present")
def test_real_runs_export_has_the_pool_and_every_presenter_spot(tmp_path):
    data = export.build_poker_demo_data(REAL_RUNS, PRESENTER)
    picks = json.loads(PRESENTER.read_text())["spots"]
    for bot in BOTS:
        assert data["counts"]["pool"][bot] == 100
        assert data["counts"]["presenter"][bot] == 5
    by_key = {(s["bot"], s["seed"], s["hand_number"], s["decision_index"]): s for s in data["spots"]}
    for rank, pick in enumerate(picks, start=1):
        spot = by_key[(pick["bot"], pick["seed"], pick["hand_number"], pick["decision_index"])]
        assert spot["presenter"] == rank
        assert spot["seats"]["plain"]["action"] == pick["plain_action"]
        assert spot["seats"]["coached"]["right"] == pick["coached_right"]
    station = next(p for p in picks if p["bot"] == "calling_station")
    key = (station["seed"], station["hand_number"], station["decision_index"])
    row = export.read_match(REAL_RUNS / "tools_memory" / "calling_station")["model_rows"][key]
    coached = by_key[("calling_station", *key)]["seats"]["coached"]
    first_reply = export.strip_action_line(row["raw_response"])
    assert first_reply and coached["reasoning"] == first_reply
    assert coached["recheck"] == export.strip_action_line(row["self_check"]["second_raw"])
    for spot in data["spots"]:
        assert spot["buttons"][export.button_of(spot["seats"]["plain"]["action"])]["right"] == \
            spot["seats"]["plain"]["right"] or spot["seats"]["plain"]["no_move"]
