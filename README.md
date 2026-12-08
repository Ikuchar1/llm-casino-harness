# llm-casino-harness

## 1. What this project is

We asked whether a small **LLM** (large language model, the kind of AI behind chatbots) plays casino games better when you give it help. The model is `qwen2.5:7b`, a free 7-billion-parameter model that runs on one machine through **Ollama** (a program that runs models locally). We also ran the bigger `qwen2.5:14b` as a check. The help is the **harness**: everything wrapped around the model that is not the model itself. That means the prompt, **tools** (small programs that work out odds and hand them to the model), **memory** (notes the model keeps about an opponent), and a **self-check** (the model re-reads its own answer). We turn harness parts on and off one at a time and measure how often the model makes the right move in **blackjack** and **heads-up poker** (poker with only two players). There is also a booth demo, "Can you beat the AI?", where visitors play the same spots the model played.

Words used throughout (full glossary in [CONTEXT.md](CONTEXT.md)):

| Term | Meaning |
| --- | --- |
| **Plain AI** | The model with no harness parts: just the rules and the question. In the code: `baseline` (blackjack) or `plain` (poker). |
| **Coached AI** | The model with the full harness. In the code: `prob_strat_self` (blackjack) or `tools_memory` (poker). |
| **Decision** | One move the model picks (hit, stand, fold, raise...). |
| **pp** | Percentage points. 40% to 50% is +10 pp. |
| **EV** | Expected value: the average money a move wins or loses in the long run. |
| **Basic strategy** | The mathematically best blackjack move for each player hand vs dealer card, worked out from the rules. It is our answer key. |

## 2. How the experiments work

### The games

| | Blackjack | Poker |
| --- | --- | --- |
| Rules | 6 decks, dealer stands on soft 17, double after split allowed, one split, split aces get one card, no surrender, no insurance, dealer peeks for blackjack, blackjack pays 3:2 | Heads-up no-limit Texas Hold'em (on the PokerKit library), blinds 1/2, 200-chip stacks reset every hand |
| Moves the model can pick | hit, stand, double, split | fold, check/call, raise half the pot, raise the pot, all-in |
| Test set | 1,000 dealt hands (908 graded first decisions; the code calls these "natural" hands) plus a 330-cell **scenario set**: every player hand vs every dealer up-card, once | 500 seeds dealt twice with the seats swapped (**duplicate dealing**, so luck of the cards cancels out): 1,000 hands per match |
| Model settings | temperature 0 (no randomness), same seed every run | same |

A reply the parser cannot read counts as an **invalid action**: in blackjack it counts as wrong and the hand stands; in poker the model checks (or folds if it cannot check). This happened at most 0.1% of the time in the final poker runs.

### The setups

Blackjack has six configs. Each adds harness parts to the Plain AI:

| Config | What the model gets |
| --- | --- |
| `baseline` (Plain AI) | Rules and the hand only |
| `prob` | **Probability tool**: chance to bust if it hits, the dealer's final-total spread, and win/push/lose chances if it stands. No EV and no "best move" |
| `strat` | **Strategy information**: 8 plain-language principles of basic strategy (they cover 225 of the 330 cells) |
| `prob_strat` | Probability tool + strategy information |
| `self` | **Self-evaluation**: a generic "re-check your answer" turn. The second answer is the one graded |
| `prob_strat_self` (Coached AI) | All three |

Poker is a 2×2 grid:

| | Memory off | Memory on |
| --- | --- | --- |
| **Tools off** | `plain` (Plain AI) | `memory` |
| **Tools on** | `tools` | `tools_memory` (Coached AI) |

- **Tools** (poker): hand **equity** (the chance your hand wins at showdown, estimated by simulating many random run-outs; this is called Monte Carlo) with **pot odds** (how much you must call vs what you can win), a preflop chart, and a self-check.
- **Memory**: every ~5 hands the model rewrites short notes on the opponent from a tally the harness keeps (how often it called, folded, raised). Each note is marked CONFIRMED or TENTATIVE. Memory is poker only.

### The leak bots

The poker opponents are scripted **leak bots**: each has one obvious habit (a "leak") a good player should exploit. Bots bet 2/3 of the pot.

| Bot | Habit | How to exploit it |
| --- | --- | --- |
| Calling station | Never folds, never raises; calls everything | Bet strong hands (≥60% equity) for value; don't bluff weak ones (<30%) |
| Maniac | Always bets or raises (up to 3 raises), never folds | Don't fold decent hands (≥30%) to its bets; on the river, call down with 40–65% |
| Rock | Plays only TT+ / AQ+ preflop, bets only top pair or better, otherwise folds to a bet | Steal its blinds preflop; fold weak hands (<60%) when it bets, continue with strong ones |
| Control | No habit: plays by equity thresholds | Nothing to exploit. It is the yardstick |

### How decisions are graded

- **Blackjack**: the model's *first* decision in each hand is compared with the best legal basic-strategy move. The score is **decision accuracy** (percent right). We also report EV loss: how much each mistake costs on average.
- **Poker**: the main score is the **exploit rate**: of the spots where a bot's habit decides the right play (the rules in the table above), how often the model made it. The secondary score is **bb/100**: big blinds won per 100 hands (positive = winning).
- **Statistics**: blackjack uses McNemar's test (compares two configs on the same hands); poker uses a bootstrap over seed pairs. Both use the Holm correction for testing several things at once. "n.s." means not significant.

All final runs were on UNL's HCC Swan cluster on one pinned GPU type (Tesla P100), because the Mac and HCC gave different answers to the same hands ([ADR 0002](docs/adr/0002-final-runs-on-one-pinned-hcc-gpu.md)). The full compute was 56 runs and 153.7 GPU-hours.

## 3. Results

Experiment results only, from [docs/results-summary.md](docs/results-summary.md) and [docs/report-draft.md](docs/report-draft.md).

### Blackjack: first-decision accuracy (%), dealt hands / scenario set

| Config | 7b | 14b |
| --- | --- | --- |
| baseline (Plain AI) | 37.8 / 45.2 | 53.2 / 57.6 |
| prob | 49.7 / 46.7 | 58.3 / 53.9 |
| prob_strat | 51.1 / 47.3 | 66.9 / 67.6 |
| prob_strat_self (Coached AI) | 50.8 / 46.7 | **73.8 / 73.0** |
| strat | 44.3 / 50.9 | 71.7 / 68.8 |
| self | 39.8 / 47.0 | 55.0 / 56.7 |

- The probability tool is the big win for 7b on dealt hands: +11.9 pp, and EV loss per hand drops from 0.336 to 0.161.
- For 14b the strategy information is the big win (+18.5 pp), and the full harness is the best of all configs.
- On the 7b scenario set no difference survives the Holm correction.
- The probability tool can hurt where the strategy principles don't reach: on 14b dealt hands in those uncovered cells, accuracy falls from 55.1% to 33.1%.
- Self-check alone adds about 2 pp at most. Inside the 14b full harness it fixed 84 answers and broke 21.

### Poker: what memory does to the exploit rate (pp)

| Comparison | Station | Maniac | Rock |
| --- | --- | --- | --- |
| 7b plain → memory | −3.9 | +1.6 | +11.7 |
| 7b tools → tools_memory | −8.3 | +13.8 | +6.6 |
| 14b plain → memory | −2.5 (n.s.) | −10.6 | +27.7 |
| 14b tools → tools_memory | +1.9 (n.s.) | −7.1 | +18.6 |

- Memory helps against the rock in all four comparisons, mostly by opening more preflop (stealing). Folding to its bets actually moved the wrong way.
- It is not a general gain: against the station and maniac it helps in some comparisons and hurts in others.
- The notes themselves are right 97–99% of the time (81% for 7b tools_memory vs the rock), but the model only partly plays by them.

### Poker: bb/100 (Station / Maniac / Rock / Control)

| Setup | 7b | 14b |
| --- | --- | --- |
| plain | +310 / −1249 / −166 / −1697 | +133 / +75 / −90 / −716 |
| memory | +23 / −1360 / −80 / −1850 | +152 / −634 / −84 / −991 |
| tools | +222 / −164 / +23 / −831 | +237 / +192 / +7 / −403 |
| tools_memory | +435 / +138 / −73 / −1058 | +427 / +377 / +44 / −415 |

- Tools cut the 7b model's losses to the maniac from −1249 to −164 bb/100, and the full harness wins the most chips against the station and the maniac on both models.
- The control bot beats every setup, so no version of the model is a strong poker player.

## 4. Repo map

| Path | What's there |
| --- | --- |
| `blackjack/` | Game engine, shoe, rules, basic strategy, EV and odds |
| `agent/` | Blackjack LLM player: prompt, parser, Ollama client, harness configs, run logging |
| `poker/` | Heads-up poker on PokerKit: leak bots, prompt, parser, memory, equity |
| `analysis/` | Metrics and statistics for both games, ablation report, charts |
| `scripts/` | Command-line tools: run experiments, analyze, export demo data, the demo server, the README screenshot capture |
| `hcc/` | SLURM job scripts (the cluster's job system), submit scripts, [setup.md](hcc/setup.md) |
| `demo/` | The booth UI: `home.*`, `index.html` + `app.js` (blackjack), `poker.*`, `style.css`, and the precomputed answers `demo_data.json` and `poker_data.json` |
| `tests/` | pytest suite; `tests/js/` holds the browser end-to-end checks |
| `docs/` | Plans, results summary, report draft, methods record, ADRs (architecture decision records) in `docs/adr/`, booth checklist, [developer guide](docs/developer-guide.md), README screenshots in `docs/images/` |
| `paper/` | Milestone 2 short paper |
| `CONTEXT.md` | Glossary of project terms |
| `results/` | Final report outputs, committed: `blackjack/` (summary, tables, charts), `headline/` (headline numbers and the two main figures), `poker/` (7b) and `poker_qwen2.5-14b/` (summaries and figures). Raw poker matches (`results/poker_runs/`) are git-ignored |
| `runs/` | Raw run output. Git-ignored |

## 5. Starting the UI

The demo is on `main`.

```
git clone https://github.com/Ikuchar1/llm-casino-harness.git
cd llm-casino-harness
python3 scripts/demo_server.py
```

Stop any old demo server first: `lsof -ti :8000 -sTCP:LISTEN` prints its process id (nothing means none is running); stop it with `kill <pid>`.

The server uses only the Python standard library, so no virtual environment or `pip install` is needed, and it works offline. It prints `Demo at http://localhost:8000/`. Open that in a browser.

| Task | How |
| --- | --- |
| Full-screen **kiosk** mode (no browser bars) | Quit Chrome, then `open -a "Google Chrome" --args --kiosk http://localhost:8000` |
| A second device (e.g. a tablet) | Start with `python3 scripts/demo_server.py --host 0.0.0.0`, put both devices on the same Wi-Fi, and open the LAN address it prints |
| Port already in use | It prints `Port 8000 is busy` and the `lsof -ti :8000 -sTCP:LISTEN` command that finds the old server. Or pick another port with `--port 8001` |
| Stop it | Ctrl+C in the terminal (prints `Stopped.`) |

Running a booth (keeping the laptop awake, Do Not Disturb, recovering from problems): see [docs/booth-checklist.md](docs/booth-checklist.md).

## 6. How the UI works

### Home screen

`http://localhost:8000/` shows two halves, **Blackjack** and **Poker**, under a "Beat the AI" badge. Tap a half to open that game. Each half shows its live-board line ("Live board: Visitors X% · Plain AI Y% · Coached AI Z%", or "be the first to play"), refreshed every 10 s. Every game screen has a switcher in the top-left (house · ♠ Blackjack · ♥ Poker) to go home or straight to the other game. Leaving mid-game records nothing.

![Home screen: Blackjack and Poker halves, each with its live-board line](docs/images/ui-home.png)

### Blackjack (`/index.html`)

1. **Attract screen**: a demo hand deals and reveals on a loop under "Can you beat the AI? Tap to play". Any tap or key starts a game.
2. **Play 3 deals**, picked at random from the 330 scenarios (avoiding the last game's deals). Buttons are Hit / Stand / Double / Split (keys H / S / D / P). The hand plays out, but **only your first decision is graded** against basic strategy, the same way the model was graded.
3. **The reveal** runs by itself (about 6 s): the Plain AI's move flips over, then the Coached AI's, the basic-strategy move stamps in, and each gets ✓ or ✗. Both AIs then replay their recorded hands, the dealer finishes, and win/lose badges appear. A tap (or Space / Enter / →) speeds it up; no hint says so.
4. **Next hand** waits for you: tap it (or anywhere, or Space / Enter / →). Nothing moves on by itself. For 0.6 s after a tap that sped up the reveal, Next ignores taps and keys, so the second tap of a double tap does not skip the hand's result (a held key does not advance either). After deal 3, **See the score** shows a tally that counts up with a verdict such as "You beat the AI!".
5. **See every hand** (tap it) opens the results table: rows for You, Plain AI, Coached AI and basic strategy. Tap a row to read each AI's reasoning (with a "more" toggle), the Coached AI's first answer before its self-check, and the odds it was shown (e.g. "Odds it was shown: X% chance to bust"). An unreadable reply shows as "no move ✗".
6. **Live board**, "Who plays it best?": visitor accuracy next to the Plain and Coached AI's accuracy *on the same hands visitors played*. On the attract screen it is a centred stack: the title, the three columns, and one line, "% of first moves that match the best move · N visitors" (plus "offline, this screen only" when the server can't be reached). With 0 visitors it shows only the title and "Be the first to play". It refreshes every 15 s; the header reads LIVE, or OFFLINE.

| A decision (your move) | The reveal: both AIs' moves, the best move, and the outcomes |
| --- | --- |
| ![Blackjack decision screen](docs/images/ui-blackjack-decision.png) | ![Blackjack reveal](docs/images/ui-blackjack-reveal.png) |

### Poker (`/poker.html`)

1. **Attract screen**: a made-up hand deals over and over behind the headline. Any tap or key starts.
2. **Play 3 spots**, one per leak bot (station, maniac, rock), in random order. A **spot** is one real decision the model faced in the experiment. You see your two cards, the board, the pot, and a **stat line** about the opponent from earlier hands (e.g. "This opponent has called 45 of the 45 bets it faced so far (100%)"). The bot's name is hidden. The **hand line** (who did what on each street so far) sits in a side drawer, closed until you tap **Betting so far**. Buttons are Fold / Call (or Check) / Raise; Raise reads "Bet" when nothing is owed and "All-in" when it takes the whole stack.
3. **The reveal**, in 4 steps about 1.3 s apart (a tap skips to the end):
   1. ✓ / ✗ for you and both AIs, the reason the right move is right, and each AI's exact move ("Raise pot (32)").
   2. The bot's cards flip and the rest of the board deals out.
   3. Each AI's chip result for that hand ("won 40 chips", "lost 12 chips").
   4. The bot is named with its habit, and each AI's box shows one short line on why it chose its move. **Show reasoning** opens the full reply (for the Coached AI, its notes on this opponent first, then its reasoning and self-check reply).
4. **Next spot** waits for you: tap it (or anywhere, or Space / Enter). Nothing moves on by itself, and no hint mentions the tap-to-skip. For 0.6 s after a skip, Next (the button, a tap anywhere or a key) ignores input, so a double tap stays on the spot; a held key does not advance.
5. **See the score** gives the tally and a verdict; **See every spot** (tap it) opens the results table: your move, each AI's move with ✓ / ✗, and the bot. Tap a row for the right play, the bot's habit, and each AI's one-line why with its own **Show reasoning**.
6. **Live board**, "Who reads the opponent best?": the same layout as blackjack's, with the line "% of spots read right · N visitors", refreshed every 15 s.

A right move in poker is graded with the same exploit rules as the experiment (section 2), not by whether the hand won chips.

| A spot (your move) | The reveal, with the Coached AI's **Show reasoning** opened |
| --- | --- |
| ![Poker spot screen](docs/images/ui-poker-spot.png) | ![Poker reveal with Show reasoning open](docs/images/ui-poker-reveal.png) |

### Going idle

Each game falls back to **its own** attract screen, never to home:

| Where | Back to attract after |
| --- | --- |
| Mid-hand or mid-spot (including a reveal, or a Next button left untapped) | 120 s with no input |
| Results table or score tally (either game) | 30 s with no input |
| Poker "Connection lost" screen | 4 s, or a tap |

If the server has no data for a game, its page says "Blackjack is warming up" or "Poker is warming up" with a link home. The command that fixes it is printed only in the browser console.

![Blackjack attract screen with the live board ("Be the first to play" on an empty board)](docs/images/ui-attract-board.png)

### Presenter mode

For walking an audience through chosen hands. Nothing played in presenter mode is posted to the live board.

| | Blackjack | Poker |
| --- | --- | --- |
| Open | `index.html#presenter`, Shift+Alt+P, or the settings switch | `poker.html#presenter`, Shift+Alt+P, or the settings switch |
| What you play | Pick any deal from a search box or a strategy-chart grid (or Random); "Next deal" reopens the picker; "See results" ends the run. Escape reopens the picker | The 15 presenter picks (5 per bot) from [docs/poker-presenter-picks.md](docs/poker-presenter-picks.md), in order. The header reads "Presenter · Pick N of 15". Tap **Next pick** to move on |
| At the end | Results table with "Back to presenter" | Score and results table with **Start over** (from pick 1) and **Exit presenter** |
| Exit | The exit button, Shift+Alt+P again, or the switch | **Exit presenter**, Shift+Alt+P again, or the switch |

Opened with `#presenter` or Shift+Alt+P, presenter mode never idles out. Turned on from the settings switch (which a visitor could find), it idles back to attract after 120 s with no input, like a normal game. For the Dec 8 talk, open `#presenter`.

### Settings, reset and archives

The **settings popup** opens from the faint gear in the bottom-right corner: a mouse click opens it, but on a touch screen you must hold it for 1.5 s (so a visitor's tap does nothing). Shift+Alt+S also opens it. Right-click / long-press menus are turned off.

- Blackjack settings: the presenter switch and **Reset live board** (tap twice within 4 s).
- Poker settings: the presenter switch only. To reset the poker board, run `curl -X POST -H 'Content-Type: application/json' -d '{}' http://localhost:8000/api/poker/reset`.

A reset deletes nothing. The server renames `demo/visitor_results.jsonl` (or `demo/poker_visitor_results.jsonl`) to `...<YYYYmmdd-HHMMSS>.jsonl` and the board starts from zero. To bring old results back (blackjack shown; poker is the same with `poker_visitor_results`):

1. Stop the server.
2. If a new `demo/visitor_results.jsonl` exists (games played since the reset), add it to the archive first: `cat demo/visitor_results.jsonl >> demo/visitor_results.<stamp>.jsonl`.
3. Rename the archive back: `mv demo/visitor_results.<stamp>.jsonl demo/visitor_results.jsonl`.
4. Start the server again.

These files are git-ignored and never served.

### Where the data comes from

The demo **never calls a model live**. Every AI answer was recorded earlier and is replayed:

- Blackjack (`demo/demo_data.json`): `qwen2.5:7b` playing all 330 scenarios as Plain AI and Coached AI. These came from **Mac runs**, not the final HCC runs, so a few answers may differ from the numbers in section 3.
- Poker (`demo/poker_data.json`): the final HCC `qwen2.5:7b` runs (seed 2026, `plain` vs `tools_memory`), a fixed random sample of 100 spots per leak bot plus the 15 presenter spots. The answers stay on the server; the page learns them only at the reveal.

## 7. For developers

Install, tests, Mac smoke runs, HCC runs, analysis commands, pinned versions, where outputs land, and the demo's export scripts, endpoints and browser tests are in **[docs/developer-guide.md](docs/developer-guide.md)**.

Quick start:

```
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m pytest -q        # no Ollama needed
```

Deeper background: [docs/methods-record.md](docs/methods-record.md) (exact methods), [docs/ablation-plan.md](docs/ablation-plan.md) and [docs/poker-plan.md](docs/poker-plan.md) (design), [hcc/setup.md](hcc/setup.md) (cluster setup).
