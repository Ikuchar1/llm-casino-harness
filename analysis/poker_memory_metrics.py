"""Memory metrics for the poker memory setups, from memory.jsonl (one event per notes rewrite)
plus the run's decisions. docs/poker-plan.md, "Memory".

A "read" is one opportunity key held in the verified notes over consecutive rewrites (an
episode: a key dropped and later picked up again is a new read).

1. Lock-in (lock_in). A read's tally holds contrary evidence at a rewrite when the evidence
   points the other way: its against count is more than its for count (the key's for share
   is below one half). The CONFIRMED purity gate (poker.memory.status_for) is not used: a
   read of a 75%-pure habit such as the rock's folding is correct, not locked in. Contrary
   evidence counts only while it is current: a read whose counts swing back (4 for and 5
   against at one rewrite, then 12 and 6) starts over. Lock-in is the committed hands from the first
   rewrite of the read's current contrary stretch to the first rewrite that no longer
   holds it (dropped, or "revised" when the opposite key, e.g. faced_bet.continue for
   faced_bet.fold, is held instead; "harness" when the model still cites it but the tally no
   longer lists its key, so the harness dropped it as unlisted: since memory-v5 lists only
   the dominant key of a pair, that is the model clinging to a read whose evidence
   flipped). A read still held at the last rewrite is censored: its hands_locked runs to
   the last rewrite and is only a lower bound.
2. Text vs evidence (contradicts). Since memory-v5 the decision prompt shows only the
   harness sentence (`shown_text`, written from the read's key and true counts by
   poker.memory.evidence); the model's own `text` is logged only. A read's text contradicts
   its evidence when the two point opposite ways on what the key measures, by this
   polarity heuristic:
   - Evidence: the key's rate of its concept (e.g. faced_bet.fold and faced_bet.continue
     both measure folding to a bet: fold rate = for share, or 1 - for share for the
     inverted key). Above 0.5 is high, below 0.5 is low, exactly 0.5 has no direction.
   - Text: the first word in the text that names the concept (CONCEPT_WORDS: a "positive"
     word like "folds", or an "opposite" word like "calls" or "continues", which says the
     concept is low). A negator (NEGATORS: never, rarely, not, few, ...) within 3 words
     before or 2 words after flips it ("never folds" = fold rate low); a hedge (HEDGES:
     sometimes, occasionally, ...) there leaves the text unclassified.
   - Contradiction: both have a direction and they differ. No concept word, a hedge, or a
     50/50 split gives None (unclassified, left out of the rate's denominator).
   The harness phrase "no bet to face" (the checked_to tally heading, which reads echo) is
   removed first, so its "no" doesn't flip "checks". Of the distinct smoke-run reads the
   test file lists, it flags exactly "never folds to bets" on faced_bet.fold (10/1, 11/8)
   and "folds to most bets" on faced_bet.continue at 12/3. It can miss a contradiction when
   an earlier concept word wins: "plays a tight, controlled game" on preflop.vpip at 54/1
   reads as "plays" (high), so it is not flagged.
3. Correct-read rate (correct_read_rate): of the model's decisions, the share whose prompt
   held a CONFIRMED read of the bot's true habit (TRUE_HABIT_KEYS; a street variant such as
   faced_bet.continue.flop counts as its key). A decision's notes are the verified notes of
   the rewrite its notes_version names; decisions before the first rewrite count as no.
4. Rewrite drops (drop_counts): reads dropped for citing a key the tally didn't list
   (unlisted), or a key an earlier read cites (duplicate), and cited counts the harness
   replaced (mismatch; the read is kept but TENTATIVE), summed over rewrites.
"""

import json
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Optional

from analysis.stats import Proportion

Event = dict[str, Any]


def _held(event: Event) -> dict[str, dict[str, Any]]:
    """The event's verified reads by key (the first, if a log ever repeats one)."""
    held: dict[str, dict[str, Any]] = {}
    for note in event.get("verified_notes") or []:
        held.setdefault(note["opportunity_key"], note)
    return held


def is_contrary(for_count: int, against_count: int) -> bool:
    """The evidence now points the other way: the key's for share is below one half."""
    return against_count > for_count


# The complementary key of each outcome (the street suffix carries over).
_OPPOSITE_OUTCOMES = {
    ("faced_bet", "fold"): "continue", ("faced_bet", "continue"): "fold",
    ("faced_bet", "raise"): "no_raise", ("faced_bet", "no_raise"): "raise",
    ("checked_to", "bet"): "check", ("checked_to", "check"): "bet",
    ("preflop", "vpip"): "no_vpip", ("preflop", "no_vpip"): "vpip",
    ("preflop", "raise"): "no_raise", ("preflop", "no_raise"): "raise",
}


def opposite_key(key: str) -> Optional[str]:
    """faced_bet.fold.flop -> faced_bet.continue.flop; None for keys with no opposite (showdown, call)."""
    family, outcome, *street = key.split(".")
    other = _OPPOSITE_OUTCOMES.get((family, outcome))
    return None if other is None else ".".join([family, other, *street])


@dataclass(frozen=True)
class Read:
    """One read's life across rewrites. Hands are committed hands (hands_seen) at a rewrite."""

    key: str
    first_hands: int  # the rewrite that first held it
    last_held_hands: int  # the last rewrite that held it
    first_contrary_hands: Optional[int]  # the first rewrite holding it with contrary counts
    ended_hands: Optional[int]  # the first rewrite that no longer held it (None: censored)
    ended_by: Optional[str]  # "dropped", "revised" (opposite key held instead), "harness", or None
    hands_locked: Optional[int]  # ended (or the last rewrite, if censored) - first contrary
    censored: bool  # still held at the last rewrite


def lock_in(events: list[Event]) -> list[Read]:
    """Every read in the order it first appeared, with its lock-in (see the module docstring)."""
    if not events:
        return []
    open_reads: dict[str, dict[str, Any]] = {}
    done: list[tuple[int, Read]] = []
    order = 0
    for event in events:
        hands = event["hands_seen"]
        held = _held(event)
        unlisted = {note.get("opportunity_key") for note in event.get("unlisted_keys") or []}
        for key in [k for k in open_reads if k not in held]:
            state = open_reads.pop(key)
            ended_by = "harness" if key in unlisted else "revised" if opposite_key(key) in held else "dropped"
            done.append((state["order"], _read(key, state, hands, ended_by)))
        for key, note in held.items():
            state = open_reads.get(key)
            if state is None:
                state = open_reads[key] = {"order": order, "first": hands, "contrary": None}
                order += 1
            state["last"] = hands
            if not is_contrary(note["for_count"], note["against_count"]):
                state["contrary"] = None
            elif state["contrary"] is None:
                state["contrary"] = hands
    for key, state in open_reads.items():
        done.append((state["order"], _read(key, state, None, None)))
    return [read for _, read in sorted(done, key=lambda item: item[0])]


def _read(key: str, state: dict[str, Any], ended: Optional[int], ended_by: Optional[str]) -> Read:
    contrary = state["contrary"]
    end = state["last"] if ended is None else ended
    return Read(
        key=key, first_hands=state["first"], last_held_hands=state["last"], first_contrary_hands=contrary,
        ended_hands=ended, ended_by=ended_by, hands_locked=None if contrary is None else end - contrary,
        censored=ended is None,
    )


# 2. Text vs evidence ------------------------------------------------------------------

HIGH, LOW = "high", "low"

# (key family, outcome) -> (concept, inverted): what the key's for share measures, and whether
# the for share is the concept's rate (False) or 1 - its rate (True).
KEY_CONCEPTS: dict[tuple[str, str], tuple[str, bool]] = {
    ("faced_bet", "fold"): ("fold_to_bet", False), ("faced_bet", "continue"): ("fold_to_bet", True),
    ("faced_bet", "raise"): ("raise_to_bet", False), ("faced_bet", "no_raise"): ("raise_to_bet", True),
    ("faced_bet", "call"): ("call_to_bet", False),
    ("checked_to", "bet"): ("bet_checked_to", False), ("checked_to", "check"): ("bet_checked_to", True),
    ("preflop", "vpip"): ("play_hands", False), ("preflop", "no_vpip"): ("play_hands", True),
    ("preflop", "raise"): ("preflop_raise", False), ("preflop", "no_raise"): ("preflop_raise", True),
    ("showdown", "reached"): ("showdown", False),
}

# concept -> (positive word stems: the concept is high, opposite stems: the concept is low).
# A stem matches a word that starts with it, after an optional "pre" or "re" ("prefolds", "reraises").
CONCEPT_WORDS: dict[str, tuple[tuple[str, ...], tuple[str, ...]]] = {
    "fold_to_bet": (("fold",), ("call", "continu", "rais", "defend", "station")),
    "raise_to_bet": (("rais", "3-bet", "aggress"), ("call", "flat", "passiv")),
    "call_to_bet": (("call",), ("fold", "rais")),
    "bet_checked_to": (("bet", "rais", "aggress", "barrel", "stab"), ("check", "passiv")),
    "play_hands": (("play", "put", "money", "voluntar", "call", "limp", "loose", "enter", "vpip"),
                   ("fold", "tight", "nit", "premium")),
    "preflop_raise": (("rais", "open", "aggress", "3-bet"), ("call", "limp", "fold", "passiv")),
    "showdown": (("showdown",), ()),
}

NEGATORS = frozenset({"never", "rarely", "seldom", "not", "no", "hardly", "barely", "few", "fewer", "infrequently"})
HEDGES = frozenset({"sometimes", "occasionally", "mixed", "varies", "mixes"})
WORDS_BEFORE, WORDS_AFTER = 3, 2  # the window a negator or hedge must fall in

_WORD = re.compile(r"[a-z0-9]+(?:[-'][a-z0-9]+)*")
# The tally heading's own words (poker.memory: "no bet to face after the flop"): a read that
# echoes it would have its "no" flip the concept word next to it.
_HARNESS_PHRASE = re.compile(r"\bno bets? to face\b")


def _concept(key: str) -> Optional[tuple[str, bool]]:
    family, outcome, *_ = key.split(".") + [""]
    return KEY_CONCEPTS.get((family, outcome))


def evidence_direction(key: str, for_count: int, against_count: int) -> Optional[str]:
    """HIGH or LOW for the key's concept rate (see the module docstring); None at 50/50 or no opportunities."""
    concept = _concept(key)
    total = for_count + against_count
    if concept is None or not total:
        return None
    rate = for_count / total
    if concept[1]:
        rate = 1 - rate
    if rate == 0.5:
        return None
    return HIGH if rate > 0.5 else LOW


def _matches(word: str, stems: tuple[str, ...]) -> bool:
    return any(re.match(rf"(?:pre|re-?)?{re.escape(stem)}", word) for stem in stems)


def text_direction(text: str, key: str) -> Optional[str]:
    """HIGH or LOW for what the text says about the key's concept; None if it can't be placed."""
    concept = _concept(key)
    if concept is None:
        return None
    positive, opposite = CONCEPT_WORDS[concept[0]]
    words = _WORD.findall(_HARNESS_PHRASE.sub(" ", text.lower()))
    for i, word in enumerate(words):
        if _matches(word, positive):
            direction = HIGH
        elif _matches(word, opposite):
            direction = LOW
        else:
            continue
        window = words[max(0, i - WORDS_BEFORE):i] + words[i + 1:i + 1 + WORDS_AFTER]
        if any(w in HEDGES for w in window):
            return None
        if any(w in NEGATORS or w.endswith("n't") for w in window):
            direction = LOW if direction == HIGH else HIGH
        return direction
    return None


def contradicts(note: dict[str, Any]) -> Optional[bool]:
    """True when the read's text and its evidence point opposite ways; None when either has no direction."""
    key = note["opportunity_key"]
    evidence = evidence_direction(key, note["for_count"], note["against_count"])
    said = text_direction(note.get("text") or "", key)
    if evidence is None or said is None:
        return None
    return evidence != said


@dataclass(frozen=True)
class RewriteContradictions:
    """One rewrite's verified reads: how many, and contradicted / classified (contradicts not None)."""

    notes_version: Optional[int]
    hands_seen: int
    reads: int
    contradicted: Proportion


def contradiction_by_rewrite(events: list[Event]) -> list[RewriteContradictions]:
    rows = []
    for event in events:
        verdicts = [contradicts(note) for note in event.get("verified_notes") or []]
        classified = [v for v in verdicts if v is not None]
        rows.append(RewriteContradictions(event.get("notes_version"), event["hands_seen"], len(verdicts),
                                          Proportion(sum(classified), len(classified))))
    return rows


def contradiction_rate(events: list[Event]) -> Proportion:
    """Contradicted / classified reads over every rewrite (a read held at 3 rewrites counts 3 times)."""
    rows = contradiction_by_rewrite(events)
    return Proportion(sum(r.contradicted.k for r in rows), sum(r.contradicted.n for r in rows))


# 3. Correct reads ---------------------------------------------------------------------

# Per bot, the tally keys (street suffix dropped) a read of its true habit cites (poker-plan
# decision 9). The control has no habit, so it gets no correct-read rate.
TRUE_HABIT_KEYS: dict[str, frozenset[str]] = {
    # never folds or raises: always checks or calls (so it plays every hand preflop)
    "calling_station": frozenset({"faced_bet.continue", "faced_bet.call", "faced_bet.no_raise", "checked_to.check",
                                  "preflop.no_raise", "preflop.vpip"}),
    # always bets or raises, never folds
    "maniac": frozenset({"faced_bet.continue", "faced_bet.raise", "checked_to.bet", "preflop.raise", "preflop.vpip"}),
    # plays only premium hands, folds to any bet without top pair
    "rock": frozenset({"preflop.no_vpip", "preflop.no_raise", "faced_bet.fold", "checked_to.check"}),
}

CONFIRMED = "CONFIRMED"


def _base_key(key: str) -> str:
    return ".".join(key.split(".")[:2])


def correct_read_rate(decisions: list[dict[str, Any]], events: list[Event], bot: str) -> Optional[Proportion]:
    """None for a bot with no true habit (the control, or an unknown bot)."""
    habit = TRUE_HABIT_KEYS.get(bot)
    if habit is None:
        return None
    correct = {event.get("notes_version") for event in events
               if any(note["status"] == CONFIRMED and _base_key(note["opportunity_key"]) in habit
                      for note in event.get("verified_notes") or [])}
    mine = [row for row in decisions if row.get("player") == "model"]
    return Proportion(sum(row.get("notes_version") is not None and row["notes_version"] in correct for row in mine),
                      len(mine))


# 4. Rewrite drops -----------------------------------------------------------------------


def drop_counts(events: list[Event]) -> dict[str, int]:
    """Summed over rewrites; a run logged before duplicate_key existed (memory-v4) counts 0 duplicates."""
    return {
        "unlisted": sum(len(event.get("unlisted_keys") or []) for event in events),
        "duplicate": sum(len(event.get("duplicate_keys") or []) for event in events),
        "mismatch": sum(len(event.get("count_mismatches") or []) for event in events),
    }


# Loading and the JSON summary (scripts/analyze_poker.py) ------------------------------

MEMORY_LOG = "memory.jsonl"


def load_memory(run_dir: Path) -> Optional[list[Event]]:
    """The run's rewrite events in log order, or None when the run has no memory.jsonl."""
    path = Path(run_dir) / MEMORY_LOG
    if not path.exists():
        return None
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def _proportion(rate: Optional[Proportion]) -> Optional[dict[str, Any]]:
    if rate is None:
        return None
    ratio = None if not rate.n else rate.k / rate.n
    return {"k": rate.k, "n": rate.n, "rate": ratio,
            "low": None if not rate.n else rate.low, "high": None if not rate.n else rate.high}


def summarize_memory(events: list[Event], decisions: list[dict[str, Any]], bot: str,
                     memory_version: Optional[str] = None) -> dict[str, Any]:
    """Every memory metric for one run, as plain JSON-ready values."""
    reads = lock_in(events)
    locked = [read for read in reads if read.hands_locked is not None]
    ended = [read.hands_locked for read in locked if not read.censored]
    censored = [read.hands_locked for read in locked if read.censored]
    return {
        "memory_version": memory_version,
        "rewrites": len(events),
        "lock_in": {
            "reads": [vars(read) for read in reads],
            "contrary_reads": len(locked),
            "ended_by": {how: sum(read.ended_by == how for read in reads) for how in ("dropped", "revised", "harness")},
            "censored": len(censored),
            # over the reads whose lock-in ended; a censored read's hands are only a lower bound
            "mean_hands_locked": sum(ended) / len(ended) if ended else None,
            "censored_mean_hands_locked": sum(censored) / len(censored) if censored else None,
        },
        "contradiction": _proportion(contradiction_rate(events)),
        "contradiction_by_rewrite": [
            {"notes_version": row.notes_version, "hands_seen": row.hands_seen, "reads": row.reads,
             "contradicted": _proportion(row.contradicted)} for row in contradiction_by_rewrite(events)],
        "correct_read": _proportion(correct_read_rate(decisions, events, bot)),
        "drops": drop_counts(events),
    }
