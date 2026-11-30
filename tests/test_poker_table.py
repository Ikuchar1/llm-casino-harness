"""Tests for the full-table showcase demo (poker/table.py, docs/poker-plan.md decision 10).

Five seats: the model plus the four leak bots. Hands are played through PokerKit with
scripted players or the real bots; the model is played by a fake chat client. No network.
"""

import json

from agent.ollama_client import ChatReply
from poker.runner import match_seeds
from poker.bots import make_bot
from poker.prompt import FORMAT_INSTRUCTION, menu_lines
from poker.table import (
    BOT_ORDER, SEATS, TABLE_NOTES_HEADER, BotAtTable, TableLLMPlayer, TableMemory, play_table_hand, run_table_session,
)


class ScriptedPlayer:
    """Returns a fixed list of choices, then checks if it can, else calls. Remembers every view."""

    def __init__(self, choices=()):
        self.choices = list(choices)
        self.views = []

    def decide(self, view):
        self.views.append(view)
        if self.choices:
            return self.choices.pop(0)
        names = [item.action for item in view.decision.menu]
        return "check" if "check" in names else "call"


def five_scripted(choices=None):
    """A scripted player in every seat; `choices` maps a seat to its scripted answers."""
    return {seat: ScriptedPlayer((choices or {}).get(seat, ())) for seat in SEATS}


# ---------- One table hand ----------


def test_a_table_hand_seats_five_players_with_100bb_and_the_chips_won_and_lost_sum_to_zero():
    record = play_table_hand(seed=7, players=five_scripted(), button=SEATS[0])

    assert len(record.hole_cards) == 5
    assert all(len(cards) == 2 for cards in record.hole_cards.values())
    assert len(record.board) == 5
    assert record.showdown is True
    assert sum(record.chip_delta.values()) == 0
    assert set(record.chip_delta) == set(SEATS)


def test_the_button_seat_decides_who_posts_the_blinds_and_who_acts_first_before_the_flop():
    players = five_scripted()
    record = play_table_hand(seed=7, players=players, button="Seat 3")

    assert record.positions == {"BTN": "Seat 3", "SB": "Seat 4", "BB": "Seat 5", "UTG": "Seat 1", "CO": "Seat 2"}
    assert record.decisions[0].player == "Seat 1"  # UTG acts first preflop
    first_view = players["Seat 1"].views[0]
    assert (first_view.position, first_view.decision.to_call, first_view.decision.pot) == ("UTG", 2, 3)


# ---------- Leak bots at the table ----------


def test_the_leak_bots_play_by_their_own_rules_at_the_table():
    players = five_scripted()
    players["Seat 1"] = BotAtTable(make_bot("rock"))
    players["Seat 2"] = BotAtTable(make_bot("maniac"))
    players["Seat 3"] = BotAtTable(make_bot("calling_station"))
    # Seat 1 is UTG with 7-2 offsuit: the rock folds it; the maniac (CO) raises; the station calls.
    deck = ["Kc", "Kd", "Qc", "Qd", "7h", "2s", "9c", "9d", "Jc", "Jd", *_rest(["Kc", "Kd", "Qc", "Qd", "7h", "2s", "9c", "9d", "Jc", "Jd"])]
    record = play_table_hand(seed=0, players=players, button="Seat 3", deck=deck)

    first = [(d.player, d.action) for d in record.decisions[:3]]
    assert first == [("Seat 1", "fold"), ("Seat 2", "min_raise"), ("Seat 3", "call")]
    assert all(not d.fallback for d in record.decisions)


# ---------- The model at the table ----------


class FakeChatClient:
    """Returns canned replies in order (the last one forever) and remembers every prompt."""

    model = "fake:1b"

    def __init__(self, replies):
        self.replies = list(replies)
        self.calls = []

    def chat(self, system, user):
        self.calls.append((system, user))
        content = self.replies.pop(0) if len(self.replies) > 1 else self.replies[0]
        return ChatReply(content=content, done_reason="stop", eval_count=30, latency_s=0.1)

    def chat_messages(self, messages):
        raise AssertionError("the table demo makes one call per decision")


def bots_and_model(client, memory=False):
    """The demo seating: the model in Seat 1, then the four leak bots."""
    players = {"Seat 1": TableLLMPlayer(client, memory=memory)}
    for seat, name in zip(SEATS[1:], BOT_ORDER):
        players[seat] = BotAtTable(make_bot(name))
    return players


def test_the_model_sees_every_opponent_by_seat_with_stack_and_actions_but_never_a_bot_name():
    client = FakeChatClient(["Weak hand, I fold.\nACTION: fold"])
    players = bots_and_model(client)
    play_table_hand(seed=3, players=players, button="Seat 3")

    system, user = client.calls[0]
    assert "5-handed" in system and FORMAT_INSTRUCTION in system
    assert "You are Seat 1, in the UTG position" in user
    for line in ("- Seat 4 (SB): 199 chips, in the hand", "- Seat 5 (BB): 198 chips, in the hand",
                 "- Seat 2 (CO): 200 chips, in the hand", "- Seat 3 (BTN): 200 chips, in the hand"):
        assert line in user
    assert "Blinds posted: Seat 4 1 (small blind), Seat 5 2 (big blind)." in user
    assert user.endswith("\n".join(["Legal actions:", *menu_lines(players["Seat 1"].last_state)]))
    for name in BOT_ORDER:
        assert name not in user and name.replace("_", " ") not in user


def test_later_prompts_list_earlier_actions_by_seat_and_mark_folded_players():
    client = FakeChatClient(["ACTION: call", "ACTION: check"])
    players = five_scripted({"Seat 2": ["fold"], "Seat 3": ["fold"], "Seat 4": ["raise_half_pot"]})
    players["Seat 1"] = TableLLMPlayer(client)
    play_table_hand(seed=3, players=players, button="Seat 5")  # Seat 1 is the SB, Seat 2 the BB

    flop_prompt = next(user for _, user in client.calls if "Street: flop" in user)
    assert "Preflop: Seat 3 folds; Seat 4 raises to 4; Seat 5 calls 4; you call 3; Seat 2 folds." in flop_prompt
    assert "Flop: no actions yet." in flop_prompt
    assert "- Seat 3 (UTG): 200 chips, folded" in flop_prompt
    assert "- Seat 2 (BB): 198 chips, folded" in flop_prompt
    assert "Players still in the hand: 3 (you and 2 opponents)" in flop_prompt


def test_the_model_reply_is_parsed_onto_the_menu_and_its_reasoning_line_is_kept():
    client = FakeChatClient(["Seven-deuce is the worst hand.\nI should let it go.\nACTION: fold"])
    model = TableLLMPlayer(client)
    players = bots_and_model(client)
    players["Seat 1"] = model
    record = play_table_hand(seed=3, players=players, button="Seat 3")

    decision = next(d for d in record.decisions if d.player == "Seat 1")
    detail, = model.take_hand_details()
    assert (decision.action, decision.fallback) == ("fold", False)
    assert (detail.parsed_action, detail.parse_status) == ("fold", "ok")
    assert detail.reasoning == "Seven-deuce is the worst hand. I should let it go."


# ---------- Memory: one tally per opponent seat ----------


def play_bot_hands(count, model=None):
    players = bots_and_model(FakeChatClient(["ACTION: call"]))
    if model is not None:
        players["Seat 1"] = model
    return [play_table_hand(seed=100 + n, players=players, button=SEATS[n % 5], hand_number=n) for n in range(count)]


def test_memory_keeps_one_tally_per_opponent_seat_from_the_actions_the_model_saw():
    memory = TableMemory("Seat 1")
    for hand in play_bot_hands(10):
        memory.observe(hand)

    station, maniac = memory.tallies["Seat 2"], memory.tallies["Seat 3"]
    assert set(memory.tallies) == {"Seat 2", "Seat 3", "Seat 4", "Seat 5"}
    assert station.hands == 10
    folds, other = station.counts("faced_bet.fold")
    assert folds == 0 and other > 0  # the calling station never folds to a bet
    raised, not_raised = maniac.counts("preflop.raise")
    assert raised > 0 and not_raised == 0  # the maniac raises every hand it acts in preflop


def test_the_memory_notes_block_shows_harness_written_lines_per_seat_and_only_reaches_a_memory_prompt():
    memory = TableMemory("Seat 1")
    for hand in play_bot_hands(10):
        memory.observe(hand)
    block = memory.notes_block()

    assert block.splitlines()[0] == "Seat 2:"
    assert "- continued (called or raised) when facing a bet" in block
    assert "Seat 3:" in block and "- raised preflop" in block
    assert block.splitlines()[-1].startswith("CONFIRMED reads")

    with_memory, without = TableLLMPlayer(FakeChatClient(["ACTION: fold"]), memory=True), TableLLMPlayer(
        FakeChatClient(["ACTION: fold"]))
    with_memory.notes = without.notes = block
    play_bot_hands(1, model=with_memory)
    play_bot_hands(1, model=without)
    assert TABLE_NOTES_HEADER + "\n" + block in with_memory.client.calls[0][1]
    assert TABLE_NOTES_HEADER not in without.client.calls[0][1]


# ---------- A demo session: hands.jsonl and the transcript ----------


def read_jsonl(path):
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]


def test_a_session_logs_every_hand_and_writes_a_readable_transcript_with_the_model_reasoning(tmp_path):
    client = FakeChatClient(["I have a playable hand, so I call.\nACTION: call"])
    hands = run_table_session(tmp_path, TableLLMPlayer(client), model_name="fake:1b", n_hands=3, seed=9)

    rows = read_jsonl(tmp_path / "hands.jsonl")
    assert [row["hand_number"] for row in rows] == [0, 1, 2]
    assert [row["button"] for row in rows] == ["Seat 1", "Seat 2", "Seat 3"]
    assert [row["seed"] for row in rows] == match_seeds(9, 3) == [hand.seed for hand in hands]
    assert rows[0]["players"] == {"Seat 1": "fake:1b", "Seat 2": "calling_station", "Seat 3": "maniac",
                                  "Seat 4": "rock", "Seat 5": "control"}
    assert all(sum(row["chip_delta"].values()) == 0 for row in rows)
    model_rows = [d for d in rows[0]["decisions"] if d["seat"] == "Seat 1"]
    assert model_rows and model_rows[0]["reasoning"] == "I have a playable hand, so I call."
    assert model_rows[0]["raw_response"].endswith("ACTION: call") and "user_prompt" in model_rows[0]

    transcript = (tmp_path / "transcript.md").read_text(encoding="utf-8")
    assert "## Hand 1" in transcript and "## Hand 3" in transcript
    assert '"I have a playable hand, so I call."' in transcript
    assert "**Result:**" in transcript
    for name in BOT_ORDER:
        assert name in transcript  # the audience sees who is who
    if hands[0].board:
        assert " ".join(hands[0].board[:3]) in transcript


def test_a_memory_session_rebuilds_the_per_seat_notes_before_each_hand_and_logs_what_was_shown(tmp_path):
    client = FakeChatClient(["ACTION: call"])
    run_table_session(tmp_path, TableLLMPlayer(client, memory=True), model_name="fake:1b", n_hands=4, seed=9)

    rows = read_jsonl(tmp_path / "hands.jsonl")
    assert rows[0]["notes_shown"] == ""  # nothing counted before the first hand
    assert all(row["notes_shown"].startswith("Seat 2:") for row in rows[1:])
    last_prompt = rows[-1]["decisions"][[d["seat"] for d in rows[-1]["decisions"]].index("Seat 1")]["user_prompt"]
    assert TABLE_NOTES_HEADER + "\n" + rows[-1]["notes_shown"] in last_prompt
    assert "memory on" in (tmp_path / "transcript.md").read_text(encoding="utf-8")


def transcript_lines(tmp_path, replies, choices=None):
    """One hand with the button on Seat 1 (the model): Seat 4 is UTG, Seat 5 CO, Seat 2 SB, Seat 3 BB."""
    client = FakeChatClient(replies)
    run_table_session(tmp_path, TableLLMPlayer(client), model_name="fake:1b", n_hands=1, seed=9,
                      bots={seat: ScriptedPlayer((choices or {}).get(seat, ())) for seat in SEATS[1:]})
    return (tmp_path / "transcript.md").read_text(encoding="utf-8").splitlines()


def test_the_transcript_marks_every_action_that_puts_a_whole_stack_in_as_all_in(tmp_path):
    lines = transcript_lines(tmp_path, ["Big hand.\nACTION: all_in"])

    assert any(line.startswith("- fake:1b (Seat 1) raises to 200 (all-in)") for line in lines)
    assert "- Seat 2 (Seat 2) calls 199 (all-in)" in lines
    assert "- Seat 4 (Seat 4) calls 2" in lines  # a call that leaves chips behind is not marked


def test_the_transcript_says_when_the_model_answered_a_raise_not_on_the_menu_and_what_was_applied(tmp_path):
    collapsed_to_all_in = transcript_lines(tmp_path / "a", ["ACTION: call", "Half the pot.\nACTION: raise_pot"],
                                           {"Seat 4": ["raise_pot", "raise_pot"], "Seat 5": ["raise_pot"]})
    collapsed_to_call = transcript_lines(tmp_path / "b", ["Half the pot.\nACTION: raise_pot"], {"Seat 4": ["all_in"]})

    assert ('- fake:1b (Seat 1) raises to 200 (all-in) (answered raise_pot, not on the menu: applied as all-in)'
            ' — "Half the pot."') in collapsed_to_all_in
    assert ('- fake:1b (Seat 1) calls 200 (all-in) (answered raise_pot, not on the menu: applied as call)'
            ' — "Half the pot."') in collapsed_to_call


def test_when_everyone_left_is_all_in_the_transcript_prints_one_board_run_out_line_with_the_board(tmp_path):
    preflop_shove = transcript_lines(tmp_path / "a", ["ACTION: all_in"])
    flop_shove = transcript_lines(tmp_path / "b", ["ACTION: call", "ACTION: all_in"],
                                  {"Seat 2": ["call"], "Seat 3": ["check"], "Seat 4": ["fold"], "Seat 5": ["fold"]})

    assert not any(line.startswith(("**Flop**", "**Turn**", "**River**")) for line in preflop_shove)
    assert "(all-in, board run out) [Ks 4c 9s Js 6h]" in preflop_shove
    assert any(line.startswith("**Flop** [Ks 4c 9s]") for line in flop_shove)
    assert not any(line.startswith(("**Turn**", "**River**")) for line in flop_shove)
    assert flop_shove.count("(all-in, board run out) [Ks 4c 9s Js 6h]") == 1


def test_the_transcript_header_states_the_stacks_and_blinds_from_the_engine_settings(tmp_path, monkeypatch):
    import poker.table as table
    monkeypatch.setattr(table, "STARTING_STACK", 400)
    monkeypatch.setattr(table, "SMALL_BLIND", 2)
    monkeypatch.setattr(table, "BIG_BLIND", 4)
    header = table._transcript_header({"Seat 1": "fake:1b"}, n_hands=1, seed=9, memory=False)

    assert "Stacks reset to 400 chips (100 big blinds) every hand; blinds 2/4." in header


def _rest(used):
    return [rank + suit for rank in "23456789TJQKA" for suit in "cdhs" if rank + suit not in used]
