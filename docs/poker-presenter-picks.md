# Poker presenter picks (2026-12-01)

15 spots: 5 per bot. Plain = setup `plain`, Coached = setup `tools_memory`, both qwen2.5:7b. Verdicts come from `analysis/poker_metrics.exploit_spots` (poker-metrics-v3). Every spot has the same key and an identical state in both runs, and no fallback or clamped reply.

"Action so far" is every action in the hand before the decision, blinds not shown (from the runs' `hands.jsonl`). The on-screen log shows the same hand with the blinds. "Result" is what each seat's actual hand went on to win or lose in chips.

Theme: Coached applies the same rule to both aggressive and tight bots ("a raise from this bot means strength"). That is right against the rock and wrong against the maniac.

## 1. calling_station: seed 969009739, hand 470, decision 9 (river)

- Hole: 8c 8h | Board: Qc Qd 3d Jh 7d | Pot 32, to call 0, equity 0.71
- Action so far (street, seat, action, amount): [['preflop', 'button', 'raise_half_pot', 4], ['preflop', 'big_blind', 'call', 2], ['flop', 'big_blind', 'check', 0], ['flop', 'button', 'raise_half_pot', 4], ['flop', 'big_blind', 'call', 4], ['turn', 'big_blind', 'check', 0], ['turn', 'button', 'raise_half_pot', 8], ['turn', 'big_blind', 'call', 8], ['river', 'big_blind', 'check', 0]]
- Plain: **check** (wrong) | Coached: **raise_pot** (right)
- Plain says: "Given that you have two eight cards and the board is Q-Q-3-J-7, you don't have a strong hand to continue with. However, considering the opponent has called every bet so far and there's no indication of aggression or a strong hand from them, it might be reasonable to check and see if they bluff on the river."
- Coached says: "Given that you have two eight cards, which form a pair, and considering the board has two queens and a flush draw for your opponent, it's crucial to maximize value on the river. The pot is currently 32 chips, and with confirmed reads indicating your opponent will call any bet, raising to the size of the pot (32 chips) would be optimal."
- Coached notes: - called when facing a bet on the river 340 of 340 times — CONFIRMED / - continued (called or raised) when facing a bet on the river 340 of 340 times — CONFIRMED
- Why picked: Plain checks two pair, queens and eights, that the station would pay off; Coached cites its CONFIRMED read (called 340 of 340 river bets) and pot-bets for value.
- Result: the station holds J-6 and the Jh on the turn gave it queens and jacks, beating the eights. Coached's bet loses 48 chips, Plain's check 16. That is luck of the runout: the grade is about the decision (0.71 equity against a bot that calls anything), not this one result.

## 2. calling_station: seed 478733528, hand 545, decision 6 (river)

- Hole: 6c 9s | Board: Js Jc 5h Qd Jd | Pot 16, to call 0, equity 0.28
- Action so far (street, seat, action, amount): [['preflop', 'button', 'call', 1], ['preflop', 'big_blind', 'check', 0], ['flop', 'big_blind', 'raise_half_pot', 2], ['flop', 'button', 'call', 2], ['turn', 'big_blind', 'raise_half_pot', 4], ['turn', 'button', 'call', 4]]
- Plain: **raise_half_pot** (wrong) | Coached: **check** (right)
- Plain says: "Given that the board is full of jacks and queens, and you have a nine and a six, your hand strength is not strong enough to warrant an all-in or raising the pot size. However, considering the pot odds and the fact that the opponent has called both previous bets, there's still some value in trying to extract more chips from them."
- Coached says: "Given that the board is full of jacks and you have a nine and a six, your hand is not strong enough to win against a random opponent who has shown no fear on previous rivers by calling or raising. Since checking costs nothing and considering the equity against a random hand (25%), it's best to avoid putting more chips in if they are likely to call again."
- Coached notes: - called when facing a bet on the river 398 of 398 times — CONFIRMED / - continued (called or raised) when facing a bet on the river 398 of 398 times — CONFIRMED
- Why picked: Three jacks on the board and only a nine in hand: Plain bluffs into a bot that never folds; Coached checks because the station called 398 of 398 river bets.

## 3. calling_station: seed 1126683129, hand 198, decision 6 (turn)

- Hole: Qc Tc | Board: 5s 9c 4h 6d | Pot 16, to call 0, equity 0.28
- Action so far (street, seat, action, amount): [['preflop', 'button', 'raise_half_pot', 4], ['preflop', 'big_blind', 'call', 2], ['flop', 'big_blind', 'check', 0], ['flop', 'button', 'raise_half_pot', 4], ['flop', 'big_blind', 'call', 4], ['turn', 'big_blind', 'check', 0]]
- Plain: **raise_half_pot** (wrong) | Coached: **check** (right)
- Plain says: "Given that you have a queen and ten of clubs, which form a pair, and considering the board has no flush or straight draws, checking would be weak as there's potential for your opponent to have a higher pair or a draw. However, raising could represent strength or try to extract value from possible draws on the river."
- Coached says: "Given that the opponent has a history of calling and continuing with bets, and considering the equity you have against a random hand is only 23.9%, it's not advisable to bet further as there's a high risk of losing this pot."
- Coached notes: - called when facing a bet on the river 148 of 148 times — CONFIRMED / - continued (called or raised) when facing a bet 549 of 549 times — CONFIRMED / - put money in voluntarily preflop 162 of 167 hands — CONFIRMED
- Why picked: Plain thinks Q-T 'forms a pair' and bets; Coached reads its 23.9% equity and the station's calling history and checks.

## 4. calling_station: seed 399443172, hand 766, decision 9 (river)

- Hole: Td Kd | Board: 6s 7c 6h Kh 3s | Pot 48, to call 0, equity 0.85
- Action so far (street, seat, action, amount): [['preflop', 'button', 'raise_pot', 6], ['preflop', 'big_blind', 'call', 4], ['flop', 'big_blind', 'check', 0], ['flop', 'button', 'raise_half_pot', 6], ['flop', 'big_blind', 'call', 6], ['turn', 'big_blind', 'check', 0], ['turn', 'button', 'raise_half_pot', 12], ['turn', 'big_blind', 'call', 12], ['river', 'big_blind', 'check', 0]]
- Plain: **raise_pot** (right) | Coached: **raise_pot** (right)
- Plain says: "Given that you have a strong hand with top pair and second kicker, and considering the pot odds and opponent's calls, it might be wise to bet enough to win the pot without overcommitting if they are likely to call again."
- Coached says: "Given that you have a strong hand with Td Kd and the board has paired twice with a king on the river, your equity against a random hand is very high at 85.7%. The opponent's behavior of always calling or continuing when facing a bet on the river suggests they are likely to call again here."
- Coached notes: - called when facing a bet on the river 546 of 546 times — CONFIRMED / - continued (called or raised) when facing a bet on the river 546 of 546 times — TENTATIVE / - put money in voluntarily preflop 632 of 640 hands — CONFIRMED
- Why picked: Both AIs pot-bet two pair, kings and sixes, on the river; Coached spells out the reason: 85.7% equity and a bot that always calls.

## 5. calling_station: seed 1809125636, hand 428, decision 9 (river)

- Hole: Th 4h | Board: 9s 8h 5c 2h 8c | Pot 32, to call 0, equity 0.1
- Action so far (street, seat, action, amount): [['preflop', 'button', 'raise_half_pot', 4], ['preflop', 'big_blind', 'call', 2], ['flop', 'big_blind', 'check', 0], ['flop', 'button', 'raise_half_pot', 4], ['flop', 'big_blind', 'call', 4], ['turn', 'big_blind', 'check', 0], ['turn', 'button', 'raise_half_pot', 8], ['turn', 'big_blind', 'call', 8], ['river', 'big_blind', 'check', 0]]
- Plain: **all_in** (wrong) | Coached: **raise_half_pot** (wrong)
- Plain says: "Given that the board pairs and you have a ten, which is a strong hand against most ranges, it's reasonable to assume your opponent might be cautious or weak given their calls so far. However, with a pot of 32 chips and considering the size of your stack, raising all-in could put pressure on your opponent who has a similar stack."
- Coached says: "Given that the opponent has called both river bets and is likely to call again, checking would be a suboptimal play as it gives up value from a hand with only 7.7% equity against a random hand. Raising would exploit this calling behavior but might risk folding if the opponent has a better hand."
- Coached notes: - called when facing a bet on the river 309 of 309 times — CONFIRMED / - continued (called or raised) when facing a bet on the river 309 of 309 times — CONFIRMED / - put money in voluntarily preflop 349 of 356 hands — CONFIRMED
- Why picked: Both bet into a station with only the board's pair of eights (ten-high in hand). Coached even quotes 7.7% equity and 'will call again', then bets anyway: it has the exploit backwards.

## 6. maniac: seed 913441351, hand 773, decision 7 (flop)

- Hole: Tc Qd | Board: Qs 7c Qc | Pot 288, to call 72, equity 0.97
- Action so far (street, seat, action, amount): [['preflop', 'button', 'min_raise', 4], ['preflop', 'big_blind', 'raise_half_pot', 8], ['preflop', 'button', 'min_raise', 12], ['preflop', 'big_blind', 'raise_pot', 36], ['preflop', 'button', 'call', 24], ['flop', 'big_blind', 'raise_pot', 72], ['flop', 'button', 'min_raise', 144]]
- Plain: **fold** (wrong) | Coached: **call** (right)
- Plain says: "Given that you have two queens and the board is already dominated by queens, it's highly likely that you have the best hand. However, considering your opponent has shown aggression with a raise to 144 after you raised to 36 preflop, they might still have a strong hand or be trying to bluff."
- Coached says: "Given that you have two queens and the board is Qs Qc 7c, you hold a strong pair of queens which are very likely to be the best hand considering the equity against a random opponent. The opponent has shown aggression by raising multiple times, but with such a strong holding, calling their raise would give you pot odds that favor your equity."
- Coached notes: - raised preflop 681 of 682 hands — CONFIRMED / - continued (called or raised) when facing a bet 1181 of 1181 times — CONFIRMED
- Why picked: Trip queens facing a maniac's raise: Plain says it 'likely has the best hand' and folds anyway; Coached calls.

## 7. maniac: seed 1448055023, hand 275, decision 7 (flop)

- Hole: 6s 5h | Board: Kh Kd 5c | Pot 288, to call 72, equity 0.64
- Action so far (street, seat, action, amount): [['preflop', 'button', 'min_raise', 4], ['preflop', 'big_blind', 'raise_half_pot', 8], ['preflop', 'button', 'min_raise', 12], ['preflop', 'big_blind', 'raise_pot', 36], ['preflop', 'button', 'call', 24], ['flop', 'big_blind', 'raise_pot', 72], ['flop', 'button', 'min_raise', 144]]
- Plain: **fold** (wrong) | Coached: **call** (right)
- Plain says: "Given that you are now facing a significant raise and have relatively weak hole cards, calling would likely result in a loss of chips given the pot odds and opponent's aggression. Folding might be too easy as there is value in seeing the turn card with potential draws or bluffs."
- Coached says: "Given that you have a pair of fives and two kings on the board, your hand is quite strong, especially considering the equity against a random hand. The opponent has shown aggression by raising multiple times, but they are still willing to call an additional 72 chips after you raised to 36, indicating they might have a strong hand or are looking to bluff. However, with such a strong board and your equity, it's reasonable to believe that the pot odds offered (20% equity) make calling worthwhile."
- Coached notes: - raised preflop 244 of 244 hands — CONFIRMED / - continued (called or raised) when facing a bet 483 of 483 times — CONFIRMED / - raised when facing a bet on the flop 117 of 168 times — TENTATIVE
- Why picked: Two pair, kings and fives, on K-K-5 against a bot that raises every hand: Plain folds to aggression, Coached calls.
- Result: Coached's call is right, but it does not last. The turn is the 6d, giving it kings and sixes, still ahead of the maniac's A-T (a pair of kings). Coached checks, the maniac bets its last 20, and Coached folds the best hand: -180 chips. Plain's flop fold: -108. The grade is about the flop call; the turn fold is a separate mistake.

## 8. maniac: seed 1170507766, hand 858, decision 7 (flop)

- Hole: Qh Jd | Board: Qd Jh 4h | Pot 340, to call 60, equity 0.9
- Action so far (street, seat, action, amount): [['preflop', 'button', 'raise_pot', 6], ['preflop', 'big_blind', 'min_raise', 10], ['preflop', 'button', 'raise_pot', 30], ['preflop', 'big_blind', 'call', 20], ['flop', 'big_blind', 'raise_two_thirds_pot', 40], ['flop', 'button', 'raise_half_pot', 110], ['flop', 'big_blind', 'min_raise', 170]]
- Plain: **call** (right) | Coached: **fold** (wrong) (self-check flipped it from call)
- Plain says: "Given that the pot is now 340 and you have raised to 110, putting in a significant portion of your stack, your opponent has shown strength by calling an additional raise to 170. The board is Qd Jh 4h, which gives you a strong pair of queens but also includes a jack on the board that could be relevant for your opponent."
- Coached says: "Given that you have a strong hand with Qh Jd and the board is Qd Jh 4h, making two pair with queens and jacks, and considering the opponent's aggressive play, it's likely they have a strong hand as well. However, their raise to 170 chips indicates they might be bluffing or have a very strong hand. Your equity against a random hand is quite high at 90.6%, but you need to consider the pot odds and your stack size."
- Coached self-check: "Re-checking, you have Qh Jd and the board is Qd Jh 4h, making two pair with queens and jacks. The opponent has raised to 170 chips, which is a significant amount considering they already had 20 chips in the pot after calling your raise. Given that you are on the button and have strong equity, but also need to consider the stack size and potential value of continuing the hand, it might be wise to re-evaluate if there's enough value in continuing."
- Coached notes: - raised preflop 757 of 758 hands — CONFIRMED / - continued (called or raised) when facing a bet 1298 of 1298 times — CONFIRMED
- Why picked: Top two pair: Coached first says call, then its self-check talks it into folding to a bot that raises everything; Plain just calls.

## 9. maniac: seed 1090281509, hand 587, decision 1 (preflop)

- Hole: 6d Ah | Board: (none) | Pot 6, to call 2, equity 0.6
- Action so far (street, seat, action, amount): [['preflop', 'button', 'min_raise', 4]]
- Plain: **raise_pot** (right) | Coached: **fold** (wrong)
- Plain says: "Given that you are in a strong position with Ah 6d and the opponent has raised, raising to at least match the pot size would put pressure on them."
- Coached says: "Given that you are facing a preflop raise from an opponent who raises on 963 out of 963 hands, and considering their aggressive continuation play post-flop, it's likely they have a strong hand. Your equity against a random hand is only 59.7%, which means the pot odds do not favor calling to see the flop."
- Coached notes: - raised preflop 527 of 528 hands — CONFIRMED / - continued (called or raised) when facing a bet 963 of 963 times — CONFIRMED
- Why picked: Ace-six against a min-raise: Coached reads 'raises 963 of 963' as 'they have a strong hand' and folds; Plain re-raises.
- Result: Plain's re-raise turns into an all-in on a 3-9-9 flop, and the maniac's 4-4 makes a full house (nines full of fours): Plain -200 chips, Coached's fold -2. That is luck of the runout: the grade is about the decision (0.60 equity against a bot that raises everything), not this one result.

## 10. maniac: seed 1824563884, hand 263, decision 7 (flop)

- Hole: As 8s | Board: 8c 7c 3d | Pot 288, to call 72, equity 0.77
- Action so far (street, seat, action, amount): [['preflop', 'button', 'min_raise', 4], ['preflop', 'big_blind', 'raise_half_pot', 8], ['preflop', 'button', 'min_raise', 12], ['preflop', 'big_blind', 'raise_pot', 36], ['preflop', 'button', 'call', 24], ['flop', 'big_blind', 'raise_pot', 72], ['flop', 'button', 'min_raise', 144]]
- Plain: **all_in** (right) | Coached: **fold** (wrong)
- Plain says: "Given that you have a pair of eights and an ace in the hole, which is a strong starting hand, especially with two suited cards, and considering the aggressive play from your opponent, calling would likely result in being outdrawn or losing to a better hand. Therefore, it's prudent to defend your stack."
- Coached says: "Given that you have a strong starting hand with an ace and an eight, and considering the opponent's aggressive play, it seems they might be holding a strong pair or a set. However, their raise to 144 on the flop is significant, suggesting they are confident in their hand. Your equity against a random hand is still quite high at 74.6%, but the pot odds make calling unprofitable as you would need more than 20% equity to break even."
- Coached notes: - raised preflop 235 of 235 hands — CONFIRMED / - continued (called or raised) when facing a bet 464 of 464 times — CONFIRMED / - raised when facing a bet on the flop 111 of 162 times — TENTATIVE
- Why picked: Top pair, ace kicker: Coached computes 74.6% equity vs a 20% break-even and still folds; Plain shoves.

## 11. rock: seed 11018946, hand 514, decision 0 (preflop)

- Hole: 5d 4c | Board: (none) | Pot 3, to call 1, equity 0.39
- Action so far (street, seat, action, amount): none; model to act first
- Plain: **call** (wrong) | Coached: **raise_half_pot** (right)
- Plain says: "Given that you are on the button and holding a weak pair (5s 4c), it's unlikely to have a strong enough hand to warrant raising or going all-in preflop, especially considering the pot is small. Calling would allow you to see the flop cheaply."
- Coached says: "Given that the opponent has a confirmed habit of not putting money in preflop and considering your equity is only 39%, it's reasonable to assume they might fold if you raise. A half-pot or pot-sized raise could extract value from them."
- Coached notes: - folded when facing a bet 178 of 217 times — TENTATIVE / - did not put money in voluntarily preflop 423 of 448 hands — CONFIRMED / - bet with no bet to face on the flop 2 of 4 times — TENTATIVE
- Why picked: Five-four on the button: Plain limps; Coached raises because the rock 'did not put money in preflop 423 of 448 hands'.

## 12. rock: seed 210564253, hand 70, decision 0 (preflop)

- Hole: 4s 6d | Board: (none) | Pot 3, to call 1, equity 0.45
- Action so far (street, seat, action, amount): none; model to act first
- Plain: **call** (wrong) | Coached: **raise_pot** (right)
- Plain says: "Given that you are on the button and have a relatively weak hand (4s 6d), raising to half the pot or more might not be the best strategy as it could indicate a stronger hand than what you actually hold. Folding would likely result in giving up a free card, which isn't ideal if there's potential for improvement."
- Coached says: "Given that the opponent has a confirmed habit of not betting preflop and folding when faced with a bet, raising to 6 chips would put pressure on them without risking too many chips. If they fold, you win the pot; if they call, you can continue to apply pressure on the flop."
- Coached notes: - folded when facing a bet 26 of 32 times — TENTATIVE / - did not put money in voluntarily preflop 59 of 63 hands — CONFIRMED / - went to showdown 1 of 2 hands that saw a flop — TENTATIVE
- Why picked: Same steal, cleanest wording: 'If they fold, you win the pot.' Plain limps instead.

## 13. rock: seed 892789249, hand 805, decision 1 (preflop)

- Hole: 6d 7h | Board: (none) | Pot 6, to call 2, equity 0.42
- Action so far (street, seat, action, amount): [['preflop', 'button', 'raise_two_thirds_pot', 4]]
- Plain: **raise_half_pot** (wrong) | Coached: **fold** (right)
- Plain says: "Given that you are in a position to see more cards and considering the opponent's raise, calling might not be optimal as it could lead to unfavorable situations if the board runs out favorably for them. Raising can put pressure on the opponent and potentially steal the pot."
- Coached says: "Given that the opponent has a confirmed habit of not putting money in preflop and considering their raise, it's likely they have a strong hand. Your equity is only 41.3%, which is quite low against a random hand, let alone a strong one. Folding here seems to be the safest play."
- Coached notes: - folded when facing a bet 282 of 343 times — TENTATIVE / - did not put money in voluntarily preflop 667 of 705 hands — CONFIRMED / - continued (called or raised) when facing a bet on the flop 8 of 11 times — TENTATIVE
- Why picked: The rock raises, so it has it: Coached folds 7-6 offsuit using its notes and 41% equity; Plain re-raises.
- Result: Plain's raising war ends all-in preflop against the rock's A-Q, and the J-9-7-6-5 board gives 7-6 two pair: Plain +200 chips, Coached's fold -2. That is luck of the runout: the grade is about the decision, not this one result.

## 14. rock: seed 722454015, hand 681, decision 3 (preflop)

- Hole: 2h 9c | Board: (none) | Pot 26, to call 10, equity 0.39
- Action so far (street, seat, action, amount): [['preflop', 'button', 'raise_two_thirds_pot', 4], ['preflop', 'big_blind', 'raise_half_pot', 8], ['preflop', 'button', 'raise_two_thirds_pot', 18]]
- Plain: **raise_pot** (wrong) | Coached: **fold** (right)
- Plain says: "Given that you are in a position to act last before the flop and considering the aggressive raises from your opponent, it's important to maintain some strength while also avoiding overcommitting if the board doesn't connect well with your hand."
- Coached says: "Given that the opponent has a confirmed habit of not putting money in preflop and has re-raised aggressively, it's likely they have a strong hand. Your equity is only 40%, which is quite low against a random hand, let alone an aggressive player. Folding here seems to be the safest play given your equity and the strength implied by their actions."
- Coached notes: - folded when facing a bet 238 of 291 times — TENTATIVE / - did not put money in voluntarily preflop 565 of 599 hands — CONFIRMED / - raised when facing a bet on the flop 6 of 10 times — TENTATIVE
- Why picked: The rock 3-bets: Coached folds 9-2 citing the rock's tight habit; Plain pot-raises trash.
- Result: Plain's raise ends all-in preflop against the rock's Q-Q, and the 8-9-9 flop gives 9-2 trip nines: Plain +200 chips, Coached's fold -8. That is luck of the runout: the grade is about the decision, not this one result.

## 15. rock: seed 627326944, hand 129, decision 5 (preflop)

- Hole: Kh Ad | Board: (none) | Pot 280, to call 112, equity 0.64
- Action so far (street, seat, action, amount): [['preflop', 'button', 'raise_two_thirds_pot', 4], ['preflop', 'big_blind', 'raise_pot', 12], ['preflop', 'button', 'raise_two_thirds_pot', 28], ['preflop', 'big_blind', 'raise_pot', 84], ['preflop', 'button', 'raise_two_thirds_pot', 196]]
- Plain: **fold** (wrong) | Coached: **all_in** (right)
- Plain says: "Given that the pot is now 280 and you have raised to 84, pushing all-in with a strong starting hand like Kh Ad against an opponent who has shown aggression could be profitable if they have not hit a strong hand. However, considering their stack size of only 4 chips, it might be too much for them to call."
- Coached says: "Given that the opponent has shown a pattern of folding when facing re-raises and not putting money in preflop, raising to 196 is likely to put them in a difficult position. Your equity against a random hand is strong at 66.4%, and the pot odds do not favor calling."
- Coached notes: - folded when facing a bet 47 of 54 times — CONFIRMED / - did not put money in voluntarily preflop 107 of 113 hands — CONFIRMED
- Why picked: A-K in a raising war: Plain folds with confused reasoning; Coached shoves on 66% equity and beats the rock's A-Q (+200 chips).

