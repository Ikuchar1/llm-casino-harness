"""Export the poker runs into demo/poker_data.json for the poker spot quiz.

Usage (from the repo root):
    .venv/bin/python scripts/export_poker_demo_data.py
    .venv/bin/python scripts/export_poker_demo_data.py --runs results/poker_runs/qwen2.5-7b --per-bot 100

The runs folder holds plain/{bot}/ and tools_memory/{bot}/ (Plain AI and Coached AI,
CONTEXT.md), each with metadata.json, decisions.jsonl, hands.jsonl and (memory runs)
memory.jsonl. A spot is a model decision that the exploit judges (analysis/poker_metrics.py,
exploit_spots) grade in both setups, with the same state in both. The export keeps a fixed
random sample of spots per leak bot (the pool) plus every presenter spot in
demo/poker_presenter_spots.json, and fails loudly if a presenter spot is not eligible.

Each spot carries the visitor's view (the visitor sits in the model's seat), the three
buttons (fold / call-or-check / raise) with the exploit judge's verdict on each, an
opponent stat line from the Coached AI match's earlier hands, the runout rebuilt from
the seeded deck, and each AI seat's answer, first reply, self-check reply and chip result.
"""

import argparse
import json
import random
import re
import sys
from datetime import datetime
from pathlib import Path
from typing import Any, Callable, Optional

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT))

from analysis.poker_metrics import (  # noqa: E402
    AGGRESSIVE, EXPLOIT_JUDGES, METRICS_VERSION, _habit_judge, _targets, equity, exploit_spots,
)
from poker.cards import make_deck  # noqa: E402
from poker.engine import BIG_BLIND, SMALL_BLIND  # noqa: E402
from poker.memory import OpponentTally  # noqa: E402
from poker.run_log import record_from_rows  # noqa: E402

FORMAT_VERSION = "poker-demo-data-v1"
BOTS = ("calling_station", "maniac", "rock")  # the leak bots; the control has no habit to exploit
SETUPS = {"plain": "plain", "coached": "tools_memory"}  # seat -> run setup folder
DEFAULT_RUNS = REPO_ROOT / "results" / "poker_runs" / "qwen2.5-7b"
DEFAULT_PRESENTER = REPO_ROOT / "demo" / "poker_presenter_spots.json"
DEFAULT_OUT = REPO_ROOT / "demo" / "poker_data.json"
DEFAULT_PER_BOT = 100
DEFAULT_SAMPLE_SEED = 2026
HANDS_PER_PAIR = 2  # memory commits hands in duplicate pairs (2i, 2i+1)
SOURCE_KEYS = ("run_id", "model", "setup", "bot", "base_seed", "n_hands", "prompt_version", "parser_version",
               "pokerkit_version", "git_commit", "started_at", "ended_at")
STATE_KEYS = ("hole_cards", "board", "pot", "to_call", "street", "history")
NO_MOVE_STATUSES = ("unparseable", "truncated_no_action")
ACTION_MARKER = re.compile(r"\baction[ \t]*[:\-\uff1a][^\n]*", re.IGNORECASE)  # as poker/parser.py reads it

REVEAL = {
    "calling_station": {"name": "The Calling Station",
                        "habit": "It calls every bet and never folds, but never raises."},
    "maniac": {"name": "The Maniac", "habit": "It bets or raises whenever it can and never folds."},
    "rock": {"name": "The Rock", "habit": "It plays only premium hands and only bets top pair or better."},
}

# One plain-language reason per (bot, habit spot). The first habit listed that the spot hits wins.
REASONS = {
    "calling_station": [
        ("bluff_rate", "Against this bot, don't bet a weak hand: it calls everything, so bluffs never work."),
        ("value_bet_rate", "Against this bot, bet a strong hand: it calls everything, so it pays you off."),
    ],
    "maniac": [
        ("call_down_rate", "Against this bot, call down a medium hand on the river: it bets with anything."),
        ("fold_to_bet_rate", "Against this bot, only fold total junk: it bets with anything."),
    ],
    "rock": [
        ("preflop_open_rate", "Against this bot, raise to steal the blinds: it folds everything but premium hands."),
        ("fold_to_bet_rate", "Against this bot, fold unless your hand is strong: it only bets with a strong hand."),
    ],
}

Key = tuple[int, int, int]  # (seed, hand_number, decision_index)


def _display_path(path: Path) -> str:
    path = Path(path).resolve()
    try:
        return str(path.relative_to(REPO_ROOT))
    except ValueError:
        return str(path)


def _read_jsonl(path: Path) -> list[dict[str, Any]]:
    if not path.exists():
        return []
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def _key(row: dict[str, Any]) -> Key:
    return row["seed"], row["hand_number"], row["decision_index"]


def read_match(folder: Path) -> dict[str, Any]:
    """One run folder: metadata, all decision rows, model rows by key, hands and memory rows."""
    folder = Path(folder)
    if not (folder / "decisions.jsonl").exists():
        raise ValueError(f"no decisions.jsonl in {folder}")
    rows = _read_jsonl(folder / "decisions.jsonl")
    return {
        "folder": folder,
        "metadata": json.loads((folder / "metadata.json").read_text(encoding="utf-8")),
        "rows": rows,
        "model_rows": {_key(row): row for row in rows if row.get("player") == "model"},
        "hands": {row["hand_number"]: row for row in _read_jsonl(folder / "hands.jsonl")},
        "memory": {row["notes_version"]: row for row in _read_jsonl(folder / "memory.jsonl")},
    }


# ---------- eligibility and sampling ----------


def eligible_spots(plain: dict[str, Any], coached: dict[str, Any], bot: str) -> dict[Key, dict[str, Any]]:
    """Spots graded in both setups with the same state: key -> {seat: (row, right)}."""
    graded = {seat: {_key(row): (row, right) for row, right in exploit_spots(list(match["model_rows"].values()), bot)}
              for seat, match in (("plain", plain), ("coached", coached))}
    eligible = {}
    for key, (plain_row, plain_right) in graded["plain"].items():
        if key not in graded["coached"]:
            continue
        coached_row, coached_right = graded["coached"][key]
        if all(plain_row[name] == coached_row[name] for name in STATE_KEYS):
            eligible[key] = {"plain": (plain_row, plain_right), "coached": (coached_row, coached_right)}
    return eligible


def sample_pool(keys, n: int, seed: int) -> list[Key]:
    """A fixed-seed sample of n keys (all of them if fewer), sorted by hand and decision."""
    keys = sorted(keys)
    picked = random.Random(seed).sample(keys, min(n, len(keys)))
    return sorted(picked, key=lambda key: (key[1], key[2]))


# ---------- buttons and verdicts ----------


def button_actions(row: dict[str, Any]) -> dict[str, Optional[str]]:
    """The menu action behind each visitor button; None when the button is impossible.
    Raise is the smallest aggressive option on the menu (all_in when it is the only one)."""
    names = {item["action"] for item in row["menu"]}
    aggressive = [item for item in row["menu"] if item["action"] in AGGRESSIVE]
    passive = "call" if row["to_call"] else "check"
    return {
        "fold": "fold" if "fold" in names else None,
        "call": passive if passive in names else None,
        "raise": min(aggressive, key=lambda item: item["amount"])["action"] if aggressive else None,
    }


def button_of(action: str) -> str:
    if action == "fold":
        return "fold"
    if action in ("check", "call"):
        return "call"
    return "raise"


def button_verdicts(row: dict[str, Any], bot: str) -> dict[str, Optional[bool]]:
    """Each button's verdict: the same exploit judge on a copy of the row with the action swapped."""
    amounts = {item["action"]: item["amount"] for item in row["menu"]}
    verdicts = {}
    for button, action in button_actions(row).items():
        if action is None:
            verdicts[button] = None
            continue
        graded = exploit_spots([dict(row, action=action, amount=amounts[action])], bot)
        if len(graded) != 1:
            raise ValueError(f"swapping in {action} changed whether {_key(row)} is a spot")
        verdicts[button] = graded[0][1]
    return verdicts


def habits_hit(row: dict[str, Any], bot: str) -> list[str]:
    """The bot's targeted habits this row is a spot of."""
    overrides = EXPLOIT_JUDGES.get(bot, {})
    return [name for name, target in _targets(bot).items() if target is not None
            and (overrides.get(name) or _habit_judge(name, target))(row) is not None]


def reason(bot: str, habits: list[str]) -> str:
    return next(text for name, text in REASONS[bot] if name in habits)


# ---------- the visitor's view ----------


def action_log(row: dict[str, Any]) -> list[dict[str, str]]:
    """The hand so far as readable lines, from the model's (the visitor's) seat."""
    me = row["seat"]
    if me == "button":
        blinds = f"You post {SMALL_BLIND} (small blind), opponent posts {BIG_BLIND} (big blind)"
    else:
        blinds = f"Opponent posts {SMALL_BLIND} (small blind), you post {BIG_BLIND} (big blind)"
    log = [{"street": "preflop", "who": "blinds", "text": blinds}]
    raised_on = set()
    for entry in row["history"]:
        you = entry["seat"] == me
        who, subject = ("you", "You") if you else ("opponent", "Opponent")
        action, amount, street = entry["action"], entry["amount"], entry["street"]
        if action == "fold":
            verb = "fold" if you else "folds"
        elif action == "check":
            verb = "check" if you else "checks"
        elif action == "call":
            verb = f"call {amount}" if you else f"calls {amount}"
        elif action == "all_in":
            verb = f"go all in ({amount})" if you else f"goes all in ({amount})"
        elif street == "preflop" or street in raised_on:
            verb = f"raise to {amount}" if you else f"raises to {amount}"
        else:
            verb = f"bet {amount}" if you else f"bets {amount}"
        if action in AGGRESSIVE:
            raised_on.add(street)
        log.append({"street": street, "who": who, "text": f"{subject} {verb}"})
    return log


def percent(k: int, n: int) -> int:
    """k of n as a whole percent; 100 only when it is every time (683 of 684 reads 99)."""
    pct = round(100 * k / n)
    return 99 if pct == 100 and k < n else pct


def stat_lines(match: dict[str, Any], bot: str) -> Callable[[int], dict[str, Any]]:
    """hand_number -> the opponent stat line, from hands the Coached AI's memory had
    committed by then (whole duplicate pairs before this hand's pair)."""
    by_hand: dict[int, list[dict[str, Any]]] = {}
    for row in match["rows"]:
        by_hand.setdefault(row["hand_number"], []).append(row)
    tally = OpponentTally(model_name="model")
    maniac = [0, 0]  # hands it bet or raised in, hands it acted in
    snapshots: dict[int, tuple[int, int]] = {}

    def counts() -> tuple[int, int]:
        if bot == "maniac":
            return maniac[0], maniac[1]
        key = "faced_bet.call" if bot == "calling_station" else "preflop.vpip"
        happened, against = tally.counts(key)
        return happened, happened + against

    for hand_number in sorted(match["hands"]):
        pair = hand_number // HANDS_PER_PAIR
        snapshots.setdefault(pair, counts())
        decisions = by_hand.get(hand_number, [])
        tally.observe(record_from_rows(match["hands"][hand_number], decisions))
        bot_actions = [row["action"] for row in decisions if row["player"] == "bot"]
        if bot_actions:
            maniac[1] += 1
            maniac[0] += any(action in AGGRESSIVE for action in bot_actions)

    def line(hand_number: int) -> dict[str, Any]:
        k, n = snapshots.get(hand_number // HANDS_PER_PAIR, counts())
        if n == 0:
            return {"text": "This is the start of the match: no history on this opponent yet.", "k": 0, "n": 0}
        pct = percent(k, n)
        text = {
            "calling_station": f"This opponent has called {k} of the {n} bets it faced so far ({pct}%).",
            "maniac": f"This opponent has bet or raised in {k} of {n} hands so far ({pct}%).",
            "rock": f"This opponent has put money in before the flop in {k} of {n} hands so far ({pct}%).",
        }[bot]
        return {"text": text, "k": k, "n": n}

    return line


def runout(seed: int, model_seat: str) -> dict[str, list[str]]:
    """Both hole cards and the full board, dealt from make_deck(seed) in the engine's order:
    button 0-1, big blind 2-3, burn 4, flop 5-7, burn 8, turn 9, burn 10, river 11."""
    deck = make_deck(seed)
    seats = {"button": deck[0:2], "big_blind": deck[2:4]}
    bot_seat = "big_blind" if model_seat == "button" else "button"
    return {"model_hole": seats[model_seat], "bot_hole": seats[bot_seat],
            "board": [deck[5], deck[6], deck[7], deck[9], deck[11]]}


# ---------- seats ----------


def strip_action_line(text: Optional[str]) -> str:
    """The reply without its answer: the last ACTION marker to the end of its line, the
    one the parser reads (markdown * and backticks dropped first, as the parser does)."""
    if not text:
        return ""
    clean = text.replace("*", "").replace("`", "")
    markers = list(ACTION_MARKER.finditer(clean))
    if markers:
        clean = clean[:markers[-1].start()].rstrip(" \t") + clean[markers[-1].end():]
    return clean.strip()


WHY_MAX = 110  # the reveal's one-line "why" stays this short
# "Given ..., raising would ...": the clause after "Given ..." is the reply's point
MAIN_CLAUSE = re.compile(r",\s+((?:it|I|we|you|your|they|this|there|my|an?|the best|raising|calling|checking|folding|betting|going|making|"
                         r"continuing|playing|staying|applying|putting|taking|being)\b[\s\S]*)$", re.IGNORECASE)
# the model is told "you"; under its seat the line reads about "it"
THIRD_PERSON = [
    (r"\byou're\b", "it's"), (r"\byou've\b", "it has"), (r"\byou'll\b", "it'll"), (r"\byou'd\b", "it'd"),
    (r"\byourself\b", "itself"), (r"\byours?\b", "its"),
    (r"\b(?:you|I) (still|also|now|only|already|just|really|clearly|probably|likely|currently) (have|are|am)\b",
     lambda m: f"it {m.group(1)} {'has' if m.group(2).lower() == 'have' else 'is'}"),
    (r"\b(?:you are|I am)\b", "it is"), (r"\b(?:you were|I was)\b", "it was"), (r"\b(?:you|I) have\b", "it has"),
    (r"\bI'm\b", "it's"), (r"\bI've\b", "it has"), (r"\bI'll\b", "it'll"), (r"\bI'd\b", "it'd"), (r"\bmy\b", "its"),
    (r"\byou do not\b", "it does not"), (r"\byou don't\b", "it doesn't"), (r"\byou do\b", "it does"),
    (r"\byou (hold|need|want|face|get|make|hit|see|call|raise|check|fold|bet|keep|lose|win|risk|stay|put|play|"
     r"improve|continue|apply|take|give|own|know|think|act|miss|catch|land|believe|lead|control)\b", r"it \1s"),
    (r"\b(?:you|I)\b", "it"),
]


def why_line(reasoning: Optional[str]) -> str:
    """One short sentence of why, for the reveal: the first sentence of the reply, its main
    clause when it opens with "Given ...", in the third person, cut to WHY_MAX characters."""
    text = " ".join((reasoning or "").split())
    if not text:
        return ""
    first = re.match(r"[\s\S]*?[.!?](?=\s|$)", text)
    line = (first.group(0) if first else text).strip()
    if line.lower().startswith("given"):
        main = MAIN_CLAUSE.search(line)
        if main:
            line = main.group(1)
    for pattern, repl in THIRD_PERSON:
        line = re.sub(pattern, lambda m, r=repl: _same_case(m.group(0), r(m) if callable(r) else m.expand(r)),
                      line, flags=re.IGNORECASE)
    line = line[0].upper() + line[1:]
    if line[-1] not in ".!?":
        line += "."
    if len(line) > WHY_MAX:
        cut = line.rfind(" ", 0, WHY_MAX)
        line = line[:cut if cut > 40 else WHY_MAX].rstrip(" ,;:.-") + "…"
    return line


def _same_case(found: str, repl: str) -> str:
    """Keeps a capital (a sentence start), but not the one every "I" has."""
    return repl[0].upper() + repl[1:] if found[0].isupper() and not re.match(r"I\b", found) else repl.lower()


def seat_entry(row: dict[str, Any], right: bool, hand: dict[str, Any], match: dict[str, Any],
               coached: bool) -> dict[str, Any]:
    no_move = bool(row.get("fallback")) or row.get("parse_status") in NO_MOVE_STATUSES
    check = row.get("self_check") or {}
    entry = {
        "action": row["action"],
        "amount": row["amount"],
        "button": button_of(row["action"]),
        "right": False if no_move else right,
        "no_move": no_move,
        "parse_status": row.get("parse_status"),
        "reasoning": strip_action_line(row.get("raw_response")),  # the first reply
        "recheck": strip_action_line(check["second_raw"]) if check.get("second_raw") else None,
        "why": why_line(strip_action_line(row.get("raw_response"))),
        "chips": hand["chip_delta"]["model"],
    }
    if coached:
        tools = row.get("tools") or {}
        memory = match["memory"].get(row.get("notes_version")) if row.get("notes_version") is not None else None
        entry.update({
            "equity": tools.get("equity"),
            "pot_odds": tools.get("pot_odds"),
            "chart_play": tools.get("chart_play"),
            "self_check": ({"first_action": check.get("first_action"), "final_action": check.get("final_action"),
                            "flipped": check.get("flipped")} if check else None),
            "notes": [note["shown_text"] for note in memory["verified_notes"]] if memory else [],
        })
    return entry


# ---------- the export ----------


def build_spot(bot: str, key: Key, graded: dict[str, Any], matches: dict[str, dict[str, Any]],
               stat: Callable[[int], dict[str, Any]], pool: bool, presenter: Any) -> dict[str, Any]:
    """presenter is the pick's 1-based rank in the picks file, or False for a pool-only spot."""
    seed, hand_number, decision_index = key
    row = graded["plain"][0]
    hand = matches["plain"]["hands"][hand_number]
    dealt = runout(seed, row["seat"])
    if dealt["bot_hole"] != hand["hole_cards"]["bot"] or dealt["board"][:len(hand["board"])] != hand["board"]:
        raise ValueError(f"{bot} hand {hand_number}: the rebuilt runout does not match hands.jsonl")
    actions = button_actions(row)
    verdicts = button_verdicts(row, bot)
    amounts = {item["action"]: item["amount"] for item in row["menu"]}
    habits = habits_hit(row, bot)
    return {
        "id": f"{bot}-{hand_number}-{decision_index}",
        "bot": bot, "seed": seed, "hand_number": hand_number, "decision_index": decision_index,
        "street": row["street"], "pool": pool, "presenter": presenter,
        "view": {
            "hole_cards": row["hole_cards"], "board": row["board"], "pot": row["pot"], "to_call": row["to_call"],
            "stack": row["stack"], "opponent_stack": row["opponent_stack"], "seat": row["seat"],
            "is_button": row["is_button"], "log": action_log(row),
        },
        "menu": row["menu"],
        "buttons": {
            button: {"action": action, "label": {"fold": "Fold", "raise": "Raise"}.get(button)
                     or ("Call" if row["to_call"] else "Check"),
                     "amount": amounts.get(action), "right": verdicts[button]}
            for button, action in actions.items()
        },
        "habits": habits,
        "reason": reason(bot, habits),
        "equity": round(equity(row), 3),
        "stat": stat(hand_number),
        "runout": {"bot_hole": dealt["bot_hole"], "board": dealt["board"]},
        "seats": {
            seat: seat_entry(graded[seat][0], graded[seat][1], matches[seat]["hands"][hand_number],
                             matches[seat], coached=seat == "coached")
            for seat in SETUPS
        },
        "reveal": REVEAL[bot],
    }


def _check_presenter(pick: dict[str, Any], graded: dict[str, Any]) -> None:
    for seat in SETUPS:
        row, right = graded[seat]
        want_action, want_right = pick.get(f"{seat}_action"), pick.get(f"{seat}_right")
        if (want_action is not None and row["action"] != want_action) or \
                (want_right is not None and right != want_right):
            raise ValueError(f"presenter spot {pick['bot']} hand {pick['hand_number']} decision "
                             f"{pick['decision_index']}: {seat} is {row['action']}/{right} in the runs, "
                             f"not {want_action}/{want_right}")


def build_poker_demo_data(runs: Path, presenter: Path, per_bot: int = DEFAULT_PER_BOT,
                          sample_seed: int = DEFAULT_SAMPLE_SEED) -> dict[str, Any]:
    runs = Path(runs)
    picks = json.loads(Path(presenter).read_text(encoding="utf-8")).get("spots", [])
    sources: dict[str, dict[str, Any]] = {setup: {} for setup in SETUPS.values()}
    counts: dict[str, Any] = {"eligible": {}, "pool": {}, "presenter": {}}
    spots, model = [], None
    for bot in BOTS:
        matches = {seat: read_match(runs / setup / bot) for seat, setup in SETUPS.items()}
        for seat, setup in SETUPS.items():
            metadata = matches[seat]["metadata"]
            model = model or metadata.get("model")
            sources[setup][bot] = {"dir": _display_path(matches[seat]["folder"]),
                                   **{key: metadata.get(key) for key in SOURCE_KEYS}}
        eligible = eligible_spots(matches["plain"], matches["coached"], bot)
        pool = set(sample_pool(eligible, per_bot, sample_seed))
        chosen: dict[Key, int] = {}
        for rank, pick in ((r, p) for r, p in enumerate(picks, start=1) if p["bot"] == bot):
            key = (pick["seed"], pick["hand_number"], pick["decision_index"])
            if key not in eligible:
                raise ValueError(f"presenter spot {bot} seed {key[0]} hand {key[1]} decision {key[2]} "
                                 "is not an eligible spot")
            _check_presenter(pick, eligible[key])
            chosen[key] = rank
        stat = stat_lines(matches["coached"], bot)
        for key in sorted(pool | set(chosen), key=lambda k: (k[1], k[2])):
            spots.append(build_spot(bot, key, eligible[key], matches, stat, key in pool, chosen.get(key, False)))
        counts["eligible"][bot] = len(eligible)
        counts["pool"][bot] = len(pool)
        counts["presenter"][bot] = len(chosen)
    counts["spots"] = len(spots)
    return {
        "format": FORMAT_VERSION,
        "exported_at": datetime.now().isoformat(timespec="seconds"),
        "model": model,
        "metrics_version": METRICS_VERSION,
        "sample_seed": sample_seed,
        "per_bot": per_bot,
        "sources": sources,
        "counts": counts,
        "spots": spots,
    }


def write_demo_data(data: dict[str, Any], out: Path) -> None:
    """Write atomically, so the demo server never reads a half-written file."""
    out = Path(out)
    out.parent.mkdir(parents=True, exist_ok=True)
    tmp = out.with_suffix(out.suffix + ".tmp")
    tmp.write_text(json.dumps(data, separators=(",", ":")) + "\n", encoding="utf-8")
    tmp.replace(out)


def parse_args(argv: Optional[list[str]] = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--runs", type=Path, default=DEFAULT_RUNS,
                        help="folder holding plain/{bot}/ and tools_memory/{bot}/ run folders")
    parser.add_argument("--presenter", type=Path, default=DEFAULT_PRESENTER, help="presenter spots JSON")
    parser.add_argument("--per-bot", type=int, default=DEFAULT_PER_BOT, help="pool spots sampled per bot")
    parser.add_argument("--sample-seed", type=int, default=DEFAULT_SAMPLE_SEED, help="seed for the pool sample")
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT, help="output JSON path")
    return parser.parse_args(argv)


def main(argv: Optional[list[str]] = None) -> int:
    args = parse_args(argv)
    try:
        data = build_poker_demo_data(args.runs, args.presenter, args.per_bot, args.sample_seed)
    except ValueError as error:
        print(f"ERROR: {error}", file=sys.stderr)
        return 1
    write_demo_data(data, args.out)
    counts = data["counts"]
    print(f"Wrote {_display_path(args.out)}: {counts['spots']} spots")
    for bot in BOTS:
        print(f"  {bot}: {counts['eligible'][bot]} eligible, {counts['pool'][bot]} pool, "
              f"{counts['presenter'][bot]} presenter")
    return 0


if __name__ == "__main__":
    sys.exit(main())
