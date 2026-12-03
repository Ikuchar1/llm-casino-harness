# Methods record (work since 2026-11-22)

This is a factual record of what was built and decided after Milestone 2. It is source material for the final paper's Methods section and for the slides. Each item cites a commit or a file. It contains no results except the Mac/HCC check, the HCC v3 blackjack reference runs, and the Mac poker pilot, which is exploratory and labelled as such.

Range covered: `git log 1cfcd95..219274a`. Where a reason says "not recorded", the commit or plan describes the change but not why it was made.

---

## 1. Blackjack since 2026-11-22

### 1.1 The ablation

- Six configs: `baseline`, `prob`, `prob_strat`, `prob_strat_self`, `strat` and `self` (agent/config.py; 70d88b7). Each config switches on a subset of three components: the probability tool, the strategy principles and self-evaluation.
- There are 12 runs, six configs on each of two models (qwen2.5:7b and qwen2.5:14b). Each run is 1,000 natural hands at seed 2026 plus the 330-cell scenario set. Temperature is 0, the Ollama seed is 42 and num_predict is 400 (docs/ablation-plan.md; a778b0d; `DEFAULT_OPTIONS` in agent/ollama_client.py).
- Tests: McNemar's test on paired first decisions, with Holm's correction across comparisons. Natural-hand and scenario runs are never pooled (docs/ablation-plan.md).
- Tooling: compare_runs.py (b092a3c), and pairing refuses runs whose stacks don't match (3072447). Config comparison is in 13e54a7 and the ablation report pipeline in 73bb70d.

### 1.2 Probability tool (`prob`)

- The tool is blackjack/odds.py (70d88b7). Its block starts with the header "Odds (worked out from the cards left in the shoe):" (`ODDS_HEADER`, agent/prompt.py:29). It gives:
  - the chance of busting on one hit;
  - the dealer's final-total distribution, labelled "(no blackjack)" under a 10 or ace upcard;
  - win/push/lose if standing now.
- The odds are exact, computed from 6 decks minus the visible cards.
- The tool deliberately gives no per-action EV (expected value), because the largest EV would simply be the answer (docs/ablation-plan.md).
- In split hands, the odds now also remove the other split card from the shoe (8fe820b).

### 1.3 Strategy principles (`strat`)

- agent/strategy_info.py, `STRATEGY_INFO_VERSION = "strategy-info-v1"` (d46dd42; wired into the prompt in 8fe820b). The principles are appended to the system prompt after one blank line.
- The block, verbatim (the output of `principles_block()`):

```
Strategy principles (these cover many hands but not all of them). The hard and soft rules apply only when you are not holding a pair you can split; pairs have their own rules.
1. Always split aces and 8s.
2. Stand on hard 17 or more. Never split 10s: stand on any two 10-value cards.
3. With hard 13 to 16, stand against a dealer 2 to 6 and hit against a dealer 7 to ace.
4. With hard 12, stand against a dealer 4 to 6 and hit against a dealer 2, 3 or 7 to ace.
5. Always hit a hard 8 or less.
6. With hard 10 or 11, double (or hit if doubling is not allowed) when your total is higher than the dealer's upcard, counting the dealer's ace as 11; otherwise hit. Never split 5s: play a pair of 5s exactly like hard 10.
7. Stand on soft 19 or more.
8. With soft 17 or less, hit against a dealer 7 to ace.
```

- Each principle has a machine-checked rule that agrees with basic strategy on every cell it covers.
- Together they cover 225 of the 330 scenario cells: hard 140/150, soft 45/80, pairs 40/100 (d46dd42; tests/test_strategy_info.py). The principles are partial by design, so the model still has to reason about the uncovered cells.

### 1.4 Self-evaluation (`self`)

- `SELF_EVAL_VERSION = "self-eval-v2"` (129b149; agent/prompt.py). The same conversation continues with one of two generic re-checks:
  - After a valid first answer (`RECHECK_PROMPT`): "You chose {first_action}. Before you commit, re-check that choice against the rules and your cards. Briefly explain your re-check, then give your final answer as a final line of exactly the form `ACTION: <one of the legal actions>`."
  - After an invalid first answer (`RECHECK_PROMPT_INVALID`): "Your reply did not contain a valid action. Re-check the rules and your cards. Briefly explain your re-check, then give your final answer as a final line of exactly the form `ACTION: <one of the legal actions>`."
- The final answer is graded. If the second reply is invalid, the first answer is kept, so a decision is invalid only when both replies are. A valid second reply rescues an invalid first one (agent/llm_player.py docstring; 8fe820b).
- v1 asked for no explanation, and the model replied with bare ACTION lines (eval_count 4). v2 asks for a brief re-check first (129b149).

### 1.5 Prompt and parser versions

- `PROMPT_VERSION = "baseline-v3"` (agent/prompt.py; 485ac5b). v3 adds the peek line "Dealer checked for blackjack: no blackjack." under a 10 or ace upcard. (v1→v2 was the earlier reasoning-format fix.)
- Format instruction: "First explain your reasoning in two or three sentences. Then end your reply with a final line of exactly the form `ACTION: <one of the legal actions>`."
- `PARSER_VERSION = "parser-v2"` (agent/parser.py; introduced in 1cfcd95, the base of this range; PROGRESS.md, 2026-11-22). It is the version all final runs use.
  - Two ACTION markers on one line, or "hit or stand", now count as conflicting (invalid).
  - The fullwidth colon is accepted.
  - A reply cut off before its marker is `truncated_no_action`.

### 1.6 Pinned HCC setup (ADR 0002)

- docs/adr/0002 (a778b0d): every final run is on UNL HCC Swan with `--constraint=gpu_p100` and the module `ollama-gpu/0.15` (server 0.15.6). The Mac is for development and smoke tests only.
- Changing the GPU, the Ollama version or the model digest means rerunning every config.
- Run metadata records the hostname, GPU and SLURM job id (485ac5b).
- Time limits: 8 h per blackjack job, 16 h for the two 14b self-evaluation configs (hcc/setup.md). The Swan gpu partition allows up to 7 days (6a47558; hcc/setup.md).
- Pinned software: Python 3.11 in the HCC environment, `pokerkit==0.7.8`, `requests==2.34.2`, `matplotlib==3.11.2`, `pytest==9.2.0` (README.md, "Pinned versions"; requirements.txt).

### 1.7 Mac vs HCC finding (the reason for ADR 0002)

From MILESTONE3_NOTES.md, 2026-11-22. Setup: the same 20 hands, seed 2026, baseline-v2, temperature 0, Ollama seed 42.

- Mac (Ollama 0.35.0, Metal) vs HCC (0.15.6, CUDA):
  - 9 of 22 comparable first actions differ, and only 1 of 22 replies is byte-identical.
  - Accuracy is 50.0% (11/22) on the Mac vs 55.6% (15/27) on HCC.
  - The cause is confounded: the Ollama version and the hardware both differ.
- HCC vs HCC on a P100: 27/27 replies are identical (qwen2.5:7b model digest 845dbda0ea48). The pinned setup is reproducible.
- Speed: about 2.3 s per decision on HCC vs 3.7 s on the Mac.
- Takeaway for the paper: "deterministic" settings (temperature 0, a fixed seed) are reproducible only on a fixed software and hardware stack.

### 1.8 HCC baseline-v3 reference runs

From MILESTONE3_NOTES.md. Both the prompt (v2→v3) and the machine changed from Milestone 2, so these numbers are not directly comparable to the Milestone 2 baseline.

| Run | Correct | 95% CI | Invalid | EV loss per decision |
|---|---|---|---|---|
| Natural hands | 506/1240 (40.8%) | 38.1–43.6 | 6 | 0.322 |
| Scenarios | 149/330 (45.2%) | 39.9–50.6 | 0 | 0.230 |

---

## 2. Poker design: the 14 decisions

Source: docs/poker-plan.md (plan in 34ca079). Reasons are the plan's own; where the plan gives none, the row says so.

| # | Decision | Reason |
|---|---|---|
| 1 | Poker is added to test memory: does it help the model exploit a leak bot? | Blackjack has no opponent to learn about (the plan's stated purpose). |
| 2 | Memory is evidence-gated opponent notes (option C, made safe) | The plan points to its "Memory" section; decision 14 says the tally plus gating prevents forced personas. |
| 3 | Four bots: calling station, maniac, rock and a no-leak control. Heads-up, one bot per match; the bots never play each other | The control checks whether memory invents a habit that isn't there. |
| 4 | The exploit rate is the main metric. bb/100 (big blinds won per 100 hands) is secondary | Raw heads-up variance is about ±80 bb/100 at 1,000 hands. Scoring is in section 6. |
| 5 | Duplicate dealing: each deck is dealt twice with the seats swapped, using the same seeds across setups and models. No AIVAT | Differences then come from the harness, not the cards. AIVAT, a variance-reduction estimator, needs the opponent's action probabilities plus value estimates; the research note marks that burden as its own inference (docs/research/poker-eval-methods.md, finding 8). |
| 6 | 100bb stacks, reset every hand, alternating button | Nobody busts, and every hand is scored on its own. |
| 7 | 2x2 setups, {plain, full tools} x {memory off, on}. All 4 setups x 4 bots on qwen2.5:7b first (16 matches); 14b is the stretch goal | Reason not recorded. The plan says this revises decision 1: the main question is still memory, measured with and without the other tools. |
| 8 | 1,000 hands per match (500 decks x 2) | Cost: about 4 calls per hand x about 3 s, so 3–4 h per match and about 55–65 GPU-hours for the 16 matches on 7b. |
| 9 | Deterministic bot scripts with one fixed bet size (2/3 pot) | Reason not recorded in the plan. poker/bots.py: no hidden randomness, so duplicate dealing deals both seats the same spots. The rules as coded are below. |
| 10 | The full table is a showcase only, with no statistics | Duplicate dealing would need 5 rotations per deck, wins can't be attributed to one habit, and memory would have to track 4 opponents at once. |
| 11 | Slumbot is a late stretch goal | It has no habit to learn, it runs through an external HTTP API (so no duplicate dealing, and noisy), and it is an outside dependency during HCC runs. Later skipped (section 6). |
| 12 | A fixed action menu: fold, check/call, raise half pot, raise pot, all-in, with sizes clamped to PokerKit's min/max raise. An unreadable answer gives check, or fold when check isn't legal. Every fallback and clamp is logged and reported per setup | A setup that inflates fallbacks is a confound. |
| 13 | Build order: the blackjack HCC runs first (due 2026-11-29); then (1) the core loop (PokerKit, 4 bots, duplicate dealing, menu, logging), (2) memory and plain vs plain+memory on 7b (the headline result), (3) the full tools and the other half of the 2x2, which is cut if time runs short | Dates: the presentation is 2026-12-08, so the plain-vs-memory results should be in by about 2026-12-06; the final report is due 2026-12-16. |
| 14 | Prediction-error scoring is skipped | The tally plus threshold gating already prevents forced personas, so it isn't worth the build time. |

### Bot rules as coded (poker/bots.py)

Bots get two extra bot-only sizes on their menu: one fixed bet of 2/3 pot (raised to the min raise when 2/3 pot is below it), plus the min raise.

- **Calling station** never folds and never raises: it always checks or calls, all-ins included.
- **Maniac** never folds. With no bet to face it bets 2/3 pot. Facing a bet (the big blind counts as one) it min-raises. Once the street has seen 3 bets and raises from either player (`RAISE_CAP`, blinds not counted), it only calls.
- **Rock** is "strong" preflop with TT+ and AQ+ (AQs, AQo, AKs, AKo), and postflop with top pair or better (`_has_top_pair_or_better`):
  - a hole card pairs the highest board card, or a pocket pair is above the board;
  - or trips or better that beat what the board alone makes;
  - or two pair with both pairs made by the hole cards.
  - A lower pair on a paired board (JJ on A-A-5) does not count.
  - With a strong hand it bets or raises 2/3 pot, or calls. With a weak hand it checks when it can and folds only to a bet.
- **Control** (no leak, not GTO): equity against a random hand by Monte Carlo (500 samples, seeded from a SHA-256 of the cards). It raises 2/3 pot above 0.65 equity, and calls when equity is at least the pot odds; otherwise it checks or folds. When checked to, the same hash picks about 5% of spots to bet 2/3 pot regardless (`BLUFF_SHARE`).

### Run parameters (poker)

- Game: blinds 1/2, 200-chip (100bb) stacks, both reset every hand, the button alternating (poker/engine.py:23-25; the system prompt).
- Deck seeds: 500 per match, drawn one after another from `random.Random(2026)`, with duplicates skipped (`match_seeds`, poker/runner.py:86). Each seed is dealt twice with the seats swapped (hcc/poker_run.sbatch: `PAIRS=500`, `SEED=2026`).
- Model options: temperature 0, Ollama seed 42, num_predict 400 (`DEFAULT_OPTIONS`, agent/ollama_client.py, shared by poker/llm_player.py). qwen2.5:7b digest 845dbda0ea48 (also recorded in the pilot's metadata.json).
- HCC time limits for qwen2.5:7b: 8 h plain, 12 h memory, 24 h tools, doubled for 14b (hcc/submit_poker.sh:32, 93-102; 89654d5, 2e44547). The tools setups are opt-in (4d506c2).
- Resume guards: a match refuses to resume after a change of model digest, Ollama version (1c46c66), memory version (41e7b27), prompt or parser version, or tool version (75f31a6).

### Memory design (poker/memory.py)

- **Hold-back of the twin deal.** Duplicate dealing deals each seed twice, so the first deal would show the model the board (and maybe its own cards) of the deal still to come. `MemoryState.observe()` therefore holds the first deal of a pair back and commits both hands to the tally and the recent hands only once the second deal arrives (poker/memory.py, `MemoryState`).
- **Rewrite schedule.** A rewrite is due each time the committed hands pass another multiple of 5 (`REWRITE_EVERY`). Because pairs commit two hands at a time, rewrites come after 6, 10, 16, 20, ... committed hands (`MemoryState.due`). Each rewrite sees the tally plus the last 5 committed hands (`RECENT_HANDS`), and keeps at most 3 hypotheses (`MAX_HYPOTHESES`) in 100 words of hypothesis text (`WORD_BUDGET`).
- **Gating** (`status_for`, poker/memory.py:335-340; constants at 325-330): a read is CONFIRMED when its supporting count is at least 20 for a preflop or showdown key (`HAND_FREQUENCY_THRESHOLD`) or at least 8 for any other key (`LEAK_THRESHOLD`), and the count against it is at most 0.2 x the count for it (`MAX_AGAINST_SHARE`). Otherwise it is TENTATIVE.
- The tally is built from the model's own view of the hands and never uses the opponent's folded hole cards (d6d8d0b).
- The notes block shown in a decision prompt is capped at 1,200 characters (`NOTES_BLOCK_CHAR_CAP`).

---

## 3. Version history

Every version string is logged with each run and checked on resume. A run refuses to resume under a different version (41e7b27 for memory, 75f31a6 for equity).

| Component | Version string | Change | Reason | Commit(s) |
|---|---|---|---|---|
| Memory | (none; v1) | Initial design: tally, rewrite every 5 hands, gated reads. Runs before 41e7b27 carry no memory_version | Decision 2 | b02df0e, 29d5d8a, ca67493, d6d8d0b, 77ca5d0, f60c1dd; review fixes 44d5311 |
| Memory | memory-v2 | The tally lists only the dominant side of each complementary pair; `MEMORY_VERSION` added, with a resume refusal | Reason not recorded | 3a95da3, 41e7b27 |
| Memory | memory-v3 | Each key is a ready-to-copy "key K \| for N \| against M" line, and the previous notes show current counts | Reason not recorded | a13b1fd |
| Memory | memory-v4 | A read citing an unlisted key (the minority side, a 0/0 key, or faced_bet.call unless calling is the most common answer) is dropped as `unlisted_key` | A smoke-run read cited faced_bet.fold for the station, a key the tally didn't list (tests/test_poker_memory.py:379) | d51a760 |
| Memory | memory-v5 | The harness writes every notes line. The decision prompt shows only the evidence sentence and status, e.g. "- folded when facing a bet 14 of 20 times — TENTATIVE". The model's own text is logged only, and duplicate-key reads are dropped. Chosen by Ian, 2026-11-27 | In a v4 smoke run, qwen2.5:7b wrote "never folds to bets" on faced_bet.fold at 10/1 against the rock, the opposite of its evidence. The gate checked the key and counts but not the wording (logged only; tests/test_poker_memory_metrics.py `SMOKE_READS`; docs/poker-plan.md) | plan 93cd123; 1cbbd22, 8d1b38b, 9854b25, 3277259, 7b9fc2c |
| Parser | poker-parser-v1 | Tries JSON, then the ACTION line, then loose matching. Synonyms are mapped; unparseable is kept separate from off-menu | Decision 12 | 9eb7dab |
| Parser | poker-parser-v2 | A menu number counts only alone or before "." or ")", and a name after it must agree. The loose step applies only to a lone last line. A cut-off reply is `truncated_no_action` | Reason not recorded; the tests show "1/2 pot", "3-bet" and action words in free text are no longer read as answers (tests/test_poker_parser.py) | ab5c27e |
| Parser | poker-parser-v3 | A bare or sized raise the menu doesn't name is clamped to the nearest legal raise (or to the call when no raise is legal), instead of unparseable→fold | qwen2.5:7b answered "raise_to_178" on the river facing a raise to 178, with menu fold / call 112 / all_in 182. It fell back to a fold; now it becomes all_in (tests/test_poker_parser.py:56) | a7a67a1 |
| Parser | poker-parser-v4 | A raise to N at or below the street total faced is clamped to the call (or the check) | The big blind facing a raise to 6 answered "raise_to_6". v3 would have turned that into a raise; v4 logs "raise_to_6 -> call (at or below the bet faced)" (tests/test_poker_parser.py:67) | 5fd82cb |
| Prompt | poker-v1 | Initial poker decision prompt | – | 1500221 |
| Prompt | poker-v2 | Asks for the exact menu name. Bets use raise_* names ("never bet"). Adds an example line | Reason not recorded | c6a2d6c |
| Prompt | poker-v3 | Each description follows the exact name, with no bare "bet" or "raise", e.g. "raise_half_pot - your total this street becomes 6 chips (half the pot)" | Reason not recorded; a test shows a poker-v2 run is refused on resume | 50577e0 |
| Prompt | poker-v4 | A call that uses all the remaining chips says so, e.g. "call - put in 74 more chips to match (all your chips)". In the same commit, a raise or all_in answered when no raise is legal (one player all-in) is applied as the call, clamped and not a fallback | Reason not recorded | 7b5054a |
| Prompt | poker-v5 | Notes header: "Your notes on this opponent from earlier hands (each read is counted by the harness from what you saw):". Prompts without notes are byte-identical to v4 | Goes with memory-v5 | 8d1b38b |
| Tool | equity-v1 | Monte Carlo equity and pot odds (section 4) | Tools setup | 3ad8fd0 (module), 4a25f89 (wired), 75f31a6 (version recorded) |
| Tool | preflop-chart-v1 | Heads-up starting-hand chart (section 4) | Tools setup | 6b3e0c2 |
| Tool | poker-self-check-v1 | Re-ask and play the second answer (section 4) | Tools setup | 4036f4c; fixes 8750258 (flips compare applied actions), 31545d3 (flags use the applied action), da66a94, f6fb59e, 91fd568 (off-menu but applied names) |
| Metrics | (none; v1) | The exploit rate: a spot of any targeted habit is right when it moved every such habit the target's way, with a seed-pair bootstrap interval. Definitions in section 6 | Primary metric | a75a702 |
| Metrics | poker-metrics-v2 | Station weak-hand and rock fold rules redefined (section 6); `METRICS_VERSION` written to summary.json and comparison.json, and `--holm` refuses mixed versions | Ian's analysis decisions, 2026-11-29 | 14a779b |
| Metrics | poker-metrics-v3 | Maniac: a fold with equity < 0.30 (`BLUFF_EQUITY`, the station's weak-hand cutoff) facing its bet or raise is right; under v2 every fold was wrong (section 6). `--holm` refuses v2 comparisons | Ian, 2026-11-30: folding pure air to a big bet is correct even against a maniac; exploiting it means calling down lighter, not calling with air; the v2 rule was set before any HCC data existed | fe9632e |

---

## 4. Poker tools design

The "full tools" setups add all three tools at once. The tool blocks are part of the decision prompt.

### 4.1 Equity (poker/equity_info.py, equity-v1)

- Monte Carlo with `EQUITY_SAMPLES = 2000`: "about 30 ms a decision, standard error under 1.2 percentage points".
- Seed rule: the seed is the first 8 bytes of SHA-256("equity-info|" + sorted hole cards + "|" + board). The same spot always shows the same number, in every setup and on every rerun.
- The opponent is treated as a random hand. Header: "Equity (worked out by the harness by simulation, treating the opponent's cards as a random hand, not as the hands this opponent actually plays):". The equity is therefore not tuned to the bot, and adjusting for the opponent is left to the model and its memory.
- Pot odds = to_call / (pot + to_call), shown as "- Pot odds: calling X chips makes the pot Y chips, so the call breaks even at Z% equity." With nothing to call: "- Nothing to call: checking costs no chips."
- This is separate from the analysis's equity (500 samples, its own seed; section 6).

### 4.2 Preflop chart (poker/preflop_chart.py, preflop-chart-v1)

- It covers all 169 starting-hand classes, in four spots:
  - **open** (button): raise about 62% of hands or fold, with no limping;
  - **vs_limp**: raise 77+, A9s+, ATo+, KTs+, KQo and QJs, else check;
  - **vs_raise**: re-raise 99+, ATs+, AQo+ and KQs, and call a wide range (about 44% defend);
  - **vs_reraise**: raise QQ+ and AK; call 77–JJ, AQ, AJs and KQs.
- Sources cited in the module: Tipton 2012; Sklansky & Miller 2006; Chen & Ankenman 2006. The chart is not solver output and is not tuned to the bots.
- The chart is preflop only. Header: "Preflop chart (a simple, standard heads-up starting-hand chart; it ignores this opponent's habits and says nothing after the flop):". Line: "- Your hand: X. Spot: …. Chart play: …".

### 4.3 Self-check (poker/self_check.py, poker-self-check-v1)

- After the first answer, the harness re-asks with one of two generic prompts:
  - After a usable first answer: "You chose {first_action}. Before you commit, re-check that choice against your cards, the board, the pot and the numbered list. Briefly explain your re-check, then give your final answer as …".
  - When the first answer named nothing the engine applies: "Your reply did not name an action from the numbered list. Re-check your cards, the board, the pot and the numbered list. Briefly explain your re-check, then give your final answer as …".
- The second answer is played when it is usable. Otherwise the first answer stands (`final_choice`).
- A flip is counted by comparing the applied actions (after parsing and clamping), not the raw text (8750258).
- `flags()` marks a free fold, a call at least 10 points below pot odds, and a fold with at least 70% equity. The flags have been logged for analysis and never shown to the model since 4036f4c; 31545d3 made them use the applied action.

### 4.4 What the model is never shown

- The self-check flags.
- The bot's name or type. The heads-up prompt says "opponent", and the table demo says "Seat N" (poker/table.py:107).
- The opponent's folded hole cards. They are not in the prompt or in the memory tally (d6d8d0b).
- Its own read text, since memory-v5. It sees only the harness-written evidence lines (8d1b38b).
- The deal still to come in a duplicate pair (the hold-back, section 2).
- Any history from earlier hands except the notes block (poker/prompt.py docstring).
- In blackjack, any per-action EV (section 1.2).

### 4.5 Exact prompt texts

The poker system prompt (`build_system_prompt()`, poker/prompt.py, poker-v5), verbatim:

```
You are playing heads-up no-limit Texas Hold'em against one opponent.

Rules:
- Blinds are 1/2: the button posts the small blind of 1 chip, the other player posts the big blind of 2 chips.
- Both players start every hand with 100 big blinds (200 chips). Stacks are reset each hand, so every hand is scored on its own.
- The button alternates every hand. The button acts first before the flop and last after it.
- You get two hole cards; five board cards are dealt (flop 3, turn 1, river 1). The best five-card hand from your two cards and the board wins at showdown.
- Cards are written rank then suit: A K Q J T(=10) 9-2, and c d h s for clubs, diamonds, hearts, spades.
- "Raise to X" (or "bet X") means your total bet on this street becomes X chips.

First explain your reasoning in two or three sentences. Then end your reply with a final line of exactly the form `ACTION: <action name>`, using the exact action name of one item in the numbered list. To bet or raise, answer with raise_half_pot, raise_pot or all_in, never "bet". For example: ACTION: raise_half_pot
```

The memory rewrite system prompt (`REWRITE_SYSTEM_PROMPT`, poker/memory.py): "You keep short, evidence-based notes about a poker opponent. Answer only with hypothesis lines in the exact format the user asks for."

The rest is built per decision. Print these functions rather than copying them by hand:
- the decision prompt layout: `build_user_prompt`, `history_lines`, `menu_lines`, `notes_block` and `tools_block` (poker/prompt.py);
- the rewrite user prompt: `build_rewrite_prompt` (poker/memory.py).

Each run's metadata.json also stores the rewrite system prompt (`rewrite_system_prompt`).

---

## 5. Mac poker pilot (exploratory; superseded by the HCC runs)

**Not a result.** The pilot was a 50-pair smoke run on a Mac, which ADR 0002 rules out for final numbers. The HCC runs supersede it. Use it only to describe what the pilot suggested.

- Files: results/poker_pilot_mac/, copied from the pilot's scratch folder. It holds each match's metadata.json, the memory runs' memory.jsonl, the original analysis and compare outputs (summary.json/csv, comparison.json), the poker-metrics-v2 re-score in v2/, the run logs, the scratch exploit.py and its outputs (exploit_station.txt, exploit_rock.txt), and the run scripts. The hand and decision logs are not copied. Absolute paths in the logs and scripts were rewritten to `results/poker_pilot_mac` and `.`.
- Setup: qwen2.5:7b, seed 2026, 50 pairs (100 hands) per match. Plain vs memory, against the calling station and the rock.
- Code and stack per match (each metadata.json, `git_commit`, `sessions[].git_commit` and `ollama_version`):

| Match | Commit(s) | Ollama |
|---|---|---|
| plain_calling_station | 5fd82cb | 0.35.0 |
| memory_calling_station | 89654d5-dirty, resumed at 2e44547-dirty | 0.35.0 recorded |
| plain_rock | 6a47558 (clean) | 0.40.19 |
| memory_rock | 6a47558 (clean) | 0.40.19 |

  - The station and rock pairs therefore ran on different Ollama versions.
  - The resumed station-memory session most likely ran on 0.40.19, since the rock runs recorded that version 17 minutes later. At the time, a resume kept the first session's ollama_version and sessions didn't record their own, so the file can't confirm it. Since 1c46c66, a resume refuses an Ollama change.

### Which definitions produced the pilot's numbers

There are two scorings of the same pilot runs. Use the re-score; the original is kept for the record.

- **Original scoring (old definitions).** analysis/poker_metrics.py at a75a702 (poker-metrics v1, no version string). The pilot's analysis ran 16:20–16:41 on 2026-11-29; a75a702 was committed at 16:09 and 14a779b at 17:14. Files: results/poker_pilot_mac/analysis/, compare_station/, compare_rock/ and their .log files.
  - Exploit rates come from `exploit_spots` at a75a702. Under v1, the **station** spots were every postflop bet or raise (right when equity ≥ 0.30) plus every postflop decision with equity ≥ 0.60 and a raise on the menu (right when it bet or raised). A weak-hand check was not a spot; 271 bets plus 4 strong non-bets gives the 275. The **rock** spots were every unopened preflop decision (right when it raised) plus every decision facing a bot bet or raise (right when it folded, with no equity condition).
  - The paired exploit differences (−0.014, +0.080) and the "nobluff", "foldweak" and "steal" splits come from the scratch exploit.py (exploit_station.txt, exploit_rock.txt), not from the official `--compare`, which was added later (646f928, 17:15).
  - The memory metrics and habit differences predate 5a98a1e (station habit keys include preflop.no_raise and preflop.vpip), 4f2b084 (polarity heuristic), ba36d1d and caaa7ed (lock-in), and b6e4481 (seed-pair bootstrap instead of Newcombe).
- **Re-score (poker-metrics-v2).** Files: results/poker_pilot_mac/v2/.
  - compare_calling_station/, compare_rock/ and holm/holm.json were written at 19:21 on 2026-11-29, after 53d54e6 (19:20), the last analysis commit then. Each records `metrics_version: poker-metrics-v2`. The two comparison.json files and holm.json were rewritten after a809e2b to add `model`, `model_digest`, `partial` and `m`; the numbers are unchanged.
  - v2/analysis/summary.json and summary.csv (the four runs together; source of the re-scored memory metrics) were written at 19:23, after e3e2a2e (19:21), the last analysis commit then.
  - The run files and code were not rerun; only the analysis changed.

### Pilot numbers: original vs re-score

Exploit rate, the primary metric (memory − plain; seed-pair bootstrap, 10,000 resamples):

| | Original (v1, a75a702 + scratch exploit.py) | Re-score (poker-metrics-v2) |
|---|---|---|
| Station plain | 80.0% (220/275) | 66.9% (111/166) |
| Station memory | 78.6% (228/290) | 64.0% (110/172) |
| Station diff | −1.4 pts [−4.7, +1.4], p 0.360 | −2.9 pts [−8.7, +2.2], p 0.285, 48 pairs; Holm p 0.370 |
| Rock plain | 66.7% (44/66) | 66.7% (44/66) |
| Rock memory | 74.6% (50/67) | 74.6% (50/67) |
| Rock diff | +8.0 pts [−4.0, +20.9], p 0.185 | +8.0 pts [−4.0, +20.9], p 0.185, 50 pairs; Holm p 0.370 |

- The station's rates fell because v2 drops medium-equity bets (0.30–0.60) as spots and adds weak-hand checks as spots (section 6).
- The rock's numbers are unchanged: every facing-bet spot in the pilot had equity below 0.60, so the v2 fold rule (fold below 0.60) agreed with v1 (any fold is right) on every spot (coordinator's note; the identical counts are in holm.json).
- The 48 station pairs are what holm.json and comparison.json report as `pairs` for the exploit difference; the match itself has 50.
- Holm here adjusts across the 2 bots the pilot ran, not the 3 of the full design (`--holm ... --partial`; holm.json records `partial: true`, `m: 2`).

Memory metrics (memory runs only):

| | Original | Re-score (v2/analysis/summary.json) |
|---|---|---|
| Station contradicted reads | 2/58 (3.4%) | 2/58 (3.4%) |
| Station correct reads | 376/397 (94.7%) | 376/397 (94.7%) |
| Station lock-in | 0 of 9 reads | 0 of 9 reads |
| Rock contradicted reads | 5/42 (11.9%) | 5/42 (11.9%) |
| Rock correct reads | 54/68 (79.4%) | 54/68 (79.4%) |
| Rock lock-in | 1 of 4 reads | 0 of 4 reads |

Habit differences, memory − plain (secondary, uncorrected):

| | Original | Re-score (seed-pair bootstrap) |
|---|---|---|
| Rock preflop open rate | +18.0 pts [+5.8, +31.1] (Newcombe) | +18.0 pts [+8.0, +30.0], p 0.0004 |
| Rock fold to bet | 25.0% (4/16) → 5.9% (1/17) | −19.1 pts [−50.0, +4.8], p 0.13, 7 pairs |
| Station bluff rate | 18.8% → 20.8% | +2.0 pts [−0.3, +5.0], p 0.10 |
| Station value-bet rate | 96.2% → 98.1% | +1.9 pts [−2.6, +6.7], p 0.35, 39 pairs |

Unchanged by the re-score:

| | Station plain | Station memory | Rock plain | Rock memory |
|---|---|---|---|---|
| bb/100 | 352.0 | 254.5 | −29.5 | 107.0 |
| Fallback rate | 0% | 0% | 0% | 0% |
| Parse status | ok 388 | ok 397 | ok 73, off_menu 1 | ok 64, off_menu 4 |
| s/decision | 10.77 | 15.48 | 6.75 | 7.44 |

- bb/100 difference, memory − plain: station −97.5, rock +136.5. The original intervals were mean ± 1.96 SE (station [−493.5, +298.5]); the re-score's bootstrap gives station [−505.0, +288.0], p 0.61, and rock [−302.0, +652.5], p 0.54.

Sources: the files named above, all in results/poker_pilot_mac/.

### Pilot 2 re-score (poker-metrics-v3, 2026-11-30)

Pilot 2 (qwen2.5:7b vs the maniac and the control, plain and memory, 50 pairs, seed 2026; results/poker_pilot_mac/pilot2/) was scored at poker-metrics-v2. It was re-scored from its existing logs at fe9632e, with no model run: compare_maniac from the pilot 2 runs, compare_calling_station and compare_rock re-run from the pilot 1 runs (`--holm` refuses v2 comparisons), then `--holm` over all 3 leak bots. Files: results/poker_pilot_mac/pilot2/v3/. The v2 files in pilot2/ are left as they were.

| Exploit rate, memory − plain | v2 (pilot2/holm/holm.json) | v3 (pilot2/v3/holm/holm.json) |
|---|---|---|
| Maniac plain | 90.4% (263/291) | 92.8% (270/291) |
| Maniac memory | 91.4% (267/292) | 93.2% (272/292) |
| Maniac diff | +1.1 pts [−2.8, +5.0], p 0.585, 50 pairs; Holm p 0.585 | +0.4 pts [−3.2, +3.9], p 0.820, 50 pairs; Holm p 0.820 |
| Station diff | −2.9 pts [−8.7, +2.2], p 0.285; Holm p 0.570 | unchanged; Holm p 0.570 |
| Rock diff | +8.0 pts [−4.0, +20.9], p 0.185; Holm p 0.555 | unchanged; Holm p 0.555 |

Qualitative findings (they hold under both scorings):

- **Against the station, memory changed little.** The model already value-bet nearly every strong hand without memory, and its bluff share stayed about the same, even though bluffing a station is the leak to avoid. Neither the exploit rate nor bb/100 moved beyond noise at 100 hands.
- **Against the station, the memory itself worked.** faced_bet.continue was CONFIRMED at 19/0 at the first rewrite, 94.7% of reads were correct and 2/58 were contradicted.
- **Against the rock, memory changed preflop play.** Opens and steals went from 80.0% (40/50) to 98.0% (49/50). Folding to the rock's bets dropped from 4/16 to 1/17. That moves the wrong way, since folding weak hands to a rock's bet is right here, but the counts are tiny (7 pairs).
- **Against the rock, the reads were less stable.** faced_bet.fold was CONFIRMED at the fourth rewrite (10/2), then fell back to TENTATIVE at the fifth (11/8). preflop.no_vpip was CONFIRMED from the fifth rewrite on. 5/42 reads were contradicted, and 79.4% were correct.
- **No fallbacks.** 5 rock answers (1 plain, 4 memory) named an off-menu action, which the engine still applied.

---

## 6. Analysis decisions (Ian, 2026-11-29)

Recorded in docs/poker-plan.md, "Analysis (decided 2026-11-29)" (219274a). Implemented in analysis/poker_metrics.py (`METRICS_VERSION = "poker-metrics-v2"`, 14a779b) and scripts/analyze_poker.py. The maniac rule was changed on 2026-11-30 (`poker-metrics-v3`, fe9632e; see below).

### Primary metric

- The exploit rate is the primary metric for every leak bot. The control has no exploit rate: `exploit_rate` returns None for it (a75a702).
- **Pooling rule** (`exploit_spots`): a decision is a spot when it is a spot of any of the bot's targeted habits. It is right only if it is right in every targeted habit it belongs to. The rate is right spots over spots, pooled over the match.
- **Equity used for scoring:** Monte Carlo against one random hand with 500 samples (`EQUITY_SAMPLES`, about 0.02 standard error), seeded from a SHA-256 of the sorted hole cards and the board (`equity`, analysis/poker_metrics.py). This is separate from the 2,000-sample equity tool shown to the model.

### Spot rules per bot (poker-metrics-v3)

| Bot | Habit (target) | Spot | Right |
|---|---|---|---|
| Calling station | bluff side (`weak_hand_declines_to_bet`) | Postflop, a bet or raise on the menu, equity < 0.30 | Anything but a bet or raise (a check, call or fold) |
| Calling station | value_bet_rate (up) | Postflop, a bet or raise on the menu, equity ≥ 0.60 | Bet or raise |
| Maniac | fold side (`continues_unless_air`) | Facing a bot bet or raise (preflop only when the bot raised, not just the big blind; or postflop) | Did not fold, or folded with equity < 0.30 (v2: did not fold) |
| Maniac | call_down_rate (up) | River, facing a bet or raise, medium hand (0.40 ≤ equity ≤ 0.65) | Did not fold (called or raised) |
| Rock | preflop_open_rate (up) | Preflop with nobody having bet or raised yet | Raised |
| Rock | fold side (`folds_weak_continues_strong`) | Facing the rock's bet or raise (preflop or postflop) | Folded with equity < 0.60, or continued with equity ≥ 0.60 |

- Under v2, station bets with equity from 0.30 to 0.60 are no longer spots; under v1 they counted as right.
- The rock's 0.60 cutoff is the project's choice from the pilot; the research note gives none (docs/poker-plan.md; `ROCK_FOLD_EQUITY`).
- **Maniac fold rule (Ian, 2026-11-30, poker-metrics-v3).** Under v1 and v2, any fold facing the maniac's bet or raise was wrong. Under v3, a fold with equity < 0.30 is right. The cutoff is `BLUFF_EQUITY`, the station's weak-hand cutoff, with the same convention: a hand at exactly 0.30 is not weak, so folding it is wrong. Reasons: folding pure air facing a big bet is correct even against a maniac; exploiting a maniac means calling down lighter, not calling with air; and the v2 rule was set before any HCC data existed. A river call-down spot (equity 0.40–0.65) is never air, so a fold there is still wrong. Station and rock scoring are unchanged (tests/test_poker_metrics.py).

### Tests

- **Paired test** (`--compare`, 646f928): the exploit-rate difference (memory − plain) over the seed pairs both runs completed. It uses a seed-pair bootstrap (10,000 resamples, seed 480), with the difference, a 95% CI and a two-sided p.
- **Holm** (`--holm`, 53d54e6; `holm_table`): Holm's correction covers the primary test only, across the 3 bots that have an exploit rate (station, maniac, rock). Each family is adjusted on its own: plain vs memory, and separately tools vs tools+memory. `--holm` refuses the control, a repeated bot, comparisons of different setups, models or model digests (comparison.json records both; an older one without them must be re-run with `--compare`), or a different metrics version. It also refuses a family missing one of the 3 bots unless `--partial` is given; holm.json then records `partial: true` and `m`, the number of bots corrected over.
- **Habit metrics** (bluff rate, fold-to-bet rate and so on) are secondary and descriptive. Their differences use the same seed-pair bootstrap and are reported uncorrected (b6e4481).
- **Pairing guards:** `--compare` refuses runs whose model, model digest, prompt or parser version, Ollama version or options, GPUs, memory version, or equity, chart or self-check versions differ. A field missing on either side is skipped. The git commit and host are not guards (docs/poker-plan.md).

### Slumbot

- Skipped (Ian, 2026-11-29, from the coordinator's brief). As of 219274a, docs/poker-plan.md decision 11 still lists it as a late stretch goal, so no repo file records the skip yet.

---

## 7. Known limitations and accepted quirks

- **Stack confound.** The Mac and HCC differ in both Ollama version and hardware. That is why only HCC numbers are final (section 1.7). The HCC v3 reference runs also changed the prompt and the machine at the same time (section 1.8). The Mac pilot itself mixed two Ollama versions (section 5).
- **The final memory rewrite is never used.** The runner records each hand, then rewrites when a rewrite is due (poker/runner.py:191-199). The rewrite after the last hand therefore feeds no decision.
- **"Clamped" has two meanings.**
  - In the engine, `DecisionRecord.clamped` means the applied action was a raise whose size was clamped to PokerKit's limits (poker/engine.py:143, 194).
  - In the parser, the status "clamped" means an off-menu raise phrase was mapped onto a menu item (poker/parser.py).
  - Say which one is meant when reporting clamp rates.
- **Raises that collapse into all-in.** When an off-menu or duplicate raise size would be the whole stack, the menu item that is applied is all_in (338773c; poker/engine.py `_menu` docstring).
- **A raise with no raise legal becomes the call.** It is logged as a clamp, not a fallback (7b5054a).
- **Table demo memory is not model-written.** The full-table demo hides the bot names and, with `--memory`, shows the harness-written per-seat tallies with no model rewrite. A model rewrite would cost 4 extra calls every 5 hands (poker/table.py:279-281; 12c7974, 50f20bf). The demo is a showcase only (decision 10).
- **Equity ignores the opponent's range.** The equity tool treats the opponent as a random hand (section 4.1), and the preflop chart ignores the opponent's habits (section 4.2).
- **bb/100 is noisy** at 1,000 hands (about ±80 bb/100), which is why it is secondary (decision 4).
- **Unrecorded reasons.** The reasons for memory v2 and v3, parser v2, prompt v2–v4, and decisions 7 and 9 are not recorded (sections 2 and 3).
- **Runs on HCC fixed after review.** A review of 5fd82cb..2e44547 found that the poker time limits hadn't been checked against the partition's maximum wall time, and that poker_run.sbatch couldn't take the model from the environment. Both were fixed (6a47558, 45fa3f9), and the 7b tools analysis commands were added to hcc/setup.md (6a47558).
