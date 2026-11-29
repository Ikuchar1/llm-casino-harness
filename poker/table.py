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

from dataclasses import dataclass
from typing import Optional, Protocol

from pokerkit import NoLimitTexasHoldem

from poker.cards import make_deck
from poker.engine import (
    _AUTOMATIONS, _fallback_item, _menu, BIG_BLIND, CALL, CHECK, FOLD, SMALL_BLIND, STARTING_STACK, STREETS,
    Action, DecisionRecord, DecisionState,
)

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
