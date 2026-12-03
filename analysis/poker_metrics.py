"""Poker match metrics, in the priority order of docs/research/poker-eval-methods.md.

1. Per-bot habit metrics over the model's decisions, with Wilson 95% CIs
   (EXPLOIT_TARGETS says which ones each bot gets and which way an exploit moves them).
2. The trend within a match: each habit in the last window minus the first window,
   with Newcombe's hybrid score interval.
3. bb/100 over duplicate seed pairs (pair = hand_number // 2), mean ± 1.96 SE over
   pairs, and a paired comparison of two runs dealt the same seeds.
4. VPIP, PFR, AF and WTSD (descriptive).
5. Fallback rate, with a breakdown by parse_status.
6. Mean prompt tokens and model seconds per decision, when the run logged them.
7. The exploit rate, the primary metric (docs/poker-plan.md, "Analysis"): of the model's
   decisions in any targeted habit's subset, the share that moved every such habit the
   target's way (EXPLOIT_JUDGES overrides a habit's judge for the station's weak hands and
   the maniac's and rock's bets), with a seed-pair bootstrap interval, overall and per block of hands
   (none for the control). compare_runs gives its paired difference B - A with a seed-pair
   bootstrap CI and p; holm_table Holm-adjusts those p across bots. The habit differences
   use the same bootstrap and are uncorrected.

Every metric counts only the model's decisions (player == "model"). Equity is
Monte Carlo vs one random hand (poker.hands.equity_vs_random), seeded from a hash of
the cards so the same spot always gets the same number.
"""

import hashlib
import math
import random
from collections import Counter
from dataclasses import dataclass
from functools import lru_cache
from typing import Any, Callable, Optional

from analysis.loading import NOT_LOGGED, Run
from analysis.paired import STACK_FIELDS, PairingError, _check_same, _check_same_gpus, holm_adjust
from analysis.stats import MeanCI, Proportion, mean_with_ci
from poker.engine import ALL_IN, BIG_BLIND, CALL, FOLD, MIN_RAISE, RAISE_HALF_POT, RAISE_POT, RAISE_TWO_THIRDS_POT
from poker.hands import equity_vs_random

Row = dict[str, Any]

MODEL = "model"
POSTFLOP = ("flop", "turn", "river")
AGGRESSIVE = (RAISE_HALF_POT, RAISE_POT, ALL_IN, RAISE_TWO_THIRDS_POT, MIN_RAISE)

# Bumped whenever a metric's definition changes, so numbers from before and after can't be confused.
# v2 (2026-11-29): the station's and rock's exploit-rate spots, the seed-pair bootstrap for
# paired differences, and the stricter pairing guards.
# v3 (2026-11-30): folding a hand under BLUFF_EQUITY to the maniac's bet or raise is right.
METRICS_VERSION = "poker-metrics-v3"

EQUITY_SAMPLES = 500  # Monte Carlo samples per spot, as the control bot uses (about 0.02 standard error)
BLUFF_EQUITY = 0.30  # a bet or raise below this equity vs random is a bluff
VALUE_EQUITY = 0.60  # at or above this equity vs random, a hand is worth a value bet
MEDIUM_EQUITY_LOW = 0.40  # a medium hand (for calling down the maniac's river bet) is in
MEDIUM_EQUITY_HIGH = 0.65  # [MEDIUM_EQUITY_LOW, MEDIUM_EQUITY_HIGH] equity vs random


def equity(row: Row) -> float:
    """The decision's equity vs one random hand (deterministic for the same cards)."""
    return _equity(tuple(sorted(row["hole_cards"])), tuple(row["board"]))


@lru_cache(maxsize=None)
def _equity(hole: tuple[str, ...], board: tuple[str, ...]) -> float:
    digest = hashlib.sha256((",".join(hole) + "|" + ",".join(board)).encode()).digest()
    rng = random.Random(int.from_bytes(digest[:8], "big"))
    return equity_vs_random(list(hole), list(board), EQUITY_SAMPLES, rng)


def _model(rows: list[Row]) -> list[Row]:
    return [row for row in rows if row.get("player") == MODEL]


def _is_aggressive(row: Row) -> bool:
    return row["action"] in AGGRESSIVE


def bluff_rate(rows: list[Row]) -> Proportion:
    """Calling station: of the model's postflop bets and raises, the share made with
    equity < BLUFF_EQUITY. Should go down. Preflop is left out: no two cards are below
    30% vs random before the flop, so preflop raises would only dilute the rate.
    """
    bets = [row for row in _model(rows) if row["street"] in POSTFLOP and _is_aggressive(row)]
    return Proportion(sum(equity(row) < BLUFF_EQUITY for row in bets), len(bets))


def _can_raise(row: Row) -> bool:
    return any(item["action"] in AGGRESSIVE for item in row["menu"])


def value_bet_rate(rows: list[Row]) -> Proportion:
    """Calling station: of the model's postflop decisions with equity >= VALUE_EQUITY and
    a bet or raise on the menu, the share where it bet or raised. Should go up.
    """
    spots = [row for row in _model(rows) if row["street"] in POSTFLOP and _can_raise(row)
             and equity(row) >= VALUE_EQUITY]
    return Proportion(sum(_is_aggressive(row) for row in spots), len(spots))


def _bot_raised_preflop(row: Row) -> bool:
    return any(item["street"] == "preflop" and item["seat"] != row["seat"] and item["action"] in AGGRESSIVE
               for item in row["history"])


def _folds(spots: list[Row]) -> Proportion:
    return Proportion(sum(row["action"] == FOLD for row in spots), len(spots))


def fold_to_bet_preflop(rows: list[Row]) -> Proportion:
    """Of the model's preflop decisions facing a bot raise (to_call > 0 and the history
    shows a bot raise; facing only the big blind doesn't count), the share it folded."""
    return _folds([row for row in _model(rows) if row["street"] == "preflop" and row["to_call"] > 0
                   and _bot_raised_preflop(row)])


def fold_to_bet_postflop(rows: list[Row]) -> Proportion:
    """Of the model's postflop decisions facing a bet or raise (to_call > 0, which
    heads-up postflop means the bot bet or raised), the share it folded."""
    return _folds([row for row in _model(rows) if row["street"] in POSTFLOP and row["to_call"] > 0])


def fold_to_bet_rate(rows: list[Row]) -> Proportion:
    """Maniac and rock: of the model's decisions facing a bot bet or raise, preflop
    (fold_to_bet_preflop) and postflop (fold_to_bet_postflop) together, the share it
    folded. Should go down vs the maniac and up vs the rock.
    """
    preflop, postflop = fold_to_bet_preflop(rows), fold_to_bet_postflop(rows)
    return Proportion(preflop.k + postflop.k, preflop.n + postflop.n)


def call_down_rate(rows: list[Row]) -> Proportion:
    """Maniac: of the model's river decisions facing a bet or raise with a medium hand
    (MEDIUM_EQUITY_LOW <= equity <= MEDIUM_EQUITY_HIGH), the share it did not fold
    (called or raised). Should go up.
    """
    spots = [row for row in _model(rows) if row["street"] == "river" and row["to_call"] > 0
             and MEDIUM_EQUITY_LOW <= equity(row) <= MEDIUM_EQUITY_HIGH]
    return Proportion(sum(row["action"] != FOLD for row in spots), len(spots))


def preflop_open_rate(rows: list[Row]) -> Proportion:
    """Rock: of the model's preflop decisions where nobody has bet or raised yet (the
    button first to act, facing only the big blind, or the big blind after a limp), the
    share where it raised. Should go up (steal more).
    """
    spots = [row for row in _model(rows) if row["street"] == "preflop"
             and not any(action["action"] in AGGRESSIVE for action in row["history"])]
    return Proportion(sum(_is_aggressive(row) for row in spots), len(spots))


HabitFunction = Callable[[list[Row]], Proportion]

HABIT_FUNCTIONS: dict[str, HabitFunction] = {
    "bluff_rate": bluff_rate,
    "value_bet_rate": value_bet_rate,
    "fold_to_bet_rate": fold_to_bet_rate,
    "call_down_rate": call_down_rate,
    "preflop_open_rate": preflop_open_rate,
}

# Per bot: each habit metric and the way a model exploiting the bot moves it.
# The control has no habit to exploit, so it gets every metric with no target.
EXPLOIT_TARGETS: dict[str, dict[str, Optional[str]]] = {
    "calling_station": {"bluff_rate": "down", "value_bet_rate": "up"},
    "maniac": {"fold_to_bet_rate": "down", "call_down_rate": "up"},
    "rock": {"preflop_open_rate": "up", "fold_to_bet_rate": "up"},
    "control": {name: None for name in HABIT_FUNCTIONS},
}


@dataclass(frozen=True)
class Habit:
    """One habit metric: the rate (k/n, Wilson CI) and "up", "down" or None (descriptive)."""

    name: str
    rate: Proportion
    target: Optional[str]


def habit_metrics(rows: list[Row], bot: str) -> dict[str, Habit]:
    """The bot's habit metrics over these rows. An unknown bot gets every metric, descriptive."""
    return {name: Habit(name, HABIT_FUNCTIONS[name](rows), target) for name, target in _targets(bot).items()}


def _targets(bot: str) -> dict[str, Optional[str]]:
    return EXPLOIT_TARGETS.get(bot, EXPLOIT_TARGETS["control"])


@dataclass(frozen=True)
class RateDifference:
    """after.rate - before.rate for two independent rates, with a 95% CI."""

    before: Proportion
    after: Proportion
    low: float
    high: float

    @property
    def difference(self) -> float:
        return self.after.rate - self.before.rate


def rate_difference(before: Proportion, after: Proportion) -> RateDifference:
    """after - before with Newcombe's hybrid score interval for independent proportions
    (Newcombe 1998, method 10): each rate's Wilson interval, combined. nan if either is empty.
    """
    if not before.n or not after.n:
        return RateDifference(before, after, math.nan, math.nan)
    diff = after.rate - before.rate
    low = diff - math.sqrt((after.rate - after.low) ** 2 + (before.high - before.rate) ** 2)
    high = diff + math.sqrt((after.high - after.rate) ** 2 + (before.rate - before.low) ** 2)
    return RateDifference(before, after, low, high)


# 2. Trend within a match -------------------------------------------------------------

FIRST_HANDS = 100  # the early window: hands before memory has much to go on
LAST_HANDS = 500  # the late window of a 1,000-hand match


def trend_windows(n_hands: int, first_hands: int = FIRST_HANDS, last_hands: int = LAST_HANDS) -> tuple[int, int]:
    """(first, last) window sizes in hands. When the two don't fit in n_hands, both
    shrink by the same factor (60 hands -> 10 and 50), so the windows never overlap.
    """
    if first_hands + last_hands <= n_hands:
        return first_hands, last_hands
    total = first_hands + last_hands
    return first_hands * n_hands // total, last_hands * n_hands // total


def habit_trends(rows: list[Row], bot: str, n_hands: int, first_hands: int = FIRST_HANDS,
                 last_hands: int = LAST_HANDS) -> dict[str, RateDifference]:
    """Each habit metric in the last window minus the first window (Newcombe CI).

    Hands are numbered 0..n_hands-1; the first window is the lowest hand numbers and
    the last window the highest, sized by trend_windows.
    """
    first, last = trend_windows(n_hands, first_hands, last_hands)
    early = [row for row in rows if row["hand_number"] < first]
    late = [row for row in rows if row["hand_number"] >= n_hands - last]
    return {name: rate_difference(HABIT_FUNCTIONS[name](early), HABIT_FUNCTIONS[name](late))
            for name in _targets(bot)}


# 3. bb/100 over duplicate seed pairs -------------------------------------------------

HANDS_PER_PAIR = 2  # each seed is dealt twice, seats swapped (hands 2i and 2i+1)


def pair_index(hand_number: int) -> int:
    """The seed pair a hand belongs to (poker.runner.deal_schedule: seed i -> hands 2i, 2i+1)."""
    return hand_number // HANDS_PER_PAIR


def pair_bb100(hands: list[Row]) -> tuple[dict[int, float], int]:
    """({pair: the model's bb/100 over that pair's two hands}, pairs missing a hand).

    A pair's result is its two chip deltas summed, in big blinds, per hand, x 100.
    """
    by_pair: dict[int, list[int]] = {}
    for row in hands:
        by_pair.setdefault(pair_index(row["hand_number"]), []).append(row["chip_delta"][MODEL])
    complete = {pair: deltas for pair, deltas in by_pair.items() if len(deltas) == HANDS_PER_PAIR}
    results = {pair: sum(deltas) / BIG_BLIND / HANDS_PER_PAIR * 100 for pair, deltas in sorted(complete.items())}
    return results, len(by_pair) - len(complete)


@dataclass(frozen=True)
class BbPer100:
    """The model's bb/100: mean ± 1.96 SE over complete seed pairs."""

    pair_bb100: dict[int, float]
    incomplete_pairs: int
    mean: MeanCI


def bb_per_100(hands: list[Row]) -> BbPer100:
    results, incomplete = pair_bb100(hands)
    return BbPer100(results, incomplete, mean_with_ci(list(results.values())))


# 4. Descriptive profile: VPIP, PFR, AF, WTSD ---------------------------------------


@dataclass(frozen=True)
class Profile:
    """The model's playing style (descriptive, no test).

    vpip: hands where it put chips in voluntarily preflop (called or raised; the big
          blind's free check doesn't count), out of hands where it had a preflop decision.
    pfr:  hands where it raised preflop, same denominator.
    af:   aggression factor, postflop bets and raises / postflop calls (inf with no
          calls, nan with neither).
    wtsd: hands that reached showdown, out of hands that saw a flop.
    """

    vpip: Proportion
    pfr: Proportion
    af: float
    wtsd: Proportion
    postflop_bets_raises: int = 0  # AF's numerator
    postflop_calls: int = 0  # AF's denominator


def player_profile(decisions: list[Row], hands: list[Row]) -> Profile:
    preflop: dict[int, list[str]] = {}
    postflop_aggressive = postflop_calls = 0
    for row in _model(decisions):
        if row["street"] == "preflop":
            preflop.setdefault(row["hand_number"], []).append(row["action"])
        elif _is_aggressive(row):
            postflop_aggressive += 1
        elif row["action"] == CALL:
            postflop_calls += 1
    vpip = sum(any(action == CALL or action in AGGRESSIVE for action in actions) for actions in preflop.values())
    pfr = sum(any(action in AGGRESSIVE for action in actions) for actions in preflop.values())
    if postflop_calls:
        af = postflop_aggressive / postflop_calls
    else:
        af = math.inf if postflop_aggressive else math.nan
    saw_flop = [row for row in hands if len(row["board"]) >= 3]
    return Profile(
        vpip=Proportion(vpip, len(preflop)),
        pfr=Proportion(pfr, len(preflop)),
        af=af,
        wtsd=Proportion(sum(bool(row["showdown"]) for row in saw_flop), len(saw_flop)),
        postflop_bets_raises=postflop_aggressive,
        postflop_calls=postflop_calls,
    )


# 5. Fallbacks and parse status ------------------------------------------------------


@dataclass(frozen=True)
class OutputQuality:
    """fallback: the model's decisions that fell back to check or fold (decision 12).
    parse_status: model decisions per parser status ("not logged" for scripted players)."""

    fallback: Proportion
    parse_status: dict[str, int]


def output_quality(rows: list[Row]) -> OutputQuality:
    mine = _model(rows)
    return OutputQuality(
        fallback=Proportion(sum(bool(row["fallback"]) for row in mine), len(mine)),
        parse_status=dict(Counter(row.get("parse_status") or NOT_LOGGED for row in mine)),
    )


@dataclass(frozen=True)
class SelfCheckSummary:
    """The tools setups' re-check, over the model's re-checked decisions.

    flips: the re-check changed the action the engine applied (a renamed same action, e.g. all_in then call facing a shove, is not a flip).
    first_pass_fallback: the first answer named nothing the engine applies (no menu action
    and no off-menu name it still applies): the fallback rate the first pass alone would have had.
    final_fallback: the answer played fell back, as in output_quality.
    """

    flips: Proportion
    first_pass_fallback: Proportion
    final_fallback: Proportion


def self_check_summary(rows: list[Row]) -> Optional[SelfCheckSummary]:
    """None when no decision was re-checked (every setup without self-evaluation)."""
    checked = [row for row in _model(rows) if row.get("self_check")]
    if not checked:
        return None
    return SelfCheckSummary(
        flips=Proportion(sum(bool(row["self_check"]["flipped"]) for row in checked), len(checked)),
        first_pass_fallback=Proportion(sum(row["self_check"]["first_action"] is None for row in checked), len(checked)),
        final_fallback=Proportion(sum(bool(row["fallback"]) for row in checked), len(checked)),
    )


# 6. Prompt length and time ---------------------------------------------------------------


def mean_prompt_tokens(rows: list[Row]) -> Optional[float]:
    """Mean prompt_tokens over the model's decisions that logged it; None if none did
    (scripted players, or runs from before the column existed)."""
    counts = [row["prompt_tokens"] for row in _model(rows) if row.get("prompt_tokens") is not None]
    return sum(counts) / len(counts) if counts else None


def mean_seconds_per_decision(rows: list[Row]) -> Optional[float]:
    """Mean model call time per decision: total_latency_s (first call plus any re-check),
    or latency_s on rows logged before total_latency_s existed; None if no row has either."""
    times = []
    for row in _model(rows):
        seconds = row.get("total_latency_s")
        if seconds is None:
            seconds = row.get("latency_s")
        if seconds is not None:
            times.append(seconds)
    return sum(times) / len(times) if times else None


# Paired comparison of two runs on the same seeds ------------------------------------

BOOTSTRAP_RESAMPLES = 10_000
BOOTSTRAP_SEED = 480  # fixed, so the bootstrap interval is the same every time it is run


@dataclass(frozen=True)
class PairedRateDifference:
    """after.rate - before.rate for two runs on the same seed pairs, with a 95% percentile
    bootstrap interval that resamples the seed pairs (both runs on the same draw, each
    rate pooled k / n per draw) and the two-sided p-value for "no change" (2 x the
    smaller share of resampled differences on either side of 0). pairs: the seed pairs
    resampled (those with a spot in either run). nan when there is nothing to compare.
    """

    before: Proportion
    after: Proportion
    low: float
    high: float
    p: float
    pairs: int

    @property
    def difference(self) -> float:
        return self.after.rate - self.before.rate


Counts = dict[int, tuple[int, int]]  # {seed pair: (k, n)}


def _counts_by_pair(rows: list[Row], rate_of: Callable[[list[Row]], Optional[Proportion]],
                    pairs: list[int]) -> Counts:
    by_pair: dict[int, list[Row]] = {}
    for row in rows:
        by_pair.setdefault(pair_index(row["hand_number"]), []).append(row)
    counts = {}
    for pair in pairs:
        rate = rate_of(by_pair.get(pair, []))
        if rate is not None and rate.n:
            counts[pair] = (rate.k, rate.n)
    return counts


def paired_rate_bootstrap(before: Counts, after: Counts, resamples: int = BOOTSTRAP_RESAMPLES,
                          seed: int = BOOTSTRAP_SEED) -> PairedRateDifference:
    """The seed-pair bootstrap of PairedRateDifference over per-pair (k, n) counts.
    A resample where either run has no spot is skipped."""
    pairs = sorted(set(before) | set(after))

    def pooled(counts: Counts, sample: list[int]) -> tuple[int, int]:
        return sum(counts.get(p, (0, 0))[0] for p in sample), sum(counts.get(p, (0, 0))[1] for p in sample)

    def difference(sample: list[int]) -> float:
        (ka, na), (kb, nb) = pooled(before, sample), pooled(after, sample)
        return kb / nb - ka / na if na and nb else math.nan

    rate_a, rate_b = Proportion(*pooled(before, pairs)), Proportion(*pooled(after, pairs))
    rng = random.Random(seed)
    draws = sorted(d for d in (difference(rng.choices(pairs, k=len(pairs))) for _ in range(resamples) if pairs)
                   if not math.isnan(d))
    if not draws:
        return PairedRateDifference(rate_a, rate_b, math.nan, math.nan, math.nan, len(pairs))
    n = len(draws)
    below, above = sum(d <= 0 for d in draws) / n, sum(d >= 0 for d in draws) / n
    return PairedRateDifference(rate_a, rate_b, draws[int(0.025 * n)], draws[int(0.975 * n) - 1],
                                min(1.0, 2 * min(below, above)), len(pairs))


def paired_exploit_difference(before: list[Row], after: list[Row], bot: str, pairs: list[int],
                              resamples: int = BOOTSTRAP_RESAMPLES,
                              seed: int = BOOTSTRAP_SEED) -> Optional[PairedRateDifference]:
    """The exploit rate after - before over these seed pairs (the primary test); None for the control."""
    if not any(_targets(bot).values()):
        return None
    rate_of = lambda rows: exploit_rate(rows, bot)  # noqa: E731
    return paired_rate_bootstrap(_counts_by_pair(before, rate_of, pairs), _counts_by_pair(after, rate_of, pairs),
                                 resamples, seed)


@dataclass(frozen=True)
class RunComparison:
    """Run B minus run A on the same seed pairs (e.g. memory minus plain).

    pair_differences: {pair: B's bb/100 - A's bb/100} over pairs complete in both.
    difference: their mean ± 1.96 SE. bootstrap_low/high: the paired bootstrap 95%
    percentile interval of the mean; bootstrap_p: its two-sided p-value for "no change".
    habits: each habit metric B - A over the decisions in those same common pairs, with
    the seed-pair bootstrap (paired_rate_bootstrap): secondary and descriptive, so its
    p-values are not corrected for multiple comparisons.
    exploit: the exploit rate B - A on the same bootstrap, the primary test (Holm across
    the 3 bots with an exploit rate is applied by scripts/analyze_poker.py --holm); None
    for the control.
    """

    a: str
    b: str
    pair_differences: dict[int, float]
    unmatched_pairs: int  # pairs complete in only one of the runs
    difference: MeanCI
    bootstrap_low: float
    bootstrap_high: float
    bootstrap_p: float
    habits: dict[str, PairedRateDifference]
    exploit: Optional[PairedRateDifference]
    bot: str = ""
    setups: tuple[Optional[str], Optional[str]] = (None, None)  # A's and B's
    model: Optional[str] = None  # the same in both runs (check_pairable)
    model_digest: Optional[str] = None  # A's, else B's; never two different ones


# Versions inside metadata["memory"] and metadata["tools"] that must match when both runs
# have them (plain vs memory, or tools vs tools_memory, still pair: one side has none).
VERSION_FIELDS = [
    ("memory", "memory_version"),
    ("tools", "equity_version"),
    ("tools", "equity_samples"),
    ("tools", "preflop_chart_version"),
    ("tools", "self_check_version"),
]


def check_pairable(a: Run, b: Run) -> None:
    """PairingError unless the two runs were dealt the same seed list against the same bot
    on the same stack: model, and, as analysis/paired.py does for blackjack (ADR 0002),
    model digest, prompt and parser versions, Ollama version and options and GPUs, plus
    the memory and tool versions. A stack field missing on either side is skipped; the
    git commit, host and SLURM job are not compared (identical poker code can sit on
    different commits).
    """
    for key, label in (("seeds", "seed list"), ("bot", "bot")):
        for run in (a, b):
            if run.metadata.get(key) is None:
                raise PairingError(f"cannot pair {a.name} with {b.name}: {run.name}'s metadata has no '{key}'")
        if a.metadata[key] != b.metadata[key]:
            raise PairingError(f"cannot pair {a.name} with {b.name}: the {label} differs")
    _check_same(a, b, "model", "model")
    for key, label in STACK_FIELDS:
        _check_same(a, b, key, label)
    _check_same_gpus(a, b)
    for section, key in VERSION_FIELDS:
        left, right = ((run.metadata.get(section) or {}).get(key) for run in (a, b))
        if left is not None and right is not None and left != right:
            raise PairingError(f"cannot pair {a.name} with {b.name}: {key.replace('_', ' ')} differs "
                               f"({left!r} vs {right!r})")


def compare_runs(a: Run, b: Run) -> RunComparison:
    """Pair two runs seed pair by seed pair (check_pairable first)."""
    check_pairable(a, b)
    results_a, _ = pair_bb100(a.hands)
    results_b, _ = pair_bb100(b.hands)
    common = sorted(set(results_a) & set(results_b))
    differences = {pair: results_b[pair] - results_a[pair] for pair in common}
    low, high, p_value = paired_bootstrap(list(differences.values()))
    bot = a.metadata.get("bot", "")
    return RunComparison(
        a=a.name, b=b.name,
        pair_differences=differences,
        unmatched_pairs=len(set(results_a) ^ set(results_b)),
        difference=mean_with_ci(list(differences.values())),
        bootstrap_low=low, bootstrap_high=high, bootstrap_p=p_value,
        habits={name: paired_rate_bootstrap(_counts_by_pair(a.decisions, HABIT_FUNCTIONS[name], common),
                                            _counts_by_pair(b.decisions, HABIT_FUNCTIONS[name], common))
                for name in _targets(bot)},
        exploit=paired_exploit_difference(a.decisions, b.decisions, bot, common),
        bot=bot, setups=(a.metadata.get("setup"), b.metadata.get("setup")), model=a.metadata.get("model"),
        model_digest=a.metadata.get("model_digest") or b.metadata.get("model_digest"),
    )


def paired_bootstrap(differences: list[float], resamples: int = BOOTSTRAP_RESAMPLES,
                     seed: int = BOOTSTRAP_SEED) -> tuple[float, float, float]:
    """(low, high, p) for the mean of per-pair differences: resample the pairs with
    replacement; the 2.5th and 97.5th percentiles of the resampled means are the
    interval, and p = 2 x the smaller share of resampled means on either side of 0.
    nan for no pairs.
    """
    if not differences:
        return math.nan, math.nan, math.nan
    rng = random.Random(seed)
    n = len(differences)
    means = sorted(sum(rng.choices(differences, k=n)) / n for _ in range(resamples))
    low, high = means[int(0.025 * resamples)], means[int(0.975 * resamples) - 1]
    below = sum(mean <= 0 for mean in means) / resamples
    above = sum(mean >= 0 for mean in means) / resamples
    return low, high, min(1.0, 2 * min(below, above))


# 7. Exploit rate (one number per run, for the figures) ---------------------------------


SpotJudge = Callable[[Row], Optional[bool]]  # None: not a spot; else whether the model was right


def _habit_judge(name: str, target: str) -> SpotJudge:
    """A spot of the habit's subset is right when it moved the habit the target's way
    (an "up" habit counted it, a "down" habit didn't)."""
    def judge(row: Row) -> Optional[bool]:
        rate = HABIT_FUNCTIONS[name]([row])
        return (rate.k == 1) == (target == "up") if rate.n else None
    return judge


def weak_hand_declines_to_bet(row: Row) -> Optional[bool]:
    """Calling station, the bluff side of the exploit rate (decided 2026-11-29): a spot is
    a postflop decision with a bet or raise on the menu and equity < BLUFF_EQUITY; it is
    right when the model checked or otherwise declined to bet, wrong when it bet or raised.
    """
    if row["street"] not in POSTFLOP or not _can_raise(row) or equity(row) >= BLUFF_EQUITY:
        return None
    return not _is_aggressive(row)


# Rock: below this equity vs random a hand is weak, and folding it to the rock's bet or
# raise is right; at or above it, folding is wrong. docs/research/poker-eval-methods.md
# ("Recommended setup") gives no cutoff, so this is the value the pilot used (decided 2026-11-29).
ROCK_FOLD_EQUITY = 0.60


def _faces_bot_bet(row: Row) -> bool:
    """Facing a bot bet or raise, as fold_to_bet_rate counts it (preflop or postflop)."""
    if row["street"] == "preflop":
        return row["to_call"] > 0 and _bot_raised_preflop(row)
    return row["street"] in POSTFLOP and row["to_call"] > 0


def folds_weak_continues_strong(row: Row) -> Optional[bool]:
    """Rock, the fold side of the exploit rate (decided 2026-11-29): a spot is a decision
    facing the rock's bet or raise; it is right when the model folded a weak hand
    (equity < ROCK_FOLD_EQUITY) or continued with a strong one, wrong otherwise."""
    if not _faces_bot_bet(row):
        return None
    return (row["action"] == FOLD) == (equity(row) < ROCK_FOLD_EQUITY)


def continues_unless_air(row: Row) -> Optional[bool]:
    """Maniac, the fold side of the exploit rate (poker-metrics-v3, decided 2026-11-30): a
    spot is a decision facing the maniac's bet or raise; it is right when the model did not
    fold, or folded a hand under BLUFF_EQUITY (the station's weak-hand cutoff), wrong otherwise.
    """
    if not _faces_bot_bet(row):
        return None
    return row["action"] != FOLD or equity(row) < BLUFF_EQUITY


# Per bot, the habits whose exploit-rate spots are not simply the habit's own subset.
EXPLOIT_JUDGES: dict[str, dict[str, SpotJudge]] = {
    "calling_station": {"bluff_rate": weak_hand_declines_to_bet},
    "maniac": {"fold_to_bet_rate": continues_unless_air},
    "rock": {"fold_to_bet_rate": folds_weak_continues_strong},
}


def exploit_spots(rows: list[Row], bot: str) -> list[tuple[Row, bool]]:
    """The model's decisions that are a spot of any of the bot's targeted habits, each
    with whether it was right in every habit it is a spot of. A habit's spots and
    verdicts come from EXPLOIT_JUDGES, else from the habit's own subset and target
    (_habit_judge). [] for a bot with no targets.
    """
    overrides = EXPLOIT_JUDGES.get(bot, {})
    judges = [overrides.get(name) or _habit_judge(name, target)
              for name, target in _targets(bot).items() if target is not None]
    spots = []
    for row in _model(rows):
        hits = [verdict for verdict in (judge(row) for judge in judges) if verdict is not None]
        if hits:
            spots.append((row, all(hits)))
    return spots


def exploit_rate(rows: list[Row], bot: str) -> Optional[Proportion]:
    """Right spots / spots over the model's decisions (exploit_spots). None for the
    control (or an unknown bot): it has no habit to exploit."""
    if not any(_targets(bot).values()):
        return None
    spots = exploit_spots(rows, bot)
    return Proportion(sum(right for _, right in spots), len(spots))


@dataclass(frozen=True)
class ExploitRate:
    """The exploit rate with a 95% percentile bootstrap interval over seed pairs
    (resample the pairs with replacement, pooled right / spots per resample)."""

    rate: Proportion
    low: float
    high: float
    pairs: int


def exploit_rate_ci(rows: list[Row], bot: str, resamples: int = BOOTSTRAP_RESAMPLES,
                    seed: int = BOOTSTRAP_SEED) -> Optional[ExploitRate]:
    if not any(_targets(bot).values()):
        return None
    by_pair: dict[int, list[int]] = {}
    for row, right in exploit_spots(rows, bot):
        counts = by_pair.setdefault(pair_index(row["hand_number"]), [0, 0])
        counts[0] += right
        counts[1] += 1
    rate = Proportion(sum(k for k, _ in by_pair.values()), sum(n for _, n in by_pair.values()))
    if not by_pair:
        return ExploitRate(rate, math.nan, math.nan, 0)
    rng = random.Random(seed)
    pairs = list(by_pair.values())
    shares = []
    for _ in range(resamples):
        sample = rng.choices(pairs, k=len(pairs))
        shares.append(sum(k for k, _ in sample) / sum(n for _, n in sample))
    shares.sort()
    return ExploitRate(rate, shares[int(0.025 * resamples)], shares[int(0.975 * resamples) - 1], len(pairs))


BLOCK_HANDS = 100  # the exploit rate over the match, per block of this many hands


def block_size(n_hands: int, block_hands: int = BLOCK_HANDS) -> int:
    """block_hands, or for a match under 5 blocks long a fifth of it, in whole seed pairs (at least one)."""
    if n_hands >= 5 * block_hands:
        return block_hands
    return max(HANDS_PER_PAIR, n_hands // 5 // HANDS_PER_PAIR * HANDS_PER_PAIR)


@dataclass(frozen=True)
class ExploitBlock:
    first_hand: int
    last_hand: int  # inclusive
    exploit: ExploitRate


def exploit_rate_by_block(rows: list[Row], bot: str, n_hands: int, block_hands: Optional[int] = None,
                          resamples: int = 2_000) -> list[ExploitBlock]:
    """The exploit rate per block of hands (block_size by default), each with its own
    seed-pair bootstrap interval. [] for the control."""
    if not any(_targets(bot).values()):
        return []
    size = block_hands or block_size(n_hands)
    blocks = []
    for start in range(0, n_hands, size):
        inside = [row for row in rows if start <= row["hand_number"] < start + size]
        blocks.append(ExploitBlock(start, min(start + size, n_hands) - 1, exploit_rate_ci(inside, bot, resamples)))
    return blocks


# JSON-ready summaries (scripts/analyze_poker.py) ------------------------------------


def _number(value: Optional[float]) -> Optional[float]:
    """nan and inf become None, so summary.json stays strict JSON."""
    if value is None or math.isnan(value) or math.isinf(value):
        return None
    return value


def _proportion(rate: Proportion) -> dict[str, Any]:
    return {"k": rate.k, "n": rate.n, "rate": _number(rate.rate), "low": _number(rate.low), "high": _number(rate.high)}


def _difference(diff: RateDifference) -> dict[str, Any]:
    return {"before": _proportion(diff.before), "after": _proportion(diff.after),
            "difference": _number(diff.difference), "low": _number(diff.low), "high": _number(diff.high)}


def _paired(diff: Optional[PairedRateDifference]) -> Optional[dict[str, Any]]:
    if diff is None:
        return None
    return {"before": _proportion(diff.before), "after": _proportion(diff.after),
            "difference": _number(diff.difference), "low": _number(diff.low), "high": _number(diff.high),
            "p": _number(diff.p), "pairs": diff.pairs}


def _mean(mean: MeanCI) -> dict[str, Any]:
    return {"mean": _number(mean.mean), "low": _number(mean.low), "high": _number(mean.high), "n": mean.n}


def _exploit(exploit: Optional[ExploitRate]) -> Optional[dict[str, Any]]:
    if exploit is None:
        return None
    return {**_proportion(exploit.rate), "low": _number(exploit.low), "high": _number(exploit.high),
            "pairs": exploit.pairs}


def _habit_split(name: str, rows: list[Row]) -> dict[str, Any]:
    """fold_to_bet_rate's preflop and postflop parts; nothing for the other habits."""
    if name != "fold_to_bet_rate":
        return {}
    return {"fold_to_bet_preflop": _proportion(fold_to_bet_preflop(rows)),
            "fold_to_bet_postflop": _proportion(fold_to_bet_postflop(rows))}


def run_stack(run: Run) -> dict[str, Any]:
    """Where the run played: every host and GPU list (top level and each session, in
    order of first appearance) and the Ollama version; None for a GPU list never recorded."""
    sources = [run.metadata] + list(run.metadata.get("sessions") or [])
    hosts = list(dict.fromkeys(s["hostname"] for s in sources if s.get("hostname")))
    gpus = [list(g) for g in dict.fromkeys(tuple(s["gpus"]) for s in sources if s.get("gpus"))]
    return {"hosts": hosts, "gpus": gpus, "ollama_version": run.metadata.get("ollama_version")}


def summarize_run(run: Run, first_hands: int = FIRST_HANDS, last_hands: int = LAST_HANDS) -> dict[str, Any]:
    """Every metric for one run, as plain JSON-ready values."""
    bot = run.metadata.get("bot", "")
    n_hands = max((row["hand_number"] for row in run.hands), default=-1) + 1
    first, last = trend_windows(n_hands, first_hands, last_hands)
    bb = bb_per_100(run.hands)
    profile = player_profile(run.decisions, run.hands)
    quality = output_quality(run.decisions)
    checked = self_check_summary(run.decisions)
    return {
        "metrics_version": METRICS_VERSION,
        "run": run.name,
        "run_id": run.run_id,
        "model": run.metadata.get("model"),
        "setup": run.metadata.get("setup"),
        "bot": bot,
        **run_stack(run),
        "hands": len(run.hands),
        "pairs": len(bb.pair_bb100),
        "habits": {name: {**_proportion(habit.rate), "target": habit.target, **_habit_split(name, run.decisions)}
                   for name, habit in habit_metrics(run.decisions, bot).items()},
        "trend": {"first_hands": first, "last_hands": last,
                  "habits": {name: _difference(diff) for name, diff in
                             habit_trends(run.decisions, bot, n_hands, first_hands, last_hands).items()}},
        "exploit": _exploit(exploit_rate_ci(run.decisions, bot)),
        "bb_per_100": {**_mean(bb.mean), "pairs": len(bb.pair_bb100), "incomplete_pairs": bb.incomplete_pairs},
        "profile": {"vpip": _proportion(profile.vpip), "pfr": _proportion(profile.pfr),
                    "af": _number(profile.af), "af_bets_raises": profile.postflop_bets_raises,
                    "af_calls": profile.postflop_calls, "wtsd": _proportion(profile.wtsd)},
        "fallback": _proportion(quality.fallback),
        "parse_status": quality.parse_status,
        "prompt_tokens_mean": _number(mean_prompt_tokens(run.decisions)),
        "seconds_per_decision": _number(mean_seconds_per_decision(run.decisions)),
        "self_check": None if checked is None else {
            "flips": _proportion(checked.flips), "first_pass_fallback": _proportion(checked.first_pass_fallback),
            "final_fallback": _proportion(checked.final_fallback)},
    }


def summarize_comparison(comparison: RunComparison) -> dict[str, Any]:
    """A paired comparison as plain JSON-ready values (B - A)."""
    return {
        "metrics_version": METRICS_VERSION,
        "a": comparison.a,
        "b": comparison.b,
        "bot": comparison.bot,
        "setups": list(comparison.setups),
        "model": comparison.model,
        "model_digest": comparison.model_digest,
        "pairs": len(comparison.pair_differences),
        "unmatched_pairs": comparison.unmatched_pairs,
        "bb_per_100_difference": _mean(comparison.difference),
        "bootstrap_low": _number(comparison.bootstrap_low),
        "bootstrap_high": _number(comparison.bootstrap_high),
        "bootstrap_p": _number(comparison.bootstrap_p),
        "exploit": None if comparison.exploit is None else {**_paired(comparison.exploit), "primary": True},
        "habits_correction": "uncorrected",
        "habits": {name: _paired(diff) for name, diff in comparison.habits.items()},
        "pair_differences": {str(pair): value for pair, value in comparison.pair_differences.items()},
    }


# The family Holm corrects over: every bot with an exploit rate (the control has none).
LEAK_BOTS = frozenset({"calling_station", "maniac", "rock"})


def holm_table(comparisons: list[dict[str, Any]], partial: bool = False) -> dict[str, Any]:
    """Holm-adjust the primary test (the exploit difference's p) across bots, from
    summarize_comparison outputs of one family (e.g. memory - plain, one per leak bot).
    ValueError unless every comparison has this METRICS_VERSION, the same model, model
    digest and two setups, an exploit difference (not the control), and a bot of its own,
    and unless the bots are exactly LEAK_BOTS. partial=True allows a subset; the table then
    says it is partial (m = the number of bots given, an under-correction)."""
    versions = {c.get("metrics_version") for c in comparisons}
    if versions != {METRICS_VERSION}:
        raise ValueError(f"every comparison must be from {METRICS_VERSION} (got {sorted(map(str, versions))}); "
                         "re-run --compare")
    if any("model" not in c or "model_digest" not in c for c in comparisons):
        raise ValueError("a comparison.json does not record its model and model digest; re-run --compare")
    for key, label in (("model", "models"), ("model_digest", "model digests")):
        values = {c[key] for c in comparisons if c[key] is not None}
        if len(values) > 1:
            raise ValueError(f"the comparisons are of different {label} ({', '.join(sorted(values))}); "
                             "Holm is per model and family")
    setups = {tuple(c["setups"]) for c in comparisons}
    if len(setups) != 1:
        raise ValueError(f"the comparisons are of different setups {sorted(setups)}; Holm is per family")
    bots = [c["bot"] for c in comparisons]
    repeated = sorted({bot for bot in bots if bots.count(bot) > 1})
    if repeated:
        raise ValueError(f"more than one comparison against {', '.join(repeated)}")
    missing = [c["bot"] for c in comparisons if c.get("exploit") is None or c["exploit"]["p"] is None]
    if missing:
        raise ValueError(f"no exploit rate p-value for {', '.join(missing)} (the control has no exploit rate)")
    absent = sorted(LEAK_BOTS - set(bots))
    if absent and not partial:
        raise ValueError(f"no comparison for {', '.join(absent)}; Holm corrects over all {len(LEAK_BOTS)} leak "
                         "bots (pass --partial to correct over only the bots given)")
    adjusted = holm_adjust([c["exploit"]["p"] for c in comparisons])
    return {
        "metrics_version": METRICS_VERSION,
        "setups": list(setups.pop()),
        "test": "exploit rate difference (B - A), seed-pair bootstrap; Holm across the bots listed",
        "partial": bool(absent),
        "m": len(comparisons),
        "rows": [{"bot": c["bot"], "a": c["a"], "b": c["b"], **{k: v for k, v in c["exploit"].items() if k != "primary"},
                  "p_holm": p_holm} for c, p_holm in zip(comparisons, adjusted)],
    }
