"""The full-table showcase demo: a short 5-handed no-limit Hold'em table (docs/poker-plan.md,
decision 10). Stretch goal only, not part of the study: no stats are claimed from it.

The model sits with all four leak bots. Every hand starts from fresh 100bb stacks, the
button moves one seat to the left each hand, and every deck is seeded. There is no
duplicate dealing (decision 10 says why).

Seats and positions. The five seats are fixed ("Seat 1" .. "Seat 5"); positions rotate
with the button. PokerKit numbers players from the small blind: index 0 is SB, then BB,
UTG, CO and BTN (POSITIONS). Cards come from our own seeded deck in this order: two hole
cards for each position in POSITIONS order, burn, flop (3), burn, turn, burn, river.

Reuse of the heads-up engine (poker/engine.py, unchanged). The menu (fold, check or
call, the pot-size raises, all-in, plus the bot-only sizes) is the engine's own menu
builder, which already works on any PokerKit state; the fallback rule is the engine's
too. Each decision is also given as a poker.engine.DecisionState so the leak bots run
unchanged; see BotAtTable for how they were adapted to multiway play.
"""

import dataclasses
import json
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable, Optional, Protocol

from pokerkit import NoLimitTexasHoldem

from agent.ollama_client import ChatClient
from poker.bots import make_bot
from poker.cards import make_deck
from poker.parser import parse_choice
from poker.prompt import FORMAT_INSTRUCTION, menu_lines
from poker.runner import match_seeds
from poker.engine import (
    _AUTOMATIONS, _fallback_item, _menu, ALL_IN, BIG_BLIND, CALL, CHECK, FOLD, SMALL_BLIND, STARTING_STACK, STREETS,
    Action, DecisionRecord, DecisionState, HandRecord,
)
from poker.memory import OpponentTally, evidence, status_for

SEATS = ("Seat 1", "Seat 2", "Seat 3", "Seat 4", "Seat 5")
# PokerKit's player order for five players: index 0 posts the small blind, index 4 is the button.
POSITIONS = ("SB", "BB", "UTG", "CO", "BTN")


@dataclass(frozen=True)
class TablePlayerInfo:
    """One seat as everyone at the table sees it at a decision."""

    seat: str
    position: str
    stack: int
    folded: bool


@dataclass(frozen=True)
class TableView:
    """What one player sees at one decision: its DecisionState plus the whole table.

    In `decision`, Action.seat and DecisionState.seat are positions ("UTG", "BTN"), and
    opponent_stack is the largest stack among the other players still in the hand.
    """

    seat: str
    position: str
    decision: DecisionState
    players: tuple[TablePlayerInfo, ...]  # in POSITIONS order (SB first)
    seat_of: tuple[tuple[str, str], ...]  # (position, seat) for this hand

    def seat_at(self, position: str) -> str:
        return dict(self.seat_of)[position]


class TablePlayer(Protocol):
    def decide(self, view: TableView) -> Optional[str]: ...


class BotAtTable:
    """A heads-up leak bot (poker.bots) seated at the table, with its rules unchanged.

    The least invasive multiway adaptation: the bot gets the decision's DecisionState and
    decides exactly as it does heads-up. So the calling station still never folds or
    raises; the maniac still bets or min-raises until the street has seen 3 bets and
    raises from anyone (its cap counts every player's raises); the rock still plays only
    TT+/AQ+ preflop and top pair or better after the flop, whatever the number of
    opponents. The control bot's equity is still against one random hand, so it plays a
    little loose multiway, and its pot odds use the whole pot. No bot looks at who else
    is in the hand.
    """

    bot_sizing = True

    def __init__(self, bot):
        self.bot = bot
        self.name = bot.name

    def decide(self, view: TableView) -> Optional[str]:
        return self.bot.decide(view.decision)


# The demo seating after the model in Seat 1.
BOT_ORDER = ("calling_station", "maniac", "rock", "control")


# ---------- The model at the table ----------
#
# Bot names are hidden from the model: opponents are named only by seat ("Seat 3"),
# which stays with the player all session while the positions rotate. A name like
# "calling_station" would hand the model the habit for free, so the demo could not show
# habit-reading; with seats only, whatever the model picks up comes from the actions it
# saw (and, with --memory, from the harness's per-seat tallies). The transcript shows the
# real names to the audience.

_POSITION_WORDS = {
    "SB": "small blind: you act first after the flop",
    "BB": "big blind: you act last before the flop",
    "UTG": "first to act before the flop",
    "CO": "you act after UTG and before the button",
    "BTN": "the button: you act last after the flop",
}
_RANK_WORDS = {
    "2": "two", "3": "three", "4": "four", "5": "five", "6": "six", "7": "seven", "8": "eight",
    "9": "nine", "T": "ten", "J": "jack", "Q": "queen", "K": "king", "A": "ace",
}
_SUIT_WORDS = {"c": "clubs", "d": "diamonds", "h": "hearts", "s": "spades"}


def build_table_system_prompt() -> str:
    """The game, the 5-handed rules in plain words, and the heads-up prompt's reply format."""
    return "\n".join([
        "You are playing 5-handed no-limit Texas Hold'em against four opponents.",
        "",
        "Rules:",
        f"- Blinds are {SMALL_BLIND}/{BIG_BLIND}: the player left of the button posts the small blind of "
        f"{SMALL_BLIND} chip, the next player the big blind of {BIG_BLIND} chips.",
        f"- Everyone starts every hand with 100 big blinds ({STARTING_STACK} chips). Stacks are reset each "
        "hand, so every hand is scored on its own.",
        "- The button moves one seat each hand. Positions in order of action before the flop: UTG, CO, "
        "BTN (button), SB, BB. After the flop the SB acts first and the button last.",
        "- Opponents are named by their seat (Seat 1 to Seat 5); a seat keeps the same player all session.",
        "- You get two hole cards; five board cards are dealt (flop 3, turn 1, river 1). The best "
        "five-card hand from your two cards and the board wins at showdown.",
        "- Cards are written rank then suit: A K Q J T(=10) 9-2, and c d h s for clubs, diamonds, hearts, spades.",
        "- \"Raise to X\" (or \"bet X\") means your total bet on this street becomes X chips.",
        "",
        FORMAT_INSTRUCTION,
    ])


def build_table_prompt(view: TableView, notes: Optional[str] = None) -> str:
    """The decision prompt for one table decision: the current hand only, plus optional per-seat notes."""
    state = view.decision
    board = f"{' '.join(state.board)} ({_card_words(state.board)})" if state.board else "none yet"
    opponents = [player for player in view.players if player.seat != view.seat]
    still_in = sum(not player.folded for player in opponents)
    lines = [
        f"You are {view.seat}, in the {view.position} position ({_POSITION_WORDS[view.position]}).",
        f"Your hole cards: {' '.join(state.hole_cards)} ({_card_words(state.hole_cards)})",
        f"Board: {board}",
        f"Street: {state.street}",
        f"Pot: {state.pot} chips",
        f"Your stack: {state.stack} chips",
        f"To call: {state.to_call} chips",
        f"Players still in the hand: {still_in + 1} (you and {still_in} opponent{'' if still_in == 1 else 's'})",
        "",
        "Opponents (in order from the small blind):",
        *(f"- {p.seat} ({p.position}): {p.stack} chips, {'folded' if p.folded else 'in the hand'}" for p in opponents),
        "",
        "Actions this hand:",
        *table_history_lines(view),
        "",
    ]
    prompt = "\n".join(lines) + "\n"
    if notes:
        prompt += f"{TABLE_NOTES_HEADER}\n{notes}\n\n"
    return prompt + "\n".join(["Legal actions:", *menu_lines(state)])


TABLE_NOTES_HEADER = "Your notes on each opponent from earlier hands (counted by the harness from what you saw):"


def table_history_lines(view: TableView) -> list[str]:
    """The blinds, then one line per street so far, with "you" and seat names."""
    state = view.decision

    def who(position: str) -> str:
        return "you" if position == view.position else view.seat_at(position)

    lines = [f"Blinds posted: {who('SB')} {SMALL_BLIND} (small blind), {who('BB')} {BIG_BLIND} (big blind)."]
    for street in STREETS[: STREETS.index(state.street) + 1]:
        actions = [action for action in state.history if action.street == street]
        if not actions:
            lines.append(f"{street.capitalize()}: no actions yet.")
            continue
        words = []
        bet_made = street == "preflop"  # the big blind counts as the bet preflop
        for action in actions:
            words.append(f"{who(action.seat)} {_action_words(action, action.seat == view.position, bet_made)}")
            bet_made = bet_made or action.action not in (FOLD, CHECK, CALL)
        lines.append(f"{street.capitalize()}: {'; '.join(words)}.")
    return lines


def _action_words(action: Action, is_you: bool, bet_made: bool) -> str:
    """e.g. "raise to 6" / "raises to 6", "bet 6" / "bets 6", "call 4" / "calls 4"."""
    if action.action in (FOLD, CHECK, CALL):
        verb, amount = action.action, (f" {action.amount}" if action.action == CALL else "")
    else:
        verb, amount = ("raise", f" to {action.amount}") if bet_made else ("bet", f" {action.amount}")
    return (verb if is_you else verb + "s") + amount


def _card_words(cards) -> str:
    return ", ".join(f"{_RANK_WORDS[card[0]]} of {_SUIT_WORDS[card[1]]}" for card in cards)


_ACTION_MARKER = re.compile(r"^\s*[*`]*\s*action[ \t]*[:\-：]", re.IGNORECASE)


def reasoning_line(reply: str) -> str:
    """The reply without its ACTION line(s) or markdown, on one line: the slide's reasoning quote."""
    kept = [line for line in reply.splitlines() if not _ACTION_MARKER.match(line)]
    return " ".join(" ".join(kept).replace("*", "").replace("`", "").split())


@dataclass
class TableDecisionDetail:
    """What the model's side of one table decision looked like."""

    seat: str
    user_prompt: str
    raw_response: str
    reasoning: str
    parsed_action: Optional[str]
    parse_status: str
    mapping: Optional[str]
    done_reason: Optional[str]
    eval_count: Optional[int]
    latency_s: float


class TableLLMPlayer:
    """The model's seat: one chat call per decision, parsed with the heads-up parser (poker.parser).

    Plain setup only (no tools, no self-check); `memory` turns on the per-seat notes,
    which the session sets in `notes` before each hand.
    """

    def __init__(self, client: ChatClient, memory: bool = False):
        self.client = client
        self.memory = memory
        self.system_prompt = build_table_system_prompt()
        self.notes: Optional[str] = None
        self.last_state: Optional[DecisionState] = None
        self._details: list[TableDecisionDetail] = []

    def decide(self, view: TableView) -> Optional[str]:
        state = view.decision
        self.last_state = state
        user_prompt = build_table_prompt(view, notes=self.notes if self.memory else None)
        reply = self.client.chat(self.system_prompt, user_prompt)
        result = parse_choice(reply.content, state.menu, reply.done_reason, state.street_total_faced)
        self._details.append(TableDecisionDetail(
            seat=view.seat, user_prompt=user_prompt, raw_response=reply.content,
            reasoning=reasoning_line(reply.content), parsed_action=result.action, parse_status=result.status,
            mapping=result.mapping, done_reason=reply.done_reason, eval_count=reply.eval_count,
            latency_s=reply.latency_s,
        ))
        return result.action if result.action is not None else result.named

    def take_hand_details(self) -> list[TableDecisionDetail]:
        details, self._details = self._details, []
        return details


# ---------- Memory: one tally per opponent seat ----------
#
# The study's memory (poker.memory) is heads-up: one OpponentTally, and notes the model
# rewrites every 5 hands. At the table the demo reuses the tally, one per opponent seat,
# fed a heads-up view of each hand (TableMemory._heads_up_view). It skips the model's
# rewrite (that would be 4 extra calls every 5 hands): the notes shown are harness-written
# only, as in memory-v5, one evidence line per tally key pair with the status the study's
# gate gives it.

# Key pairs the notes show; per pair, the side that happened more often (both lines when tied).
NOTE_PAIRS = (
    ("preflop.vpip", "preflop.no_vpip"),
    ("preflop.raise", "preflop.no_raise"),
    ("faced_bet.fold", "faced_bet.continue"),
    ("checked_to.bet", "checked_to.check"),
)
_NUDGE = (
    "CONFIRMED reads rest on enough opportunities to act on; "
    "TENTATIVE reads should only nudge your play, not override it."
)


class TableMemory:
    """One poker.memory.OpponentTally per opponent seat, and the per-seat notes block."""

    def __init__(self, model_seat: str):
        self.model_seat = model_seat
        self.tallies = {seat: OpponentTally(model_seat) for seat in SEATS if seat != model_seat}

    def observe(self, hand: "TableHand") -> None:
        for seat, tally in self.tallies.items():
            tally.observe(self._heads_up_view(hand, seat))

    def _heads_up_view(self, hand: "TableHand", opponent: str) -> HandRecord:
        """The hand as a heads-up HandRecord between the model and one opponent, for OpponentTally.

        The tally reads only the opponent's decisions (which still face everyone's bets).
        Its "saw a flop" and showdown counts use the board and showdown flag, so the board
        is kept only when this opponent saw the flop, and showdown means this opponent
        was at the showdown (its cards were shown).
        """
        folded_preflop = any(d.player == opponent and d.action == FOLD and d.state.street == "preflop"
                             for d in hand.decisions)
        pair = (self.model_seat, opponent)
        return HandRecord(
            seed=hand.seed, hand_number=hand.hand_number, button=hand.button,
            seats={"button": self.model_seat, "big_blind": opponent},
            hole_cards={seat: hand.hole_cards[seat] for seat in pair},
            board=[] if folded_preflop else list(hand.board),
            actions=list(hand.actions),
            showdown=opponent in hand.shown,
            chip_delta={seat: hand.chip_delta[seat] for seat in pair},
            decisions=[d for d in hand.decisions if d.player in pair],
        )

    def notes_block(self) -> str:
        """Per seat, one harness-written line per key pair with any opportunities; "" before any."""
        lines: list[str] = []
        for seat, tally in self.tallies.items():
            seat_lines = []
            for first, second in NOTE_PAIRS:
                if sum(tally.counts(first)) == 0:  # no opportunities yet
                    continue
                a, b = tally.counts(first)[0], tally.counts(second)[0]
                for key in ([first, second] if a == b else [first if a > b else second]):
                    happened, against = tally.counts(key)
                    seat_lines.append(f"- {evidence(key, happened, against)} — {status_for(key, happened, against)}")
            if seat_lines:
                lines += [f"{seat}:", *seat_lines]
        return "\n".join([*lines, _NUDGE]) if lines else ""


@dataclass
class TableHand:
    """One finished table hand. Every per-player dict is keyed by seat ("Seat 1")."""

    seed: int
    hand_number: int
    button: str  # the seat on the button
    positions: dict[str, str]  # position -> seat
    hole_cards: dict[str, list[str]]
    board: list[str]
    actions: list[Action]  # Action.seat is the position
    showdown: bool  # two or more players were still in at the end
    shown: dict[str, list[str]]  # seat -> hole cards, for the players at the showdown only
    chip_delta: dict[str, int]  # sums to 0
    decisions: list[DecisionRecord]  # DecisionRecord.player is the seat


def play_table_hand(
    seed: int, players: dict[str, TablePlayer], button: str, hand_number: int = 0, deck: Optional[list[str]] = None,
) -> TableHand:
    """Play one 5-handed hand. `players` maps every seat in SEATS to a player; `button` is a seat."""
    if set(players) != set(SEATS) or button not in SEATS:
        raise ValueError("need a player in every seat and a seat on the button")
    start = (SEATS.index(button) + 1) % len(SEATS)  # the small blind sits left of the button
    seat_of = {position: SEATS[(start + index) % len(SEATS)] for index, position in enumerate(POSITIONS)}
    cards = iter(deck if deck is not None else make_deck(seed))
    state = NoLimitTexasHoldem.create_state(
        _AUTOMATIONS, True, 0, (SMALL_BLIND, BIG_BLIND), BIG_BLIND, STARTING_STACK, len(POSITIONS)
    )
    hole = {position: [next(cards), next(cards)] for position in POSITIONS}
    for position in POSITIONS:
        state.deal_hole("".join(hole[position]))
    board: list[str] = []
    history: list[Action] = []
    decisions: list[DecisionRecord] = []
    folded: set[str] = set()

    while state.status:
        if state.actor_index is not None:
            position = POSITIONS[state.actor_index]
            seat = seat_of[position]
            player = players[seat]
            menu, clamps, dropped = _menu(state, bot_sizing=getattr(player, "bot_sizing", False))
            view = _view(state, position, seat_of, hole[position], board, history, menu, dropped, folded)
            choice = player.decide(view)
            applied = view.decision.applied_action(choice)
            fallback = applied is None
            item = _fallback_item(menu) if fallback else next(item for item in menu if item.action == applied)
            decisions.append(DecisionRecord(
                player=seat, state=view.decision, choice=choice, action=item.action, amount=item.amount,
                fallback=fallback, clamps=clamps,
                clamped=not fallback and any(clamp.action == choice for clamp in clamps),
            ))
            history.append(Action(view.decision.street, position, item.action, item.amount))
            if item.action == FOLD:
                folded.add(position)
                state.fold()
            elif item.action in (CHECK, CALL):
                state.check_or_call()
            else:
                state.complete_bet_or_raise_to(item.amount)
        elif state.can_burn_card():
            state.burn_card(next(cards))
        elif state.can_deal_board():
            dealt = [next(cards) for _ in range(3 if not board else 1)]
            state.deal_board("".join(dealt))
            board.extend(dealt)
        else:
            raise RuntimeError("PokerKit is waiting on an operation the table does not perform")

    remaining = [position for position in POSITIONS if position not in folded]
    showdown = len(remaining) >= 2
    return TableHand(
        seed=seed,
        hand_number=hand_number,
        button=button,
        positions=dict(seat_of),
        hole_cards={seat_of[position]: hole[position] for position in POSITIONS},
        board=board,
        actions=history,
        showdown=showdown,
        shown={seat_of[position]: hole[position] for position in remaining} if showdown else {},
        chip_delta={seat_of[position]: int(state.payoffs[index]) for index, position in enumerate(POSITIONS)},
        decisions=decisions,
    )


def _view(state, position, seat_of, hole_cards, board, history, menu, dropped, folded) -> TableView:
    me = POSITIONS.index(position)
    others = [state.stacks[index] for index, other in enumerate(POSITIONS) if index != me and other not in folded]
    decision = DecisionState(
        seat=position,
        hole_cards=tuple(hole_cards),
        board=tuple(board),
        street=STREETS[state.street_index],
        pot=state.total_pot_amount,
        stack=state.stacks[me],
        opponent_stack=max(others, default=0),
        to_call=state.checking_or_calling_amount,
        is_button=position == "BTN",
        history=tuple(history),
        menu=tuple(menu),
        dropped=tuple((name, item.action) for name, item in dropped.items()),
    )
    players = tuple(
        TablePlayerInfo(seat_of[other], other, state.stacks[index], other in folded)
        for index, other in enumerate(POSITIONS)
    )
    return TableView(seat=seat_of[position], position=position, decision=decision, players=players,
                     seat_of=tuple(seat_of.items()))


# ---------- A demo session ----------

MODEL_SEAT = SEATS[0]


def run_table_session(
    out_dir: Path, model: TableLLMPlayer, model_name: str, n_hands: int, seed: int,
    bots: Optional[dict[str, TablePlayer]] = None, on_hand: Optional[Callable[[TableHand], None]] = None,
) -> list[TableHand]:
    """Play n_hands at the table and write <out_dir>/hands.jsonl and transcript.md, one hand at a time.

    The model sits in Seat 1 and the leak bots in BOT_ORDER after it (`bots` maps seats to
    stand-ins, for tests). Deck seeds are poker.runner.match_seeds(seed, n_hands); the
    button starts on Seat 1 and moves one seat each hand. With `model.memory`, the notes
    are rebuilt from the per-seat tallies before every hand. Both files are rewritten
    from the start, and flushed after every hand so the transcript can be followed live.
    """
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    players: dict[str, TablePlayer] = {MODEL_SEAT: model}
    for seat, name in zip(SEATS[1:], BOT_ORDER):
        players[seat] = BotAtTable(make_bot(name))
    players.update(bots or {})
    names = {seat: model_name if seat == MODEL_SEAT else getattr(player, "name", seat) for seat, player in players.items()}
    memory = TableMemory(MODEL_SEAT) if model.memory else None
    hands: list[TableHand] = []
    model_total = 0
    with open(out_dir / "hands.jsonl", "w", encoding="utf-8") as log, \
            open(out_dir / "transcript.md", "w", encoding="utf-8") as transcript:
        transcript.write(_transcript_header(names, n_hands, seed, model.memory))
        for hand_number, hand_seed in enumerate(match_seeds(seed, n_hands)):
            notes = memory.notes_block() if memory else None
            model.notes = notes
            hand = play_table_hand(hand_seed, players, button=SEATS[hand_number % len(SEATS)], hand_number=hand_number)
            details = model.take_hand_details()
            if memory:
                memory.observe(hand)
            model_total += hand.chip_delta[MODEL_SEAT]
            log.write(json.dumps(_hand_row(hand, names, details, notes)) + "\n")
            transcript.write(_transcript_hand(hand, names, details, model_total))
            log.flush()
            transcript.flush()
            hands.append(hand)
            if on_hand is not None:
                on_hand(hand)
    return hands


def _hand_row(hand: TableHand, names: dict[str, str], details: list[TableDecisionDetail],
              notes: Optional[str]) -> dict[str, Any]:
    """One hands.jsonl row: the whole hand, every decision, and the model's prompt and reply for its own."""
    model_details = iter(details)
    decisions = []
    for decision in hand.decisions:
        row: dict[str, Any] = {
            "seat": decision.player, "player": names[decision.player], "position": decision.state.seat,
            "street": decision.state.street, "choice": decision.choice, "action": decision.action,
            "amount": decision.amount, "fallback": decision.fallback, "clamped": decision.clamped,
            "menu": [dataclasses.asdict(item) for item in decision.state.menu],
        }
        if decision.player == MODEL_SEAT:
            row.update(dataclasses.asdict(next(model_details)))  # its "seat" is the same seat
        decisions.append(row)
    return {
        "hand_number": hand.hand_number, "seed": hand.seed, "button": hand.button, "players": dict(names),
        "positions": hand.positions, "hole_cards": hand.hole_cards, "board": hand.board,
        "actions": [{**dataclasses.asdict(a), "position": a.seat, "seat": hand.positions[a.seat]} for a in hand.actions],
        "showdown": hand.showdown, "shown": hand.shown, "chip_delta": hand.chip_delta,
        "notes_shown": notes, "decisions": decisions,
    }


def _transcript_header(names: dict[str, str], n_hands: int, seed: int, memory: bool) -> str:
    seating = ", ".join(f"{seat} {name}" for seat, name in names.items())
    return (
        f"# 5-handed table demo: {names[MODEL_SEAT]} vs the four leak bots\n\n"
        f"Seed {seed}, {n_hands} hands, memory {'on' if memory else 'off'}. "
        "A showcase replay only: no stats are claimed from it.\n\n"
        f"Seats: {seating}. The model sees its opponents by seat only, never by bot name. "
        f"Stacks reset to {STARTING_STACK} chips ({STARTING_STACK // BIG_BLIND} big blinds) every hand; "
        f"blinds {SMALL_BLIND}/{BIG_BLIND}.\n"
    )


def _whole_stack(decision: DecisionRecord) -> bool:
    """The applied action put the player's whole stack in: the all-in, a raise to the all-in
    amount (a bot-only size can land there), or a call of every chip left."""
    state = decision.state
    if decision.action == CALL:
        return decision.amount == state.stack
    all_in = next((item.amount for item in state.menu if item.action == ALL_IN), None)
    return decision.action not in (FOLD, CHECK) and decision.amount == all_in


# Board cards dealt by the start of each street.
_BOARD_SIZE = {"preflop": 0, "flop": 3, "turn": 4, "river": 5}


def _transcript_hand(hand: TableHand, names: dict[str, str], details: list[TableDecisionDetail], model_total: int) -> str:
    """One hand for a slide or a live replay: seats and cards, actions by street with the model's reasoning, result."""
    by_seat = {position: seat for position, seat in hand.positions.items()}

    def who(seat: str) -> str:
        return f"{names[seat]} ({seat})"

    model_details = iter(details)
    reasoning = {id(d): next(model_details) for d in hand.decisions if d.player == MODEL_SEAT}
    lines = ["", f"## Hand {hand.hand_number + 1} (seed {hand.seed})", "",
             f"Button: {who(hand.button)}", ""]
    for position in POSITIONS:
        seat = by_seat[position]
        lines.append(f"- {position}: {who(seat)} {' '.join(hand.hole_cards[seat])}")
    for street in STREETS:
        decisions = [d for d in hand.decisions if d.state.street == street]
        if len(hand.board) < _BOARD_SIZE[street]:  # the hand ended before this street
            continue
        if not decisions and street != STREETS[0]:  # no one left can bet: the rest of the board is dealt out
            lines += ["", f"(all-in, board run out) [{' '.join(hand.board)}]"]
            break
        board_so_far = hand.board[:_BOARD_SIZE[street]]
        lines += ["", f"**{street.capitalize()}**" + (f" [{' '.join(board_so_far)}]" if board_so_far else "")]
        bet_made = street == "preflop"
        for decision in decisions:
            action = Action(street, decision.state.seat, decision.action, decision.amount)
            line = f"- {who(decision.player)} {_action_words(action, False, bet_made)}"
            if _whole_stack(decision):
                line += " (all-in)"
            bet_made = bet_made or decision.action not in (FOLD, CHECK, CALL)
            if decision.player == MODEL_SEAT:
                detail = reasoning[id(decision)]
                if decision.fallback:
                    line += f" (fallback: the reply named {decision.choice or 'nothing usable'})"
                elif decision.choice != decision.action:  # a raise that collapsed into another menu item
                    applied = "all-in" if decision.action == ALL_IN else decision.action
                    line += f" (answered {decision.choice}, not on the menu: applied as {applied})"
                if detail.reasoning:
                    line += f' — "{detail.reasoning}"'
            lines.append(line)
    lines.append("")
    if hand.showdown:
        shown = "; ".join(f"{who(seat)} {' '.join(cards)}" for seat, cards in hand.shown.items())
        lines += [f"**Showdown:** {shown}", ""]
    result = ", ".join(f"{who(seat)} {delta:+d}" for seat, delta in hand.chip_delta.items() if delta)
    lines += [f"**Result:** {result or 'no chips changed hands'}",
              f"Model running total: {model_total:+d} chips", ""]
    return "\n".join(lines)
