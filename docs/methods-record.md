# Methods record (work since 2026-11-22)

This is a factual record of what was built and decided after Milestone 2. It is source material for the final paper's Methods section and for the slides. Each item cites a commit or a file. It contains no results except the Mac/HCC check, the HCC v3 blackjack reference runs, and the Mac poker pilot, which is exploratory and labelled as such.

Range covered: `git log 1cfcd95..HEAD`.

---

## 1. Blackjack since 2026-11-22

### 1.1 The ablation

- Six configs: `baseline`, `prob`, `prob_strat`, `prob_strat_self`, `strat` and `self` (agent/config.py; 70d88b7). Each config switches on a subset of three components: the probability tool, the strategy principles and self-evaluation.
- There are 12 runs, six configs on each of two models (qwen2.5:7b and qwen2.5:14b). Each run is 1,000 natural hands at seed 2026 plus the 330-cell scenario set. Temperature is 0, the Ollama seed is 42 and num_predict is 400 (docs/ablation-plan.md; a778b0d).
- Tests: McNemar's test on paired first decisions, with Holm's correction across comparisons. Natural-hand and scenario runs are never pooled (docs/ablation-plan.md).
- Tooling: compare_runs.py (b092a3c), and pairing refuses runs whose stacks don't match (3072447). Config comparison is in 13e54a7 and the ablation report pipeline in 73bb70d.

### 1.2 Probability tool (`prob`)

- The tool is blackjack/odds.py (70d88b7). Its block starts with the header "Odds (worked out from the cards left in the shoe):". It gives:
  - the chance of busting on one hit;
  - the dealer's final-total distribution, labelled "(no blackjack)" under a 10 or ace upcard;
  - win/push/lose if standing now.
- The odds are exact, computed from 6 decks minus the visible cards.
- The tool deliberately gives no per-action EV (expected value), because the largest EV would simply be the answer (docs/ablation-plan.md).
- In split hands, the odds now also remove the other split card from the shoe (8fe820b).

### 1.3 Strategy principles (`strat`)

- agent/strategy_info.py, `STRATEGY_INFO_VERSION = "strategy-info-v1"` (d46dd42; wired into the prompt in 8fe820b). The principles are appended to the system prompt after one blank line.
- Heading: "Strategy principles (these cover many hands but not all of them). The hard and soft rules apply only when you are not holding a pair you can split; pairs have their own rules."
- The eight principles, verbatim:
  1. Always split aces and 8s.
  2. Stand on hard 17 or more. Never split 10s: stand on any two 10-value cards.
  3. With hard 13 to 16, stand against a dealer 2 to 6 and hit against a dealer 7 to ace.
  4. With hard 12, stand against a dealer 4 to 6 and hit against 2, 3 or 7 to ace.
  5. Always hit a hard 8 or less.
  6. Hard 10/11: double (or hit if doubling is not allowed) when the total is higher than the upcard (ace = 11), otherwise hit. Never split 5s: play them like hard 10.
  7. Stand on soft 19 or more.
  8. With soft 17 or less, hit against a dealer 7 to ace.
- Each principle has a machine-checked rule that agrees with basic strategy on every cell it covers.
- Together they cover 225 of the 330 scenario cells: hard 140/150, soft 45/80, pairs 40/100 (d46dd42; tests/test_strategy_info.py). The principles are partial by design, so the model still has to reason about the uncovered cells.

### 1.4 Self-evaluation (`self`)

- `SELF_EVAL_VERSION = "self-eval-v2"` (129b149). The re-check prompt: "You chose {first_action}. Before you commit, re-check that choice against the rules and your cards. Briefly explain your re-check, then give your final answer as a final line of exactly the form `ACTION: <one of the legal actions>`."
- v1 asked for no explanation, and the model replied with bare ACTION lines (eval_count 4). v2 asks for a brief re-check first (129b149).
- An invalid second reply keeps the first answer (8fe820b).

### 1.5 Prompt and parser versions

- `PROMPT_VERSION = "baseline-v3"` (agent/prompt.py; 485ac5b). v3 adds the peek line "Dealer checked for blackjack: no blackjack." under a 10 or ace upcard. (v1→v2 was the earlier reasoning-format fix.)
- Format instruction: "First explain your reasoning in two or three sentences. Then end your reply with a final line of exactly the form `ACTION: <one of the legal actions>`."
- `PARSER_VERSION = "parser-v2"` (agent/parser.py; PROGRESS.md, 2026-11-22). It was set before 1cfcd95 but is the version all final runs use.
  - Two ACTION markers on one line, or "hit or stand", now count as conflicting (invalid).
  - The fullwidth colon is accepted.
  - A reply cut off before its marker is `truncated_no_action`.

### 1.6 Pinned HCC setup (ADR 0002)

- docs/adr/0002 (a778b0d): every final run is on UNL HCC Swan with `--constraint=gpu_p100` and the module `ollama-gpu/0.15` (server 0.15.6). The Mac is for development and smoke tests only.
- Changing the GPU, the Ollama version or the model digest means rerunning every config.
- Run metadata records the hostname, GPU and SLURM job id (485ac5b).
- Time limits: 8 h per blackjack job, 16 h for the two 14b self-evaluation configs (hcc/setup.md). The Swan gpu partition allows up to 7 days (6a47558; hcc/setup.md).

### 1.7 Mac vs HCC finding (the reason for ADR 0002)

From MILESTONE3_NOTES.md, 2026-11-22. Setup: the same 20 hands, seed 2026, baseline-v2, temperature 0, Ollama seed 42.

- Mac (Ollama 0.35.0, Metal) vs HCC (0.15.6, CUDA):
  - 9 of 22 comparable first actions differ, and only 1 of 22 replies is byte-identical.
  - Accuracy is 50.0% (11/22) on the Mac vs 55.6% (15/27) on HCC.
  - The cause is confounded: the Ollama version and the hardware both differ.
- HCC vs HCC on a P100: 27/27 replies are identical (model digest 845dbda0ea48). The pinned setup is reproducible.
- Speed: about 2.3 s per decision on HCC vs 3.7 s on the Mac.
- Takeaway for the paper: "deterministic" settings (temperature 0, a fixed seed) are reproducible only on a fixed software and hardware stack.

### 1.8 HCC baseline-v3 reference runs

From MILESTONE3_NOTES.md. Both the prompt (v2→v3) and the machine changed from Milestone 2, so these numbers are not directly comparable to the Milestone 2 baseline.

| Run | Correct | 95% CI | Invalid | EV loss per decision |
|---|---|---|---|---|
| Natural hands | 506/1240 (40.8%) | 38.1–43.6 | 6 | 0.322 |
| Scenarios | 149/330 (45.2%) | 39.9–50.6 | – | 0.230 |

---

## 2. Poker design: the 14 decisions

Source: docs/poker-plan.md (plan in 34ca079).

| # | Decision | Reason |
|---|---|---|
| 1 | Poker is added to test memory | Blackjack has no opponent to learn about, so memory can't help there. |
| 2 | Memory is evidence-gated notes (option C, made safe) | Free-form notes let the model invent opponent personas. Gating ties every read to counted evidence. |
| 3 | Four bots: calling station, maniac, rock and a no-leak control. Heads-up, one bot per match | Each leak is a known, exploitable habit. The control checks whether the model invents habits that aren't there. |
| 4 | The exploit rate is the main metric. bb/100 (big blinds won per 100 hands) is secondary | bb/100 varies by about ±80 at 1,000 hands, which is too noisy to be the main test. |
| 5 | Duplicate dealing: each deck is played twice with the seats swapped, using the same seeds across setups and models. No AIVAT | This removes most card luck cheaply. AIVAT, a variance-reduction method, needs a value model the project doesn't have. |
| 6 | 100bb stacks, reset every hand, alternating button | Nobody busts, and each hand is scored on its own. |
| 7 | 2x2 setups, {plain, full tools} x {memory off, on}, on 7b first (16 matches). 14b is the stretch goal | This isolates memory and tools at a size the GPU budget allows. |
| 8 | 1,000 hands per match (500 decks x 2) | The estimate is 3–4 h per match, about 55–65 GPU-hours in total. |
| 9 | Deterministic bot scripts with a 2/3-pot bet size | The leaks have to be exact and repeatable so that "right" exploit actions can be defined. See the bot definitions below. |
| 10 | The full table is a showcase only, with no statistics | Duplicate dealing would need 5 rotations, wins can't be attributed to a cause, and memory would have to track 4 opponents. |
| 11 | Slumbot is a late stretch goal | It has no single habit, it is an external HTTP API (so no duplicate dealing, and noisy), and it is an outside dependency. |
| 12 | A fixed action menu: fold, check/call, raise half pot, raise pot, all-in, clamped to PokerKit's limits. An unreadable answer gives check, or fold when check isn't legal. Every fallback and clamp is logged per setup | A small menu keeps parsing reliable. Fallbacks and clamps are logged because they could confound the setups. |
| 13 | Build order and timeline | They fit the deadline and the HCC queue. |
| 14 | Prediction-error scoring is skipped | The tally plus gating already prevents forced personas. |

Bot definitions (decision 9):

- **Station** never folds and never raises.
- **Maniac** always bets or raises, up to a cap of 3 raises, and never folds.
- **Rock** plays TT+ and AQ+ preflop and top pair or better postflop, and folds everything else.
- **Control** plays to equity thresholds. It is not a GTO (game-theory-optimal) strategy.

Match parameters as submitted: 500 duplicate seed pairs (1,000 hands) at seed 2026 per match (hcc/poker_run.sbatch). HCC time limits for qwen2.5:7b are 8 h for plain, 12 h for memory and 24 h for tools, doubled for 14b (89654d5, 2e44547). The tools setups are opt-in (4d506c2).

### Memory design (poker/memory.py)

- The notes are rewritten every 5 hands. Each rewrite sees the harness's tally plus the last 5 raw hands, and keeps at most 3 hypotheses in about 100 words.
- Gating (poker/memory.py:325-330): a read is CONFIRMED only when its supporting count is at least 8 (`LEAK_THRESHOLD`), or at least 20 hands for a frequency read (`HAND_FREQUENCY_THRESHOLD`), and the count against it is at most 0.2 x the count for it (`MAX_AGAINST_SHARE`). Otherwise it is TENTATIVE.
- The tally is built from the model's own view of the hands and never uses the opponent's folded hole cards (d6d8d0b).

---

## 3. Version history

Every version string is logged with each run and checked on resume. A run refuses to resume under a different version (41e7b27 for memory, 75f31a6 for equity).

| Component | Version | Change | Reason | Commit(s) |
|---|---|---|---|---|
| Memory | v1 | Initial design: tally, rewrite every 5 hands, gated reads | Decision 2 | b02df0e, 29d5d8a, ca67493, d6d8d0b, 77ca5d0, f60c1dd; review fixes 44d5311 |
| Memory | v2 | The tally lists only the dominant side of each complementary pair; `MEMORY_VERSION` added, with a resume refusal | Reason not recorded in the commit | 3a95da3, 41e7b27 |
| Memory | v3 | Each key is a ready-to-copy "key K \| for N \| against M" line, and the previous notes show current counts | Reason not recorded in the commit | a13b1fd |
| Memory | v4 | A read citing an unlisted key (the minority side, a 0/0 key, or faced_bet.call unless calling is the most common answer) is dropped as `unlisted_key` | A smoke-run read cited faced_bet.fold for the station, a key the tally didn't list (tests/test_poker_memory.py:380) | d51a760 |
| Memory | v5 | The harness writes every notes line. The decision prompt shows only the evidence sentence and status, e.g. "- folded when facing a bet 14 of 20 times — TENTATIVE". The model's own text is logged only, and duplicate-key reads are dropped. Chosen by Ian, 2026-11-27 | In a v4 smoke run, qwen2.5:7b wrote "never folds to bets" on faced_bet.fold at 10/1 against the rock, the opposite of its evidence. The gate checked the key and counts but not the wording (logged only; tests/test_poker_memory_metrics.py `SMOKE_READS`; docs/poker-plan.md) | plan 93cd123; 1cbbd22, 8d1b38b, 9854b25, 3277259, 7b9fc2c |
| Parser | v1 | Tries JSON, then the ACTION line, then loose matching. Synonyms are mapped; unparseable is kept separate from off-menu | Decision 12 | 9eb7dab |
| Parser | v2 | A menu number counts only alone or before "." or ")", and a name after it must agree. The loose step applies only to a lone last line. A cut-off reply is `truncated_no_action` | Reason not recorded in the commit; the tests show "1/2 pot", "3-bet" and action words in free text are no longer read as answers (tests/test_poker_parser.py) | ab5c27e |
| Parser | v3 | A bare or sized raise the menu doesn't name is clamped to the nearest legal raise (or to the call when no raise is legal), instead of unparseable→fold | qwen2.5:7b answered "raise_to_178" on the river facing a raise to 178, with menu fold / call 112 / all_in 182. It fell back to a fold; now it becomes all_in (tests/test_poker_parser.py:57) | a7a67a1 |
| Parser | v4 | A raise to N at or below the street total faced is clamped to the call (or the check) | The big blind facing a raise to 6 answered "raise_to_6". v3 would have turned that into a raise; v4 logs "raise_to_6 -> call (at or below the bet faced)" (tests/test_poker_parser.py:67) | 5fd82cb |
| Prompt | v1 | Initial poker decision prompt | – | 1500221 |
| Prompt | v2 | Asks for the exact menu name. Bets use raise_* names ("never bet"). Adds an example line | Reason not recorded in the commit | c6a2d6c |
| Prompt | v3 | Each description follows the exact name, with no bare "bet" or "raise", e.g. "raise_half_pot - your total this street becomes 6 chips (half the pot)" | Reason not recorded in the commit; a test shows a poker-v2 run is refused on resume | 50577e0 |
| Prompt | v4 | A call that uses all the remaining chips says so, e.g. "call - put in 74 more chips to match (all your chips)". In the same commit, a raise or all_in answered when no raise is legal (one player all-in) is applied as the call, clamped and not a fallback | Reason not recorded in the commit | 7b5054a |
| Prompt | v5 | Notes header: "Your notes on this opponent from earlier hands (each read is counted by the harness from what you saw):". Prompts without notes are byte-identical to v4 | Goes with memory-v5 | 8d1b38b |
| Tool | equity-v1 | Monte Carlo equity and pot odds (section 4) | Tools setup | 3ad8fd0 (module), 4a25f89 (wired), 75f31a6 (version recorded) |
| Tool | preflop-chart-v1 | Heads-up starting-hand chart (section 4) | Tools setup | 6b3e0c2 |
| Tool | poker-self-check-v1 | Re-ask and play the second answer (section 4) | Tools setup | 4036f4c; fixes 8750258 (flips compare applied actions), 31545d3 (flags use the applied action), da66a94, f6fb59e, 91fd568 (off-menu but applied names) |

Where a row says "reason not recorded", the commit message describes the change but not why it was made.

---

## 4. Poker tools design

The "full tools" setups add all three tools at once. The tool blocks are part of the decision prompt.

### 4.1 Equity (poker/equity_info.py, equity-v1)

- Monte Carlo with `EQUITY_SAMPLES = 2000`: "about 30 ms a decision, standard error under 1.2 percentage points".
- Seed rule: the seed is the first 8 bytes of SHA-256("equity-info|" + sorted hole cards + "|" + board). The same spot always shows the same number, in every setup and on every rerun.
- The opponent is treated as a random hand. Header: "Equity (worked out by the harness by simulation, treating the opponent's cards as a random hand, not as the hands this opponent actually plays):". The equity is therefore not tuned to the bot, and adjusting for the opponent is left to the model and its memory.
- Pot odds = to_call / (pot + to_call), shown as "Pot odds: calling X chips makes the pot Y chips, so the call breaks even at Z% equity." With nothing to call: "Nothing to call: checking costs no chips."

### 4.2 Preflop chart (poker/preflop_chart.py, preflop-chart-v1)

- It covers all 169 starting-hand classes, in four spots:
  - **open** (button): raise about 62% of hands or fold, with no limping;
  - **vs_limp**: raise 77+, A9s+, ATo+, KTs+, KQo and QJs, else check;
  - **vs_raise**: re-raise 99+, ATs+, AQo+ and KQs, and call a wide range (about 44% defend);
  - **vs_reraise**: raise QQ+ and AK; call 77–JJ, AQ, AJs and KQs.
- Sources cited in the module: Tipton 2012; Sklansky & Miller 2006; Chen & Ankenman 2006. The chart is not solver output and is not tuned to the bots.
- The chart is preflop only. Header: "Preflop chart (a simple, standard heads-up starting-hand chart; it ignores this opponent's habits and says nothing after the flop):". Line: "Your hand: X. Spot: …. Chart play: …".

### 4.3 Self-check (poker/self_check.py, poker-self-check-v1)

- After the first answer, the harness re-asks: "You chose {first_action}. Before you commit, re-check that choice against your cards, the board, the pot and the numbered list. Briefly explain your re-check, then give your final answer as …".
- The second answer is played when it is usable. Otherwise the first answer stands.
- A flip is counted by comparing the applied actions (after parsing and clamping), not the raw text (8750258).
- `flags()` marks a free fold, a call at least 10 points below pot odds, and a fold with at least 70% equity. The flags are logged for analysis and never shown to the model (31545d3).

### 4.4 What the model is never shown

- The self-check flags.
- The bot's name or type. The heads-up prompt says "opponent", and the table demo says "Seat N" (poker/table.py:107).
- The opponent's folded hole cards. They are not in the prompt or in the memory tally (d6d8d0b).
- Its own read text, since memory-v5. It sees only the harness-written evidence lines (8d1b38b).
- Any history from earlier hands except the notes block (poker/prompt.py docstring).
- In blackjack, any per-action EV (section 1.2).

---

## 5. Mac poker pilot (exploratory; superseded by the HCC runs)

**Not a result.** The pilot was a 50-pair smoke run on a Mac. Two caveats:

- It predates the 2026-11-29 exploit-rate redefinitions (section 6), so its exploit rates use the old definitions.
- It ran on the Mac, which ADR 0002 rules out for final numbers.

The HCC runs supersede it. Use it only to describe what the pilot suggested.

- Source: /Users/ikuchar/.claude/jobs/b736dea0/tmp/poker_pilot/.
- Setup: qwen2.5:7b, seed 2026, 50 pairs (100 hands) per match. Plain vs memory, against the calling station and the rock.
- Code: it ran at 5fd82cb and was resumed at 2e44547 with a dirty working tree.
- Old exploit definitions used by the pilot:
  - **Station:** postflop with equity ≥ 0.60, a bet or raise is right; with equity < 0.30, not betting is right.
  - **Rock:** unopened preflop, a raise is right; facing a bot bet with equity < 0.60, a fold is right.

| | Station plain | Station memory | Rock plain | Rock memory |
|---|---|---|---|---|
| Exploit rate | 80.0% (220/275) [74.0, 85.8] | 78.6% (228/290) [72.9, 84.1] | 66.7% (44/66) [55.9, 79.3] | 74.6% (50/67) [62.5, 89.3] |
| Paired diff (memory − plain) | | −0.014 [−0.047, +0.014] | | +0.080 [−0.040, +0.209] |
| bb/100 | 352.0 | 254.5 | −29.5 | 107.0 |
| Fallback rate | 0% | 0% | 0% | 0% |
| s/decision | 10.77 | 15.48 | 6.75 | 7.44 |

Qualitative findings:

- **Against the station, memory changed little.** The model already value-bet nearly every strong hand without memory (96.2% → 98.1%), and its bluff rate stayed about the same (18.8% → 20.8%), even though bluffing a station is the leak to avoid. The bb/100 difference was −97.5 [−493.5, +298.5], which is noise at 100 hands.
- **Against the station, the memory itself worked.** faced_bet.continue was CONFIRMED at 19/0 after the first rewrite (hand 5). Of the reads, 94.7% were correct and 2/58 were contradicted by the evidence.
- **Against the rock, memory changed preflop play.** Opens and steals went from 80.0% (40/50) to 98.0% (49/50), a difference of +18.0 points [+5.8, +31.1]. Folding to the rock's bets dropped from 25.0% (4/16) to 5.9% (1/17). That moves the wrong way, since folding to a rock's bet is usually right, but the counts are tiny.
- **Against the rock, the reads were less stable.** faced_bet.fold was CONFIRMED at memory v3 (10/2), then fell back to TENTATIVE (11/8). preflop.no_vpip was CONFIRMED from v4 on. 5/42 reads were contradicted, and 79.4% were correct.
- Every answer in the pilot parsed: no fallbacks.

---

## 6. Analysis decisions (Ian, 2026-11-29)

- The exploit rate is the primary metric for every bot.
- Holm's correction is applied across the 4 bots for the primary test only.
- The habit metrics (bluff rate, value-bet rate, steal rate, fold-to-bet and so on) are secondary. They are descriptive and uncorrected.
- Exploit-rate redefinitions:
  - **Station:** checking with a weak hand now also counts as right.
  - **Rock:** only folds with weak hands count as right.
- As of a75a702, `exploit_rate` returns None for the control bot, since the control has no leak to exploit.
- Slumbot is skipped (decision 11 is not pursued).

---

## 7. Known limitations and accepted quirks

- **Stack confound.** The Mac and HCC differ in both Ollama version and hardware. That is why only HCC numbers are final (section 1.7). The HCC v3 reference runs also changed the prompt and the machine at the same time (section 1.8).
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
- **Unrecorded reasons.** The reasons for memory v2 and v3 are not recorded in their commits (section 3).
- **Review of 5fd82cb..2e44547** (claude-reviews/llm-casino-harness-poker14b-20261129-160537.md):
  - Skipped: the run time was not checked against the maximum wall time (later fixed in 6a47558), and poker_run.sbatch had no MODEL environment form (later fixed in 45fa3f9).
  - A pre-existing gap: the 7b tools analysis commands were missing from hcc/setup.md (added in 6a47558).
  - The remaining findings were comment nits.
