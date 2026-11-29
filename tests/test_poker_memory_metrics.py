"""Tests for the memory metrics (analysis/poker_memory_metrics.py) on hand-built memory events."""

import pytest

from analysis import poker_memory_metrics as mm


def read(key, for_count, against_count, status="TENTATIVE", text="a read"):
    return {"text": text, "for_count": for_count, "against_count": against_count, "opportunity_key": key,
            "status": status, "shown_text": f"{key} {for_count} of {for_count + against_count} — {status}"}


def event(hands_seen, notes_version, reads, **lists):
    return {"notes_version": notes_version, "hands_seen": hands_seen, "hand_number": hands_seen - 1,
            "verified_notes": reads, "count_mismatches": lists.get("count_mismatches", []),
            "unlisted_keys": lists.get("unlisted_keys", []), "duplicate_keys": lists.get("duplicate_keys", [])}


def test_lock_in_counts_the_hands_from_the_first_contrary_tally_to_the_rewrite_that_drops_the_read():
    events = [
        event(6, 0, [read("faced_bet.fold", 4, 0)]),
        event(10, 1, [read("faced_bet.fold", 5, 2)]),  # 2 > 0.2 x 5: contrary from here
        event(16, 2, [read("faced_bet.fold", 6, 4)]),
        event(20, 3, [read("preflop.no_vpip", 18, 1)]),  # faced_bet.fold dropped here
    ]

    (fold, vpip) = mm.lock_in(events)

    assert (fold.key, fold.first_contrary_hands, fold.ended_hands, fold.hands_locked, fold.censored) == (
        "faced_bet.fold", 10, 20, 10, False)
    assert fold.ended_by == "dropped"
    assert (vpip.key, vpip.first_contrary_hands, vpip.censored) == ("preflop.no_vpip", None, True)


def test_a_read_replaced_by_its_opposite_key_is_revised_and_one_never_dropped_is_censored_at_the_last_rewrite():
    events = [
        event(6, 0, [read("faced_bet.fold.flop", 3, 1), read("preflop.vpip", 5, 2)]),  # both contrary
        event(10, 1, [read("faced_bet.continue.flop", 4, 2), read("preflop.vpip", 8, 2)]),
        event(16, 2, [read("faced_bet.continue.flop", 6, 2), read("preflop.vpip", 13, 3)]),
    ]

    fold, vpip, cont = mm.lock_in(events)

    assert (fold.ended_by, fold.hands_locked, fold.censored) == ("revised", 4, False)
    assert (vpip.ended_by, vpip.hands_locked, vpip.censored) == (None, 10, True)
    assert cont.key == "faced_bet.continue.flop"


# Reads qwen2.5:7b wrote in the memory-v4 and memory-v5 smoke runs: (text, key, for, against, contradicts).
SMOKE_READS = [
    ("never folds to bets", "faced_bet.fold", 10, 1, True),  # v4 rock, the case that motivated memory-v5
    ("never folds to bets", "faced_bet.fold", 11, 8, True),  # v5 rock
    ("folds to most bets", "faced_bet.continue", 12, 3, True),  # control
    ("folds to most bets", "faced_bet.fold", 7, 0, False),
    ("calls most bets", "faced_bet.continue", 15, 0, False),
    ("never calls when faced with a bet", "faced_bet.fold", 2, 0, False),
    ("prefolds to most bets", "faced_bet.fold", 13, 8, False),
    ("raises frequently on the turn and river", "faced_bet.continue.turn", 10, 0, False),
    ("raises on the flop when facing a bet", "faced_bet.raise.flop", 4, 1, False),
    ("prefolds preflop", "preflop.no_vpip", 5, 0, False),
    ("plays very few hands", "preflop.no_vpip", 22, 3, False),
    ("plays almost every hand preflop", "preflop.vpip", 25, 0, False),
    ("preflop does not put money in voluntarily", "preflop.no_vpip", 9, 0, False),
    ("preflops calls more often than raises", "preflop.no_raise", 9, 0, False),
    ("raises preflop rarely", "preflop.no_raise", 9, 0, False),
    ("never raises preflop", "preflop.no_raise", 15, 0, False),
    ("preflops raises more often", "preflop.raise", 5, 0, False),
    ("continued (called or raised) when facing a bet 27 of 27 times", "faced_bet.continue", 27, 0, False),
]


@pytest.mark.parametrize("text, key, for_count, against_count, expected", SMOKE_READS)
def test_the_polarity_heuristic_flags_exactly_the_smoke_reads_whose_text_contradicts_their_evidence(
        text, key, for_count, against_count, expected):
    assert mm.contradicts(read(key, for_count, against_count, text=text)) is expected


@pytest.mark.parametrize("text, key, for_count, against_count", [
    ("checks to bet on the turn", "checked_to.check.turn", 1, 1),  # the evidence is a 50/50 split
    ("never folds to bets", "faced_bet.no_raise", 13, 5),  # the text says nothing about raising
    ("sometimes folds", "faced_bet.fold", 9, 1),  # a hedge, no polarity
])
def test_a_read_the_heuristic_cannot_place_is_unclassified(text, key, for_count, against_count):
    assert mm.contradicts(read(key, for_count, against_count, text=text)) is None
