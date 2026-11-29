"""Tests for the full-table showcase demo (poker/table.py, docs/poker-plan.md decision 10).

Five seats: the model plus the four leak bots. Hands are played through PokerKit with
scripted players or the real bots; the model is played by a fake chat client. No network.
"""

from poker.bots import make_bot
from poker.table import SEATS, BotAtTable, play_table_hand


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


def _rest(used):
    return [rank + suit for rank in "23456789TJQKA" for suit in "cdhs" if rank + suit not in used]
