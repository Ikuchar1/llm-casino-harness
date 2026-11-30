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
        event(10, 1, [read("faced_bet.fold", 5, 6)]),  # more against than for: contrary from here
        event(16, 2, [read("faced_bet.fold", 6, 9)]),
        event(20, 3, [read("preflop.no_vpip", 18, 1)]),  # faced_bet.fold dropped here
    ]

    (fold, vpip) = mm.lock_in(events)

    assert (fold.key, fold.first_contrary_hands, fold.ended_hands, fold.hands_locked, fold.censored) == (
        "faced_bet.fold", 10, 20, 10, False)
    assert fold.ended_by == "dropped"
    assert (vpip.key, vpip.first_contrary_hands, vpip.censored) == ("preflop.no_vpip", None, True)


def test_a_read_replaced_by_its_opposite_key_is_revised_and_one_never_dropped_is_censored_at_the_last_rewrite():
    events = [
        event(6, 0, [read("faced_bet.fold.flop", 3, 4), read("preflop.vpip", 5, 6)]),  # both contrary
        event(10, 1, [read("faced_bet.continue.flop", 4, 2), read("preflop.vpip", 8, 9)]),
        event(16, 2, [read("faced_bet.continue.flop", 6, 2), read("preflop.vpip", 13, 14)]),
    ]

    fold, vpip, cont = mm.lock_in(events)

    assert (fold.ended_by, fold.hands_locked, fold.censored) == ("revised", 4, False)
    assert (vpip.ended_by, vpip.hands_locked, vpip.censored) == (None, 10, True)
    assert cont.key == "faced_bet.continue.flop"


def test_a_read_whose_early_counts_were_contrary_but_now_back_it_is_not_lock_in():
    # smoke v5 memory_maniac faced_bet.raise.flop: 4/1 at the first rewrite, then 8/1 and on
    events = [
        event(6, 0, [read("faced_bet.raise.flop", 4, 1)]),
        event(10, 1, [read("faced_bet.raise.flop", 8, 1)]),
        event(16, 2, [read("faced_bet.raise.flop", 14, 2)]),
    ]

    (raise_read,) = mm.lock_in(events)

    assert (raise_read.first_contrary_hands, raise_read.hands_locked) == (None, None)


def test_a_read_of_a_mostly_pure_habit_is_not_lock_in():
    # pilot memory_rock faced_bet.fold "folds to most bets" at 47/16: the evidence still backs it
    events = [event(20, 0, [read("faced_bet.fold", 12, 4)]), event(94, 1, [read("faced_bet.fold", 47, 16)])]

    (fold,) = mm.lock_in(events)

    assert fold.hands_locked is None


def test_a_read_the_model_still_cites_after_the_tally_stops_listing_its_key_is_ended_by_the_harness():
    # memory-v5 lists only the dominant key of a pair, so a cited read whose evidence flipped
    # lands in unlisted_keys, not verified_notes: the model kept it, the harness dropped it
    events = [
        event(6, 0, [read("faced_bet.fold", 4, 3), read("preflop.vpip", 5, 0)]),
        event(10, 1, [], unlisted_keys=[{"text": "folds to bets", "opportunity_key": "faced_bet.fold"}]),
    ]

    fold, vpip = mm.lock_in(events)
    summary = mm.summarize_memory(events, [], "control")

    assert (fold.ended_by, vpip.ended_by) == ("harness", "dropped")
    assert summary["lock_in"]["ended_by"] == {"dropped": 1, "revised": 0, "harness": 1}


def test_the_mean_hands_locked_covers_only_ended_reads_and_censored_ones_are_reported_apart():
    events = [
        event(6, 0, [read("faced_bet.fold", 3, 4), read("preflop.vpip", 5, 6)]),
        event(10, 1, [read("preflop.vpip", 8, 9)]),  # faced_bet.fold dropped after 4 hands locked
        event(40, 2, [read("preflop.vpip", 13, 14)]),  # preflop.vpip still held: 34 hands, censored
    ]

    lock = mm.summarize_memory(events, [], "control")["lock_in"]

    assert (lock["contrary_reads"], lock["censored"]) == (2, 1)
    assert lock["mean_hands_locked"] == 4
    assert lock["censored_mean_hands_locked"] == 34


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
    ("checks with no bet to face on the turn", "checked_to.check.turn", 3, 1, False),  # v5 control: echoes the tally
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


def test_the_contradiction_rate_per_rewrite_counts_contradicted_reads_over_the_classified_ones():
    events = [
        event(6, 0, [read("faced_bet.fold", 10, 1, text="never folds to bets"),
                     read("preflop.no_vpip", 9, 0, text="plays very few hands"),
                     read("checked_to.check", 1, 1, text="checks a lot")]),  # 50/50: unclassified
        event(10, 1, []),
    ]

    first, second = mm.contradiction_by_rewrite(events)
    overall = mm.contradiction_rate(events)

    assert (first.hands_seen, first.reads, first.contradicted.k, first.contradicted.n) == (6, 3, 1, 2)
    assert (second.reads, second.contradicted.n) == (0, 0)
    assert (overall.k, overall.n) == (1, 2)


def model_decision(notes_version, player="model"):
    return {"player": player, "notes_version": notes_version, "hand_number": 0}


def test_the_correct_read_rate_is_the_share_of_decisions_whose_prompt_held_a_confirmed_read_of_the_bots_habit():
    events = [
        event(6, 0, [read("faced_bet.continue", 7, 0, status="TENTATIVE")]),  # the habit, not yet CONFIRMED
        event(10, 1, [read("faced_bet.continue.flop", 9, 0, status="CONFIRMED")]),  # a street variant counts
        event(16, 2, [read("showdown.reached", 20, 0, status="CONFIRMED")]),  # CONFIRMED, not the habit
    ]
    decisions = [model_decision(None), model_decision(0), model_decision(1), model_decision(1),
                 model_decision(2), model_decision(1, player="bot")]

    rate = mm.correct_read_rate(decisions, events, "calling_station")

    assert (rate.k, rate.n) == (2, 5)


def test_the_calling_stations_never_raises_and_plays_every_hand_preflop_reads_are_correct_reads():
    # pilot memory_calling_station: preflop.no_raise "never raises preflop" CONFIRMED at 99/0
    events = [event(6, 0, [read("preflop.no_raise", 99, 0, status="CONFIRMED")]),
              event(10, 1, [read("preflop.vpip", 98, 1, status="CONFIRMED")])]

    rate = mm.correct_read_rate([model_decision(0), model_decision(1)], events, "calling_station")

    assert (rate.k, rate.n) == (2, 2)


def test_the_control_has_no_habit_so_it_has_no_correct_read_rate():
    assert mm.correct_read_rate([model_decision(None)], [], "control") is None


def test_rewrite_drop_counts_sum_unlisted_duplicate_and_mismatched_reads_and_a_v4_log_has_no_duplicates():
    unlisted = {"text": "x", "opportunity_key": "faced_bet.fold"}
    mismatch = {"text": "y", "opportunity_key": "preflop.vpip", "cited": [5, 0], "tally": [4, 1]}
    v5 = event(6, 0, [], unlisted_keys=[unlisted, unlisted], duplicate_keys=[unlisted], count_mismatches=[mismatch])
    v4 = event(10, 1, [], unlisted_keys=[unlisted])
    del v4["duplicate_keys"]

    assert mm.drop_counts([v5, v4]) == {"unlisted": 3, "duplicate": 1, "mismatch": 1}
