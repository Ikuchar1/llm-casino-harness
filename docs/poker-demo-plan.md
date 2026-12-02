# Poker showcase demo plan (decided 2026-12-01)

The terms are defined in `CONTEXT.md` (Seat, Full harness, Visitor, Leak bot). This is a poker version of the blackjack demo in `docs/demo-plan.md`, built for the Raikes showcase on Dec 7 and Ian's presentation on Dec 8. Anything unfinished by Dec 6 is cut.

## Flow: a spot quiz

1. The visitor plays 3 spots, one against each leak bot: calling station, maniac and rock. The order is random. A spot is one recorded decision from a real match: the visitor's two cards, the board, the pot, the betting so far (shown as an action log) and what the bot just did.
2. Before answering, the visitor sees one stat line about the opponent, computed from the bot's actions earlier in that match (for example, "This opponent has bet or raised 80% of hands so far"). The bot's name is not shown, because neither AI was told it.
3. The visitor answers with one of 3 buttons: **Fold / Call (Check) / Raise**. The grading only asks whether the move folded and whether it bet, so raise size is not offered.
4. Reveal, automatic like blackjack's:
   1. ✓/✗ appears on all three seats with a one-line reason ("Against this bot, folding a weak hand is right"). The AIs' exact actions are shown ("Coached AI: Raise pot").
   2. The bot's hole cards flip, and the rest of the board deals out. It is rebuilt from the hand's seed with `make_deck(seed)`, even when the hand ended early.
   3. Each AI's actual chip result for that hand ("Plain AI won 34, Coached AI lost 12"). The visitor gets no chip result, only ✓/✗.
   4. The bot's name and habit appear ("It was the Maniac: it bets almost everything"), and the Coached AI box shows its opponent notes from that moment next to its reasoning.
5. After 3 spots: the tally and results table with expandable reasoning, the same as blackjack.

## Seats

- **Plain AI** = the `plain` setup (baseline).
- **Coached AI** = the `tools_memory` setup (the poker full harness).
- Both are qwen2.5:7b, from the HCC P100 runs at seed 2026 (`results/poker_runs/qwen2.5-7b/`).

Coached AI is not always the better player. Against the maniac it folds too often (61% right against Plain's 97% on the shared spots), and visitors will see that. This is a real finding.

## Data

- **Spot pool:** any decision graded by `analysis/poker_metrics.exploit_spots` (poker-metrics-v3) where both AIs faced an identical state (hole cards, board, pot, to-call, street, history). Mid-hand spots count, not only first decisions, because the station's gradable spots are all postflop. The control bot is excluded because it has no habit to grade.
  - Checked 2026-12-01: about 281 spots for station, 970 for maniac and 543 for rock.
- **Sample:** 100 random spots per bot, drawn with a fixed seed. They are not hand-picked, so the live board's AI scores reflect real play.
- **Export:** a new script reads the 6 run folders (2 setups × 3 bots) and writes a committed `demo/poker_data.json`. Per spot, it precomputes:
  - the verdict for each of the visitor's 3 buttons
  - the bot stat line
  - the runout and the bot's cards
  - each AI's action, reasoning, chip result and (Coached only) notes and equity
- **Server:** the same `scripts/demo_server.py`, with poker endpoints and its own gitignored results file and live board. The blackjack rules carry over: no personal data, and visitor data stays at the booth and never goes in the paper.

## Pages and navigation

- `demo/poker.html` + `demo/poker.js` are a separate page sharing `style.css` and the server. `app.js` (blackjack) stays as it is, so the working demo isn't put at risk.
- A **home screen** (`demo/home.html` + `home.js`, Option C of the mockups) splits the screen in two: each half is a dimmed table of its game with a suit, the title, a one-line subtitle, a "Tap to play" button and that game's live-board line. A gold divider runs between them and a "Beat the AI" badge sits at the top. A tap anywhere on a half opens that game.
- Routing: the server serves the home screen at `/`; blackjack is `/index.html`, poker `/poker.html`.
- **Game switcher**: on every blackjack and poker screen, attract included, the brand at top-left is a pill [house | ♠ Blackjack | ♥ Poker] with the current game filled gold (about 72px tall on the 1920 canvas). The house goes home; the other game's segment opens that game directly. On the tally and results screens it sits under the overlay (the results screen fades the header out), so it can only be tapped once the game is back on attract or a hand.
- Each game stays on its own screen, including its own idle/attract screen, until someone presses the switcher. Idle timeouts go back to that game's attract screen, never home. Leaving mid-hand or mid-quiz abandons it and posts nothing.
- There are no keyboard shortcuts for switching games.

## Presenter mode (small)

- A settings toggle switches the poker page to presenter mode. It plays the 15 hand-picked spots in `demo/poker_presenter_spots.json` (5 per bot), using the same reveal. Presenter hands are not recorded to the live board.
- The picks are an honest mix: Coached right because of its tools or notes (the main story), Coached over-folding to the maniac (a real failure), and some both-right and both-wrong spots. `docs/poker-presenter-picks.md` has the cards, reasoning quotes and a talking point for each.
- There is no search and no random pick. If time is short, this is the first thing cut.
- How to use it (built): on the poker page, the settings gear (bottom-right, or Shift+Alt+S) has a Presenter mode switch; Shift+Alt+P toggles it directly, and `poker.html#presenter` opens straight into it. The "Presenter" tag hangs under the game switcher, and the header reads "Presenter · Pick N of 15".
- The picks play in order, 1 to 15, from `GET /api/poker/deal?presenter=1`. Each one has the same 4-step reveal. There is no Next countdown and no idle timeout, so the presenter taps **Next pick** (then **See the score**, **See every spot**).
- After pick 15: the score and the 15-row results table, with **Start over** (pick 1 again) and **Exit presenter** (back to the visitor attract screen; the switch or Shift+Alt+P does the same at any time).
- Nothing is recorded: the page never posts presenter answers (and the server refuses presenter spots anyway), so `demo/poker_visitor_results.jsonl` and the live board stay as they were.

## Build order

Each step is built test-first, by the same layers as blackjack: Python tests for the export and the server, and a Playwright e2e test for the page.

1. **Export script**: run logs → `demo/poker_data.json`. Every other step depends on this data.
2. **Server endpoints**: poker grading, the poker live board, and the poker results file.
3. **Poker page**: quiz flow, reveal and results table, reusing the blackjack look.
4. **Home screen**: two game halves, plus the game switcher in each game (done: Option C).
5. **Presenter mode**: the 15 curated spots. It comes last so it can be cut (done).

## Not doing (for now)

- Live play against a bot or the AI. It would need a JS poker engine or a blocking Python server.
- The 5-handed table (`scripts/run_table_demo.py`).

## Open defaults (assumed, change if wrong)

- If a spot has no legal raise (for example, all-in is the only aggressive option), the Raise button maps to that option. If there is no aggressive option at all, the button is disabled.
- An invalid or fallback AI reply shows as "no move ✗", the same as in blackjack.
