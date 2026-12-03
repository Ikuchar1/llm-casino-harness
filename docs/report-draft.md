# How Much Does the Harness Matter? Tools, Strategy Rules, Self-Checks and Opponent Memory for Small LLMs in Blackjack and Poker

CSCE 480H final report, draft. [TODO: team author list (Jack, Daniel, Ian, Aden), surnames and affiliation line]

Draft written 2026-12-02. Every number below comes from a file in this repository, and each table names its source file.

---

## 1. Abstract

We test how much of a small language model's game play comes from the model and how much comes from the harness around it. The harness is the code that builds the prompt, adds tools and notes, and parses the reply. We use two open models, qwen2.5:7b and qwen2.5:14b. They run locally through Ollama at temperature 0 on the University of Nebraska–Lincoln Holland Computing Center (HCC) cluster.

In blackjack we switch three harness parts on and off: an exact probability tool, eight written strategy rules, and a self-check that asks the model to re-check its answer. We grade each first decision against basic strategy. On 908 dealt first decisions, the probability tool raises the 7b model's accuracy from 37.8% to 49.7% (+11.9 percentage points, Holm-adjusted p < 0.001). For the 14b model the strategy rules matter most. Rules alone raise dealt accuracy from 53.2% to 71.7%. The probability tool plus rules plus self-check reaches 73.8% (+20.6 points). The self-check on its own adds at most about 2 points.

In heads-up no-limit Texas Hold'em we test opponent memory: notes about the opponent's habits that the model rewrites during a 1,000-hand match. We play four fixed bots. Three of them have one clear habit (a leak). Memory helps against the rock, a bot that only bets strong hands, for both models with and without tools (+6.6 to +27.7 points of exploit rate). With tools, it also helps the 7b model against the maniac (+13.8). It does not help in general. It lowers the exploit rate against the calling station for 7b and against the maniac for 14b. The notes almost always hold a correct confirmed read (97.4% to 99.5% of decisions in 11 of 12 leak-bot matches). Play follows the notes only in part.

---

## 2. Introduction and research questions

[TODO: merge the Introduction and Related Work sections from the Overleaf Milestone 2 draft (06-milestone-2-draft.pdf). They are not in the repository.]

Large language models (LLMs) are often placed inside a harness: a fixed prompt, tools the model can read, and extra steps such as a self-check. When a harnessed model does well, it is not clear whether the model or the harness did the work. Games give a clean test, because the right answer is known (blackjack) or the opponent is fixed and known (our poker bots).

Our Milestone 2 baseline showed that qwen2.5:7b, with no help, matched basic strategy on only about 41% of blackjack decisions and badly over-doubled (Section 5.1.1). This report asks what the harness adds on top of that.

**Blackjack questions.**

1. Does an exact probability tool improve decisions?
2. Do written strategy principles improve decisions, and only where they apply?
3. Does a generic self-check ("re-check your answer") improve decisions?
4. Do these effects differ between a 7B and a 14B model?

**Poker questions.**

5. Does opponent memory let the model exploit a bot's known habit?
6. Does that change when the model also has tools (equity, a preflop chart, a self-check)?
7. When the notes describe the habit correctly, does the model's play actually change?

**Contributions.**

- A blackjack ablation of three harness parts (probability tool, strategy rules, self-check) on two model sizes, graded against basic strategy with paired tests and a split into cells the rules cover and cells they do not.
- A poker test of opponent memory against bots with one known habit each, with an exploit-rate metric whose rules were fixed before the final runs, duplicate dealing and a paired seed bootstrap.
- A separate measure of whether the notes were right and whether play followed them, which shows that the two can come apart.
- All code, prompts, run logs and analysis scripts, with every number in this report traced to a generated file.

---

## 3. Setup

### 3.1 Models and hardware

We use qwen2.5:7b and qwen2.5:14b (Qwen Team, 2024), served by Ollama. All calls use temperature 0. Blackjack calls also use Ollama seed 42 and `num_predict` 400, a cap on reply length.

- qwen2.5:7b: Q4_K_M quantization, digest `845dbda0ea48...`.
- qwen2.5:14b: digest `7cdf5a0187d5c58cc5d369b255592f7841d1c4696d45a8c8a9489440385b22f6`. [TODO: qwen2.5:14b quantization level; not recorded in the repository.]

All final runs ran on HCC's Swan cluster (ADR 0002): partition `gpu` with constraint `gpu_p100` (Tesla P100-PCIE-16GB), module `ollama-gpu/0.15` (server 0.15.6). We moved to HCC for two reasons.

- *Speed:* about 2.3 s per blackjack decision on HCC, against 3.7 s on a Mac.
- *Repeatability:* temperature 0 is not fully deterministic across machines. On 22 comparable decisions, the Mac and HCC chose a different first action 9 times, and only 1 of 22 replies was byte-identical. Two HCC runs of the same 27 prompts gave 27 identical replies.

For this reason we never mix Mac results, including Milestone 2, with HCC results.

The 56 final runs took 153.7 GPU-hours in total (one P100 per job; summed from each run's `metadata.json` start and end times): poker 131.6 h (7b 47.4, 14b 84.2) and blackjack 22.1 h (7b 6.8, 14b 15.3). This excludes queue time, model loading, pilots and analysis.

### 3.2 Blackjack

**Terms.** *Basic strategy* is the fixed table of best plays for each player hand against each dealer *upcard* (the dealer's face-up card). A *hard* hand has no ace counted as 11; a *soft* hand has one (for example, ace-6 is soft 17). To *double* is to double the bet and take exactly one more card. To *split* a pair is to play its two cards as two separate hands. A *cell* is one player hand against one upcard, such as hard 12 against a 4. EV is measured in *betting units*, where 1 unit is the starting bet. We grade only the first decision of each hand, because later decisions depend on the model's earlier choices and so differ between configurations.

**Rules.** Six decks. The dealer stands on soft 17 (S17). Double after split is allowed (DAS), with one split, and split aces get one card. There is no surrender and no insurance. The dealer peeks for blackjack, and blackjack pays 3:2.

Under these rules basic strategy has an exact house edge of 0.457%. Our own 3,000,000-hand simulation gave −0.425% (95% confidence interval −0.555% to −0.296%), which agrees. Basic strategy follows the Wizard of Odds tables (Shackleford, n.d.). Each hand uses a fresh seeded shoe (ADR 0001), so hands are independent.

**Two test sets.**

- *Dealt set:* 1,000 hands dealt at seed 2026. This gives 908 graded first decisions, one for each hand where the player had a decision to make.
- *Scenario set:* 330 fixed spots that cover every cell once: hard totals 5–19, soft totals 13–20 and ten pairs, each against all ten dealer upcards.

The repository's files call the dealt set "natural". We renamed it here because in blackjack a *natural* is a two-card 21.

The dealt run shows how the model does on hands as they come. The scenario set weights every cell equally, so rare cells count as much as common ones. We never pool the two.

**Prompt and parser.** All final runs use prompt `baseline-v3` and parser `parser-v2`. Version 3 adds one line when the dealer shows a 10 or an ace: "Dealer checked for blackjack: no blackjack." We added it because in Milestone 2 the model sometimes reasoned that the dealer "likely" had blackjack, even though the dealer had already peeked.

**Harness parts.**

- *Probability tool* (`prob`): for the current hand, it gives the exact chance of busting on one hit, the dealer's final-total distribution, and the win/push/lose chances if the player stands. It does not give the expected value (EV) of each action, so the model still has to choose.
- *Strategy principles* (`strat`, `strategy-info-v1`): eight short written rules. They cover 225 of the 330 cells (hard 140 of 150, soft 45 of 80, pairs 40 of 100). The rest are "uncovered".
- *Self-evaluation* (`self`, `self-eval-v2`): after the first answer, the harness asks the model to re-check it, with no new information. The second answer is the one we grade.

**Configurations.** There are six: baseline, prob, prob_strat (P+S), prob_strat_self (P+S+Self), strat and self. With two models that makes 12 configuration-model pairs, each run on both test sets, for 24 runs.

### 3.3 Poker

**Terms.** The *blinds* are forced bets posted before the cards are dealt (here 1 and 2 chips). The *button* is the dealer seat; heads-up, it posts the small blind and acts first before the flop. *Preflop* is the betting before any shared cards; *postflop* covers the flop, turn and *river* (the last shared card). *Equity* is the chance of winning the pot if the hand went to showdown. *Pot odds* is the share of the final pot a call would cost; a call pays when equity is higher. A *value bet* is a bet with a strong hand that wants a call. A *bluff* is a bet with a weak hand that wants a fold. To *call down* is to keep calling to the end instead of folding. A *steal* is a preflop raise meant to win the blinds. TT+ means a pair of tens or better, and AQ+ means ace-queen or ace-king. An *exploit spot* is a decision where the bot's habit makes one move clearly right (Section 4.2). The memory *tally* counts the bot's actions by situation; each situation is a *key*, such as `faced_bet.fold` (how often the bot folded when it faced a bet).

**Game.** Heads-up (two-player) no-limit Texas Hold'em, run in the PokerKit library. Blinds are 1/2. Each hand starts with 200 chips per player (100 big blinds), and stacks reset every hand. The button alternates.

**Duplicate dealing.** We draw 500 seeds from `random.Random(2026)`. Each seed is dealt twice with the seats swapped, so the model plays both sides of the same cards. That gives 1,000 hands per match. All setups and both models use the same 500 seeds. Pairing removes much of the luck of the deal. We did not use stronger variance reduction such as AIVAT, a method that subtracts the luck part of each hand's result.

**Action menu.** The model picks one of `fold`, `check/call`, `raise_half_pot`, `raise_pot` or `all_in`. If the reply cannot be read, the harness falls back to check, or to fold when check is not legal. The fallback rate was at most 0.1% in every run.

**Opponent bots.** All four are deterministic and bet 2/3 of the pot when they bet.

| Bot | Habit (leak) |
|---|---|
| Calling station | Never folds and never raises. |
| Maniac | Never folds; bets 2/3 pot; min-raises; at most 3 raises per round. |
| Rock | Plays only strong hands: raises preflop with TT+ and AQ+, and bets postflop with top pair or better. Otherwise it checks, and folds to a bet. |
| Control | No single leak. Uses Monte Carlo equity thresholds: raises above 0.65 equity, calls when equity beats the pot odds, and bluffs about 5% of the time. |

The first three bots each have one habit that a good player should exploit. The control bot checks that memory does not hurt against a sensible opponent.

**Setups.** A 2 × 2 design: {plain, tools} × {memory off, memory on}. That gives 4 setups × 4 bots × 2 models = 32 matches.

**Memory (`memory-v5`).**

- *Rewrites:* after 6, 10, 16, 20, ... completed hands (200 rewrites per match), the model rewrites a notes block. Each rewrite sees a tally of the bot's actions so far plus the last 5 hands. It may keep at most 3 hypotheses in 100 words.
- *What the tally holds back:* the twin deal of each seed pair stays out of the tally until both deals are done. This stops the notes from describing cards the model is about to see again.
- *Status gating:* a hypothesis is CONFIRMED when its supporting count is at least 20 (for preflop or showdown keys) or at least 8 (for other keys), and the count against it is at most 0.2 times the count for it. Otherwise it is TENTATIVE.
- *What the model sees:* the harness writes the evidence lines shown to the model at decision time. The model's own free text is logged but not shown back to it. The notes block is capped at 1,200 characters.

With this design, a note's status depends on counts, not on the model's opinion. That matters for how we read the memory accuracy numbers (Section 5.2.4).

**Tools (all three together).**

- *Equity* (`equity-v1`): a 2,000-sample Monte Carlo estimate of the model's equity against a random hand, plus the pot odds.
- *Preflop chart* (`preflop-chart-v1`): a simple heads-up opening chart, not solver output.
- *Self-check* (`poker-self-check-v1`): the harness asks the model again and plays the second answer.

---

## 4. Metrics and statistics

### 4.1 Blackjack

- **Accuracy:** the share of first decisions that match basic strategy, with Wilson 95% confidence intervals (CIs).
- **EV loss:** for each decision, the EV of the basic-strategy action minus the EV of the chosen action, in betting units. Lower is better, and 0 means perfect play.
- **Paired difference against baseline:** every configuration plays the same hands, so we compare decision by decision.
  - Accuracy difference: Newcombe hybrid score interval (Newcombe 1998, method 10) and an exact McNemar test. McNemar is a paired test that counts only the decisions where the two configurations disagree.
  - EV-loss difference: a normal-approximation CI.
- **Multiple tests:** Holm's correction, a step-down method that controls the chance of any false positive within a family. There are two families of 10 tests each, one for dealt and one for scenario. Each family spans both models and all five non-baseline configurations.
- **Descriptive only (no tests):** accuracy on covered vs uncovered cells, and self-check flips.

### 4.2 Poker

- **Exploit rate** (primary, `poker-metrics-v3`): the share of "exploit spots" where the model made the right move against that bot's habit. Spots are pooled over the match. Hand strength is scored with a 500-sample Monte Carlo equity.
  - *Station:* in a weak-hand spot (equity below 0.30), not betting is right. In a value spot (equity 0.60 or more), betting is right.
  - *Maniac:* facing its bet or raise, the one wrong move is folding with equity of 0.30 or more; calling, raising, or folding a hand below 0.30 all count as right. In a river call-down spot (equity 0.40–0.65), not folding is right.
  - *Rock:* in an unopened preflop spot, raising to steal its blinds is right. Facing its bet, folding below 0.60 equity or continuing at 0.60 or above is right.
  - The control bot has no exploit rate.
- **Statistics:** a seed-pair bootstrap (10,000 resamples, seed 480) gives the difference, a 95% CI and a two-sided p-value. Holm's correction runs across the three leak bots within each family (plain → memory; tools → tools+memory), separately for each model.
- **Habit metrics** (secondary, uncorrected): bluff rate, value-bet rate, fold-to-bet rate, river call-down rate and preflop open rate.
- **bb/100:** big blinds won per 100 hands, averaged over seed pairs. Per-run CIs are the mean ± 1.96 standard errors over seed pairs. Differences between setups use the same paired bootstrap as above.
- **Playing style** (descriptive only):
  - *VPIP* (voluntarily put money in pot): the share of hands where the model called or raised preflop.
  - *PFR*: the preflop raise rate.
- **Memory reads:**
  - *Correct read:* the share of the model's decisions where the current notes hold at least one CONFIRMED hypothesis citing a key that matches the bot's real habit (`analysis/poker_memory_metrics.py`, `correct_read_rate`).
  - *Contradicted:* the share of classified reads (reads where both the text and the evidence have a direction), counted at every rewrite (up to 3 per rewrite), where the model's own logged text points the opposite way from that read's evidence. A keyword polarity heuristic judges this.
  - *Lock-in:* a read the notes keep holding while its own tally has more evidence against it than for it, measured in hands from the first rewrite where its tally turned against it until the read is dropped or revised; a read still held at the end is censored.

The exploit-spot thresholds are our own choices (`docs/methods-record.md`, metrics rows). The station and rock rules were set in `poker-metrics-v2` after the Mac pilot and before any HCC data existed. The maniac rule changed once, in `poker-metrics-v3`, after Mac pilot 2, so that folding a hand below 0.30 equity to a large bet counts as right. v3 was committed at 11:58 on 2026-11-30; the first HCC poker run started at 12:59 that day, so no HCC poker run had started before the last metric rule was fixed.

The primary measure for poker is exploit rate, not bb/100. At 1,000 hands, bb/100 is too noisy to separate setups reliably (Section 5.2.5).

---

## 5. Results

The main tables are in `results/headline/headline.md`. Blackjack detail is in `results/blackjack/summary.md` and `results/blackjack/tables/`. Poker detail is in `results/poker/` (7b) and `results/poker_qwen2.5-14b/` (14b).

### 5.1 Blackjack

#### 5.1.1 Starting point: Milestone 2

In Milestone 2 (Mac, prompt v2, qwen2.5:7b, all decisions), the model matched basic strategy on 41.7% of dealt decisions (95% CI 38.9–44.6, n = 1,147) and 40.9% of scenarios (35.7–46.3). Its main error was doubling.

- It doubled 41.2% of the time, when doubling was right only 9.7% of the time.
- It hit 17.2% of the time, when hitting was right 40.9% of the time.
- Doubling caused 85% of the 376 units of EV it lost. Doubling 10,10 alone cost 128 units.

(Source: `paper/milestone2_short.md`.)

These numbers are not directly comparable to the ablation baseline below. Milestone 2 ran on a Mac with prompt v2, and it graded all decisions, not just first decisions. The HCC v3 reference run (`docs/methods-record.md`), graded the same way as Milestone 2, gave 40.8% (506/1,240, CI 38.1–43.6) and EV loss 0.322 per decision on dealt hands, and 45.2% (149/330) on scenarios. The ablation baseline counts first decisions only (908), which gives 37.8% and EV loss 0.336.

#### 5.1.2 Accuracy and EV loss by configuration

Sources: `results/headline/headline.md` and `results/blackjack/tables/ablation_qwen2.5-*.tex`.

- Δ is the paired difference from baseline, in percentage points (pp).
- ΔEV is the change in EV loss per decision. Negative means less loss, which is better.
- Invalid first decisions were 0 in every run.

**qwen2.5:7b, dealt (n = 908)**

| Config | Accuracy % [95% CI] | Δ pp [95% CI] | Holm p | EV loss | ΔEV loss [95% CI] |
|---|---|---|---|---|---|
| Baseline | 37.8 [34.7, 41.0] | — | — | 0.336 | — |
| Prob | 49.7 [46.4, 52.9] | +11.9 [+8.0, +15.8] | <0.001 | 0.161 | −0.175 [−0.212, −0.138] |
| P+S | 51.1 [47.9, 54.3] | +13.3 [+9.3, +17.3] | <0.001 | 0.158 | −0.178 [−0.216, −0.140] |
| P+S+Self | 50.8 [47.5, 54.0] | +13.0 [+9.0, +16.9] | <0.001 | 0.162 | −0.174 [−0.211, −0.137] |
| Strat | 44.3 [41.1, 47.5] | +6.5 [+2.7, +10.3] | 0.004 | 0.339 | +0.002 [−0.043, +0.048] |
| Self | 39.8 [36.6, 43.0] | +2.0 [+0.7, +3.3] | 0.012 | 0.295 | −0.041 [−0.061, −0.021] |

**qwen2.5:7b, scenario (n = 330)**

| Config | Accuracy % [95% CI] | Δ pp [95% CI] | Holm p | EV loss | ΔEV loss [95% CI] |
|---|---|---|---|---|---|
| Baseline | 45.2 [39.9, 50.5] | — | — | 0.230 | — |
| Prob | 46.7 [41.4, 52.1] | +1.5 [−5.0, +8.0] | 1.000 | 0.180 | −0.050 [−0.102, +0.001] |
| P+S | 47.3 [41.9, 52.7] | +2.1 [−4.2, +8.4] | 1.000 | 0.172 | −0.059 [−0.108, −0.009] |
| P+S+Self | 46.7 [41.4, 52.1] | +1.5 [−4.9, +7.9] | 1.000 | 0.174 | −0.056 [−0.105, −0.007] |
| Strat | 50.9 [45.5, 56.3] | +5.8 [+0.3, +11.2] | 0.371 | 0.197 | −0.033 [−0.072, +0.006] |
| Self | 47.0 [41.7, 52.4] | +1.8 [+0.2, +3.5] | 0.422 | 0.210 | −0.021 [−0.041, −0.001] |

**qwen2.5:14b, dealt (n = 908)**

| Config | Accuracy % [95% CI] | Δ pp [95% CI] | Holm p | EV loss | ΔEV loss [95% CI] |
|---|---|---|---|---|---|
| Baseline | 53.2 [49.9, 56.4] | — | — | 0.215 | — |
| Prob | 58.3 [55.0, 61.4] | +5.1 [+1.4, +8.7] | 0.015 | 0.109 | −0.106 [−0.135, −0.076] |
| P+S | 66.9 [63.7, 69.8] | +13.7 [+10.1, +17.2] | <0.001 | 0.072 | −0.142 [−0.171, −0.114] |
| P+S+Self | 73.8 [70.8, 76.5] | +20.6 [+17.0, +24.1] | <0.001 | 0.054 | −0.161 [−0.189, −0.132] |
| Strat | 71.7 [68.7, 74.5] | +18.5 [+15.1, +21.9] | <0.001 | 0.068 | −0.147 [−0.177, −0.117] |
| Self | 55.0 [51.7, 58.2] | +1.8 [−0.1, +3.6] | 0.076 | 0.177 | −0.038 [−0.058, −0.018] |

**qwen2.5:14b, scenario (n = 330)**

| Config | Accuracy % [95% CI] | Δ pp [95% CI] | Holm p | EV loss | ΔEV loss [95% CI] |
|---|---|---|---|---|---|
| Baseline | 57.6 [52.2, 62.8] | — | — | 0.168 | — |
| Prob | 53.9 [48.5, 59.2] | −3.6 [−10.0, +2.8] | 1.000 | 0.116 | −0.052 [−0.096, −0.008] |
| P+S | 67.6 [62.3, 72.4] | +10.0 [+4.1, +15.8] | 0.011 | 0.059 | −0.110 [−0.151, −0.068] |
| P+S+Self | 73.0 [68.0, 77.5] | +15.5 [+9.3, +21.4] | <0.001 | 0.046 | −0.122 [−0.165, −0.080] |
| Strat | 68.8 [63.6, 73.5] | +11.2 [+5.6, +16.7] | 0.001 | 0.065 | −0.103 [−0.146, −0.060] |
| Self | 56.7 [51.3, 61.9] | −0.9 [−4.2, +2.4] | 1.000 | 0.175 | +0.006 [−0.018, +0.030] |

![EV loss by configuration](../results/headline/blackjack_ev_loss.png)

*Figure 1. Change in EV loss per first decision against baseline (betting units), with 95% CIs, by configuration, model and test set ("Natural hands" in the figure is the dealt set). Below zero is better. Accuracy by configuration is in `results/blackjack/charts/accuracy_by_config.png`.*

**What the tables show.**

- *7b:* the probability tool does most of the work on dealt hands. Prob alone gives +11.9 points and roughly halves EV loss (0.336 → 0.161). Adding strategy rules or the self-check on top changes little (+13.3 and +13.0). Strategy rules alone raise accuracy (+6.5) but do not lower EV loss (+0.002). On the scenario set, no 7b accuracy difference survives Holm correction, though several EV-loss CIs lie below zero.
- *14b:* the strategy rules do most of the work. Strat alone gives +18.5 on dealt hands and +11.2 on scenarios. The probability tool helps less on dealt hands (+5.1). It does not help scenario accuracy (−3.6, not significant), though it still lowers EV loss (−0.052). The full stack (P+S+Self) is the best configuration on both sets: 73.8% dealt and 73.0% scenario.
- *Self-check alone* gives small gains at best: +2.0 for 7b dealt (significant), +1.8 for 14b dealt (Holm p 0.076), and nothing on 14b scenarios.

#### 5.1.3 Where the strategy rules apply (coverage)

Source: `results/blackjack/tables/coverage.tex`. The table gives accuracy (%) on cells the eight rules cover and on cells they do not. Dealt set: 790 covered and 118 uncovered decisions. Scenario: 225 covered and 105 uncovered cells. These numbers are descriptive only.

| Model | Config | Dealt covered | Dealt uncovered | Scenario covered | Scenario uncovered |
|---|---|---|---|---|---|
| 7b | Baseline | 36.8 | 44.1 | 42.2 | 51.4 |
| 7b | Prob | 51.3 | 39.0 | 47.6 | 44.8 |
| 7b | P+S | 54.6 | 28.0 | 50.2 | 41.0 |
| 7b | P+S+Self | 54.2 | 28.0 | 49.3 | 41.0 |
| 7b | Strat | 44.2 | 44.9 | 52.0 | 48.6 |
| 7b | Self | 39.0 | 44.9 | 44.4 | 52.4 |
| 14b | Baseline | 52.9 | 55.1 | 58.7 | 55.2 |
| 14b | Prob | 62.0 | 33.1 | 61.8 | 37.1 |
| 14b | P+S | 70.3 | 44.1 | 77.8 | 45.7 |
| 14b | P+S+Self | 78.4 | 43.2 | 85.8 | 45.7 |
| 14b | Strat | 75.4 | 46.6 | 79.6 | 45.7 |
| 14b | Self | 54.9 | 55.1 | 59.6 | 50.5 |

The Wilson CIs for every cell are in `coverage.tex`. For example, 14b Prob on dealt uncovered cells: 33.1 [25.2, 42.0].

The pattern is the same for both models. The gains come on covered cells. On uncovered cells, accuracy falls in every configuration that includes the probability tool. The clearest case is 14b Prob on dealt hands, where uncovered accuracy falls from 55.1% to 33.1%. One reading is that the tool's bust and dealer numbers push the model toward a simple "do not bust" rule, which is wrong in the uncovered cells (mostly soft hands and pairs). This is our interpretation; we did not test it directly.

![Accuracy on covered and uncovered cells](../results/blackjack/charts/coverage_by_config.png)

*Figure 2. Accuracy on cells the eight strategy rules cover and on cells they do not, by configuration. Filled dots are covered cells, open dots uncovered ("Natural run" in the figure is the dealt set). Gains come on covered cells; configurations with the probability tool lose accuracy on uncovered cells.*

Per-cell heatmaps are in `results/blackjack/charts/scenario_heatmap_qwen2.5-7b.png` and `scenario_heatmap_qwen2.5-14b.png`.

#### 5.1.4 What the self-check does

Source: `results/blackjack/summary.md`.

- A *flip* is a decision where the second answer differs from the first.
- A *fix* turns a wrong first answer into the right one.
- A *break* turns a right first answer into a wrong one.
- A *wrong → wrong* flip swaps one wrong answer for another.

| Model | Config | Set | n | First → final acc. % | Flips | Fixes | Breaks | Wrong → wrong |
|---|---|---|---|---|---|---|---|---|
| 7b | P+S+Self | dealt | 908 | 51.1 → 50.8 | 15 | 3 | 6 | 6 |
| 7b | P+S+Self | scenario | 330 | 47.3 → 46.7 | 3 | 0 | 2 | 1 |
| 7b | Self | dealt | 908 | 37.8 → 39.8 | 47 | 27 | 9 | 11 |
| 7b | Self | scenario | 330 | 45.2 → 47.0 | 11 | 7 | 1 | 3 |
| 14b | P+S+Self | dealt | 908 | 66.9 → 73.8 | 107 | 84 | 21 | 2 |
| 14b | P+S+Self | scenario | 330 | 67.9 → 73.0 | 27 | 20 | 3 | 4 |
| 14b | Self | dealt | 908 | 53.2 → 55.0 | 151 | 44 | 28 | 79 |
| 14b | Self | scenario | 330 | 56.7 → 56.7 | 45 | 15 | 15 | 15 |

The 7b model rarely changes its answer when it has the tool and rules (15 flips in 908). The 14b model changes its answer much more often.

- *With the tool and rules in the prompt:* the 14b model's changes are mostly fixes (84 fixes against 21 breaks on dealt hands).
- *With Self alone:* it changes 151 answers, but fixes and breaks nearly balance (44 against 28), and most changes go from one wrong answer to another (79).

So, for 14b, the self-check helped only in combination with the rules and the tool. We cannot tell whether the anchor was the rules, the tool or both, because we did not run a Strat+Self configuration. This is consistent with the finding that LLMs do not reliably correct themselves without outside feedback (Huang et al., 2023).

The first answers in the 14b scenario self-check runs do not exactly match the matching runs without self-check: 67.9% against 67.6% for P+S, and 56.7% against 57.6% for the baseline. The prompts are the same at temperature 0, so this is likely small run-to-run GPU nondeterminism.

Figure: `results/blackjack/charts/self_eval_flips.png`.

### 5.2 Poker

#### 5.2.1 Exploit rate: does memory help?

Source: `results/headline/headline.md`, built from `compare_*/comparison.json` and `holm.json`.

- Each comparison pairs the 500 seed pairs, except the station comparisons. For the station, only pairs with an exploit spot in both deals count: 487 (7b plain), 455 (7b tools), 483 (14b plain) and 460 (14b tools).
- Holm p is computed across the three bots within each comparison.

**qwen2.5:7b**

| Comparison | Bot | Before | After | Diff pp [95% CI] | p | Holm p |
|---|---|---|---|---|---|---|
| plain → memory | Station | 67.0% | 63.1% | −3.9 [−5.7, −2.1] | <0.001 | <0.001 |
| plain → memory | Maniac | 91.0% | 92.5% | +1.6 [+0.3, +2.8] | 0.011 | 0.011 |
| plain → memory | Rock | 68.4% | 80.2% | +11.7 [+8.1, +15.5] | <0.001 | <0.001 |
| tools → tools+memory | Station | 81.0% | 72.7% | −8.3 [−11.1, −5.5] | <0.001 | <0.001 |
| tools → tools+memory | Maniac | 51.3% | 65.1% | +13.8 [+10.6, +17.2] | <0.001 | <0.001 |
| tools → tools+memory | Rock | 64.1% | 70.7% | +6.6 [+3.3, +10.1] | <0.001 | <0.001 |

**qwen2.5:14b**

| Comparison | Bot | Before | After | Diff pp [95% CI] | p | Holm p |
|---|---|---|---|---|---|---|
| plain → memory | Station | 66.7% | 64.2% | −2.5 [−5.9, +1.0] | 0.163 | 0.163 |
| plain → memory | Maniac | 76.4% | 65.9% | −10.6 [−13.0, −8.1] | <0.001 | <0.001 |
| plain → memory | Rock | 57.8% | 85.5% | +27.7 [+22.6, +32.8] | <0.001 | <0.001 |
| tools → tools+memory | Station | 83.3% | 85.1% | +1.9 [−1.0, +4.7] | 0.197 | 0.197 |
| tools → tools+memory | Maniac | 68.8% | 61.7% | −7.1 [−9.7, −4.4] | <0.001 | <0.001 |
| tools → tools+memory | Rock | 65.2% | 83.8% | +18.6 [+14.6, +22.7] | <0.001 | <0.001 |

Exploit spot counts per run are in `results/poker*/summary.csv`. For example, 7b plain against the maniac had 3,085 spots, and 14b memory against the rock had 613.

![Change in exploit rate from memory](../results/headline/poker_exploit_diff.png)

*Figure 3. Change in exploit rate from adding memory, with 95% bootstrap CIs, for each model, comparison and leak bot. Points above zero mean memory helped. Panels, left to right: 7b plain → memory, 7b tools → tools+memory, 14b plain → memory, 14b tools → tools+memory.*

More figures: `exploit_by_bot.png` and `exploit_over_match.png` under `results/poker/figures/` and `results/poker_qwen2.5-14b/figures/`.

**What the tables show.**

- *Rock:* memory raises the exploit rate in all four comparisons. The gain is larger for 14b (+27.7 and +18.6) than for 7b (+11.7 and +6.6). Part of this gap is the starting point: plain 14b began lower against the rock (57.8%, against 68.4% for 7b).
- *Maniac:* the result depends on the model. For 7b, memory helps a little without tools (+1.6) and a lot with tools (+13.8). For 14b, memory hurts both with and without tools (−10.6 and −7.1).
- *Station:* memory hurts 7b (−3.9 and −8.3) and makes no significant difference for 14b.

So memory is not a general gain. It helps reliably against one bot, the rock.

#### 5.2.2 Which habits changed

Sources: `results/headline/headline.md`, `hcc_analysis_log_7b.md` and `hcc_analysis_log_14b.md`. These are secondary metrics, not corrected for multiple tests. Values are before → after, with the paired difference in points.

**Rock.** The rock gain comes almost entirely from preflop opens, that is, raising first to steal the rock's blinds.

- 7b: opens went 86.4% → 98.6% plain (+12.2 [+9.2, +15.4]) and 63.0% → 73.6% with tools (+10.6 [+8.0, +13.4]).
- 14b: opens went 59.8% → 97.8% plain (+38.0 [+33.6, +42.4]) and 63.2% → 85.4% with tools (+22.2 [+18.6, +26.0]).

Memory also raised preflop opens against the control bot (Section 5.2.6), which has no blind-stealing leak. So part of the rock gain may be a general rise in aggression, not a response to the rock. Subtracting the control gain from the rock gain leaves:

| Model / setup | Rock gain | Control gain | Rock minus control |
|---|---|---|---|
| 7b plain | +12.2 | +7.3 | +4.9 |
| 7b tools | +10.6 | +11.6 | −1.0 |
| 14b plain | +38.0 | +15.7 | +22.3 |
| 14b tools | +22.2 | +4.9 | +17.3 |

This is a rough comparison across different matches, not a test. The two rates also count different spots: against the rock every open is from the button (500 spots); against the control it also counts big-blind raises after a limp (972 spots). And 7b plain against the rock was already near its ceiling (86.4%). It suggests the 14b rock gain is mostly specific to the rock, while the 7b gain could be general aggression.

The other half of the rock exploit, folding to its bets with weak hands, did not improve. Fold-to-bet against the rock fell in every comparison:

- 7b plain: 8.2% → 5.5%, p 0.3158, 70 pairs.
- 7b tools: 64.8% → 42.2%, −22.6 [−38.1, −9.1], p 0.0018, 46 pairs.
- 14b plain: 29.0% → 19.5%, p 0.075, 79 pairs.
- 14b tools: 56.1% → 50.6%, p 0.554.

Against a bot that only bets strong hands, folding less is the wrong direction. Memory raised preflop opens against the rock. It did not increase folding to the rock's bets; fold-to-bet fell in all four comparisons, significantly only for 7b with tools (uncorrected).

**Maniac.** The two models moved in opposite directions.

- *7b:* memory lowered fold-to-bet, from 12.0% to 9.8% plain (−2.1 [−3.5, −0.8]) and from 49.1% to 35.7% with tools (−13.4 [−16.8, −10.2]). That is the right direction against a bot that never folds and bets anything.
- *14b:* memory raised fold-to-bet, from 25.6% to 37.7% plain (+12.1 [+9.8, +14.5]) and from 33.9% to 39.9% with tools (+5.9 [+3.4, +8.5]). That is the wrong direction, and it matches the drop in exploit rate.

The 14b tools+memory model did call down more on the river (25/40, 62.5% → 23/28, 82.1%; +19.6 [+3.0, +36.9], p 0.0236), but these counts are small.

**Station.** Memory raised the bluff rate in all four comparisons:

- 7b plain: 19.7% → 22.0%, +2.2 [+1.4, +3.0].
- 7b tools: 10.0% → 14.9%, +4.9 [+3.5, +6.4].
- 14b plain: 15.4% → 18.6%, +3.2 [+1.2, +5.1].
- 14b tools: 3.2% → 6.8%, +3.6 [+2.4, +4.8].

The bluff rate also rose against the control bot in all four setups (+1.1 to +3.9; not significant for 14b with tools; Section 5.2.6), so this may be a general effect of having notes rather than a response to the station. Bluffing a bot that never folds is a pure loss, which is why the station exploit rate fell for 7b. For 14b, value betting also rose (plain 69.6% → 83.1%, +13.5 [+10.0, +17.0]; tools 79.8% → 90.6%, +10.8 [+7.5, +14.0]). That roughly cancelled the extra bluffs in the exploit rate.

#### 5.2.3 Tools versus memory

Tools often change the exploit rate more than memory does, but not always for the better. In 4 of 6 bot-model cells (one by 0.5 points) the plain → tools change is larger than the tools → tools+memory change, and in 3 of 6 it is larger than the plain → memory change. These comparisons read across rows of the tables above. We did not run a paired test of plain against tools, so they are descriptive only.

- *Station:* tools raise the exploit rate (7b 67.0% → 81.0%; 14b 66.7% → 83.3%).
- *Maniac:* tools lower it (7b 91.0% → 51.3%; 14b 76.4% → 68.8%).
- *Rock:* tools lower it for 7b (68.4% → 64.1%) and raise it for 14b (57.8% → 65.2%).

The tools also make the model much tighter. VPIP falls from 96.4–98.8% (7b plain) and 74.7–85.2% (14b plain) to 43.6–63.8% with tools (Section 5.2.5). A tighter model makes fewer bets with weak hands, which helps against the station (bluff rate against the station fell from 19.7% to 10.0% for 7b and from 15.4% to 3.2% for 14b). It also folds more, which hurts against the maniac. The tools are a bundle of three, so we cannot say which of them caused this.

#### 5.2.4 Notes are right; play changes less

Source: `results/headline/headline.md`.

- *Correct read:* the share of decisions made while the notes held a CONFIRMED hypothesis matching the bot's real habit.
- *Contradicted:* the share of reads, counted at every rewrite, where the model's own logged text pointed against that read's evidence. Each rewrite holds up to 3 reads, so the denominators below are classified-read counts, not rewrite counts (each match has 200 rewrites).

| Model | Setup | Bot | Correct read | Contradicted |
|---|---|---|---|---|
| 7b | memory | Station | 99.4% (3963/3987) | 6.7% (22/326) |
| 7b | memory | Maniac | 98.3% (4104/4173) | 1.3% (7/544) |
| 7b | memory | Rock | 97.4% (641/658) | 10.7% (49/459) |
| 7b | memory | Control | n/a | 2.1% (8/374) |
| 7b | tools+memory | Station | 99.5% (3475/3493) | 3.9% (21/545) |
| 7b | tools+memory | Maniac | 99.1% (2421/2442) | 2.3% (12/530) |
| 7b | tools+memory | Rock | 81.3% (486/598) | 32.4% (147/454) |
| 7b | tools+memory | Control | n/a | 3.5% (12/345) |
| 14b | memory | Station | 99.4% (3644/3665) | 0.0% (0/599) |
| 14b | memory | Maniac | 99.3% (2762/2781) | 0.0% (0/600) |
| 14b | memory | Rock | 98.6% (636/645) | 18.3% (106/579) |
| 14b | memory | Control | n/a | 0.0% (0/598) |
| 14b | tools+memory | Station | 99.5% (3508/3526) | 0.0% (0/599) |
| 14b | tools+memory | Maniac | 98.7% (2478/2510) | 0.0% (0/600) |
| 14b | tools+memory | Rock | 97.8% (615/629) | 0.0% (0/600) |
| 14b | tools+memory | Control | n/a | 0.0% (0/599) |

In 11 of 12 leak-bot matches, the notes held a correct confirmed read for 97.4% to 99.5% of decisions. The exception is 7b tools+memory against the rock (81.3%), which is also the match with the most contradicted text (32.4%). The 14b model's own text almost never contradicted the evidence, except against the rock without tools (18.3%).

This high accuracy is partly the harness's work. CONFIRMED status comes from counts the harness keeps, and the harness writes the evidence lines the model sees. So "correct read" mostly says that the right habit was in front of the model, not that the model worked the habit out.

Even so, the gap between notes and play is large.

- *Maniac:* the 14b model had a correct read on 99.3% of decisions (plain) and still folded more than before.
- *Station:* all four setups had correct reads above 99%, and every one of them bluffed more.

Memory reliably put the right habit in the prompt; play followed it only in part, at both model sizes.

The control bot has no true habit, so it has no correct-read rate. The notes still held some CONFIRMED read for most decisions against it: 92.8% (7b memory), 31.1% (7b tools+memory), 98.4% (14b memory) and 99.1% (14b tools+memory), computed from each run's `memory.jsonl` and `decisions.jsonl`. The most-held keys were `faced_bet.continue.flop` (7b memory), `preflop.no_raise` (14b memory) and `faced_bet.continue` (14b tools+memory).

Figure: `results/poker/figures/memory_timeline.png`.

#### 5.2.5 Chips won (bb/100)

Sources: `results/poker/summary.csv`, `results/poker/tools/summary.csv`, and the same under `results/poker_qwen2.5-14b/`. Each cell gives bb/100 per run with a 95% CI (mean ± 1.96 SE over seed pairs), rounded to whole numbers.

**qwen2.5:7b**

| Setup | Station | Maniac | Rock | Control | VPIP % (range over bots) |
|---|---|---|---|---|---|
| plain | 310 [186, 433] | −1249 [−1584, −913] | −166 [−305, −28] | −1697 [−1936, −1458] | 96.4–98.8 |
| memory | 23 [−74, 120] | −1360 [−1683, −1038] | −80 [−204, 44] | −1850 [−2065, −1635] | 99.3–99.6 |
| tools | 222 [113, 331] | −164 [−410, 82] | 23 [1, 44] | −831 [−1043, −619] | 43.6–61.8 |
| tools+memory | 435 [299, 572] | 138 [−151, 426] | −73 [−137, −8] | −1059 [−1271, −846] | 56.1–74.0 |

**qwen2.5:14b**

| Setup | Station | Maniac | Rock | Control | VPIP % (range over bots) |
|---|---|---|---|---|---|
| plain | 133 [18, 247] | 75 [−232, 381] | −90 [−175, −5] | −716 [−916, −516] | 74.7–85.2 |
| memory | 153 [64, 241] | −634 [−883, −385] | −84 [−178, 11] | −991 [−1184, −797] | 64.8–97.5 |
| tools | 237 [164, 309] | 193 [−86, 471] | 7 [−42, 55] | −403 [−580, −226] | 43.8–63.8 |
| tools+memory | 427 [323, 531] | 377 [115, 640] | 44 [−1, 89] | −415 [−580, −250] | 48.0–88.1 |

**Paired bb/100 differences (memory effect).** Source: `compare_*/comparison.json`. Each cell gives the difference, its bootstrap 95% CI and p.

| Model | Comparison | Station | Maniac | Rock |
|---|---|---|---|---|
| 7b | plain → memory | −287 [−439, −136], p 0.0002 | −112 [−543, 324], p 0.593 | 86 [−20, 193], p 0.120 |
| 7b | tools → tools+memory | 213 [81, 350], p 0.0018 | 302 [−30, 642], p 0.077 | −95 [−161, −36], p 0.0004 |
| 14b | plain → memory | 20 [−124, 159], p 0.796 | −708 [−1070, −346], p 0.0004 | 6 [−100, 114], p 0.915 |
| 14b | tools → tools+memory | 190 [97, 287], p < 0.0001 | 185 [−64, 430], p 0.145 | 37 [−1, 82], p 0.056 |

bb/100 is not corrected for multiple tests, and it does not always agree with the exploit rate.

- *Rock, 7b with tools:* memory raised the exploit rate (+6.6) but lost chips (−95 bb/100, p 0.0004). The extra preflop raises did not pay, probably because the model kept calling the rock's strong bets (Section 5.2.2).
- *Station, with tools:* memory won more chips for both models (+213 and +190), even though 7b's exploit rate fell.
- *Maniac, 14b without tools:* memory lost 708 bb/100 (p 0.0004), which agrees with the exploit-rate drop.

The CIs here are wide. We planned for bb/100 noise of about ±80 at 1,000 hands (`docs/poker-plan.md`, decision 4). The observed per-run CI half-widths range from about 21 (7b tools vs rock) to about 335 (7b plain vs maniac). Against the maniac, whose aggressive betting makes pots large, bb/100 differences are rarely significant.

Plain 7b plays nearly every hand and raises most of them (VPIP 96.4–99.6%, PFR 87.3–98.6% across plain and memory). It loses heavily to the maniac and the control bot. Tools cut 7b's VPIP to 43.6–61.8% and cut its loss to the control bot by about half (−1697 → −831).

In chips, tools+memory has the highest point estimate against the station and the maniac for both models. Against the control bot, and against the rock for 7b, tools alone is as good or better. Against the rock for 14b, tools+memory is higher (44 against 7; difference +37 [−1, 82], p 0.056). For 14b, both tools and tools+memory have positive point estimates against all three leak bots (tools: +237, +193, +7; tools+memory: +427, +377, +44), but the tools+memory CI against the rock includes zero ([−1, 89]).

Fallback (unreadable reply) rates were at most 0.1% (7b memory vs the station: 4 of 3,987 decisions).

Seconds per decision:

| Model | Plain | Tools |
|---|---|---|
| 7b | about 2.3–2.5 | 4.4–5.6 |
| 14b | 4.3–5.4 | 8.0–9.2 |

Figures: `results/poker/figures/bb100_by_bot.png` and `fallback_clamp.png`.

#### 5.2.6 Control bot

The control bot has no single leak, so it tests whether memory makes the model worse against a sensible opponent. Source: `results/headline/headline.md`.

| Model | Comparison | bb/100 diff [95% CI] | p |
|---|---|---|---|
| 7b | plain → memory | −153 [−402, +93] | 0.208 |
| 7b | tools → tools+memory | −228 [−462, −3] | 0.047 |
| 14b | plain → memory | −275 [−525, −27] | 0.029 |
| 14b | tools → tools+memory | −12 [−182, +161] | 0.912 |

All four point estimates are negative, and two have CIs below zero (uncorrected). In every control match, memory made the model open more hands preflop:

- 7b plain: +7.3 [+5.4, +9.3], p < 0.001.
- 7b tools: +11.6 [+9.2, +14.1].
- 14b plain: +15.7 [+11.9, +19.6].
- 14b tools: +4.9 [+3.0, +6.9].

The bluff rate also rose in all four matches (+2.3, +3.9, +3.9, +1.1), significantly in three (the 14b tools rise has p 0.150). The control bot's own bluffs are about 5% of the spots where it is checked to. So the notes seem to push the model toward more aggression, even when the opponent has no habit to exploit.

Only one control match showed lock-in (Section 4.2): 7b tools+memory, 1 read, held for a mean of 10.0 hands. Lock-in was 0 in every other control match.

---

## 6. Discussion

**Answers to the research questions.**

1. *Probability tool (RQ1):* yes for 7b on dealt hands (+11.9 points, EV loss roughly halved). Smaller for 14b (+5.1 dealt, −3.6 n.s. on scenarios), though it lowered EV loss on both sets.
2. *Strategy rules (RQ2):* yes, strongly for 14b (+18.5 dealt, +11.2 scenario), less for 7b (+6.5 dealt). The gains came on covered cells.
3. *Self-check (RQ3):* alone, at most about 2 points. For 14b, combined with rules and tool, it added about 7 points.
4. *Model size (RQ4):* the effects differ by model, but we answer this descriptively; we did not run a model-by-configuration interaction test.
5. *Memory and exploitation (RQ5):* memory raised the exploit rate against the rock in all four comparisons and against the maniac for 7b. It lowered it against the station for 7b and against the maniac for 14b.
6. *Memory with tools (RQ6):* the pattern by bot is similar with and without tools. The largest difference is the 7b maniac (+1.6 plain, +13.8 with tools); the 14b rock gain is also smaller with tools (+18.6 against +27.7).
7. *Notes versus play (RQ7):* the notes were almost always right, but play followed them only in part.

**Blackjack: the right help depends on the model.** The 7b model gains most from numbers (the probability tool). The 14b model gains most from rules (the strategy principles). Rules helped 14b far more than 7b (+18.5 against +6.5 on dealt hands). One possible explanation is that the larger model applies written rules more reliably; we did not test this directly. The coverage split fits that reading:

- 7b Strat gains on covered cells mainly on scenarios (42.2 → 52.0) and less on dealt hands (36.8 → 44.2).
- 14b Strat gains strongly on both (52.9 → 75.4 dealt, 58.7 → 79.6 scenario).

On uncovered cells, accuracy fell in every configuration with the probability tool, for both models. One reading is that the tool gives bust chances, not the value of each action, and the model treats "avoid busting" as the goal. The tool is not the only cause: 14b Strat, which has no tool, also drops on uncovered cells (55.1 → 46.6 dealt, 55.2 → 45.7 scenario).

**The 14b self-check helped only with something to check against.** With no extra information, the 14b model changes 151 of 908 answers and gains only +1.8 points. With the rules and tool in the prompt, it changes 107 answers and gains about 7 points (66.9 → 73.8), mostly through fixes (84 against 21 breaks). The anchor could be the rules, the tool or both. The 7b model barely changes its answers at all.

**Poker: information given versus information used.** Memory reliably put the right habit in the prompt: the notes held a correct confirmed read on 97.4–99.5% of decisions in 11 of 12 leak-bot matches. Play followed the notes only in part.

- Against the rock, memory raised preflop opens but did not increase folding to the rock's bets.
- Against the station, the model bluffed more, which is the wrong move. The bluff rate also rose against the control bot in all four setups (+1.1 to +3.9), so this may be a general effect of having notes.
- Against the maniac, the 14b model folded more after its notes said the maniac bets everything.
- The largest exploit gains were against the rock for 14b (+27.7 and +18.6), and they mostly survive subtracting the control. 7b with tools also gained against the maniac (+13.8; fold-to-bet 49.1% → 35.7%), though its fold-to-bet fell against the control bot too (−7.9 [−10.8, −5.1]), so part of that drop may be general.

Some of the memory effect may not be about the bot at all. Memory raised preflop opens and bluffs against the control bot too. Once the control gain is subtracted, most of the 14b rock gain remains, but less than half of the 7b plain gain (4.9 of 12.2) and none of the 7b tools gain does (Section 5.2.2).

**Model size.** The 14b model is better at blackjack in every configuration and gains more from the strategy rules. In poker, scale is not a clean win. 14b gains more from memory against the rock (+27.7 against +11.7, plain), but it is also the only model that memory hurts against the maniac. The 14b model's own text contradicted the evidence less often (0% in 7 of 8 memory matches, against 1.3–32.4% of reads for 7b), yet its play against the maniac still went the wrong way.

**Tools versus memory.** In poker, tools often changed the exploit rate more than memory did (4 of 6 bot-model cells against the tools → tools+memory change, one of them by 0.5 points; 3 of 6 against plain → memory). Tools made both models much tighter and roughly halved 7b's loss to the control bot. Tighter play meant fewer weak-hand bets against the station but more folds against the maniac. No setup beat all three leak bots by a clear margin.

**Related findings.** Other work reports that memory effects in poker depend on the model (Poker Arena, arXiv 2606.13815), and LLMs show confirmation bias, holding on to a belief after evidence should overturn it (DERELAB, arXiv 2608.30413). Lock-in is the poker version of that failure. With count-based gating we saw almost no lock-in; we did not run without gating, so we cannot say the gating caused this. [TODO: tie to the Related Work section once merged.]

---

## 7. Threats to validity and limitations

**Design.**

- **No placebo-memory condition.** We did not run a setup with a notes block of the same length but no information about the bot. Some memory effects, such as more preflop opens and bluffs against the control bot, may come from having any notes at all.
- **Tools are a bundle.** The poker tools (equity, preflop chart, self-check) were always switched on together, so we cannot say which one caused a change.
- **Exploit spots depend on the model's own play.** Which spots occur, and how many, depends on what the model did earlier in the hand. Two setups can be scored on different sets of spots.
- **One run per configuration.** Each configuration-model pair ran once. We have no run-to-run spread.
- **One prompt wording.** Each harness part has one prompt wording. Other wordings could give different results.
- **Exploit thresholds are our choices.** The cutoffs (0.30, 0.40–0.65, 0.60) are ours. All rules were fixed after the Mac pilots and before the first HCC poker run; the maniac rule changed once (Section 4.2).
- **Blackjack has no Strat+Self configuration**, so we cannot separate the rules' and the tool's role in the 14b self-check gain.

**Measurement.**

- **Two models from one family.** Both are Qwen 2.5 models. We cannot say the results hold for other model families or larger sizes.
- **Temperature 0 is not fully repeatable.** The same prompt gave a different first action on 9 of 22 comparable decisions between the Mac and HCC. Even on HCC, the first answers in two 14b scenario self-check runs differed slightly from the matching runs without self-check (Section 5.1.4).
- **Blackjack baselines differ by denominator.** Milestone 2 (41.7%), the HCC v3 reference run (40.8%) and the ablation baseline (37.8%) count different decisions on different setups. We compare only the ablation numbers with each other.
- **The probability tool gives no per-action EV.** A tool that gave the EV of each action would likely help more. We chose not to give it, so the model still had to decide.
- **Poker equity ignores the opponent's range.** Both the equity tool and the exploit-rate scoring compute equity against a random hand, not against the hands the bot actually plays. Against the rock, whose bets mean strong hands, this overstates the model's equity.
- **The memory-read measure is generous.** The harness sets CONFIRMED status from counts, so a high correct-read rate partly reflects the harness, not the model.
- **The final memory rewrite is never used.** The last rewrite in each match comes after the last decision.
- **"Clamped" has two meanings in the logs.** In `fallback_clamp.png` it means the engine adjusted a chosen raise to a legal size (or turned it into a call when no raise was legal). The parser's separate "clamped" status, an off-menu raise mapped to a menu raise, is not in that figure.
- **bb/100 is noisy.** At 1,000 hands, per-run CIs reach about ±335 bb/100, much wider than the ±80 we planned for. We did not use variance reduction such as AIVAT, so we treat exploit rate as primary and bb/100 as secondary.
- **No strong-opponent test.** We planned a match against Slumbot, a public heads-up poker bot (plan decision 11), but did not run it.
- **Several tests are not corrected** for multiple comparisons: the control-bot tests, the habit metrics and bb/100.

---

## 8. Conclusion

The harness matters, but which part matters depends on the model and the game.

In blackjack, the exact probability tool helped the 7B model most (+11.9 points on dealt hands). Written strategy rules helped the 14B model most (+18.5). The 14B model's self-check added real gains only in combination with the rules and tool. The gains came on the cells the rules covered. On uncovered cells, accuracy fell with the probability tool, and also with the rules alone for 14B; one reading is that the tool pushes the model toward avoiding busts.

In poker, opponent memory produced notes that were almost always right, but play followed them only in part. Memory raised both models' preflop opens against a tight opponent, though part of that rise (for 7B with tools, all of it) also appeared against the control bot. It did not raise folding to that opponent's bets, and it went with more bluffing against a player who never folds. Its largest exploit gains were against the rock for 14B (+27.7 and +18.6). For 7B with tools it also helped against the maniac (+13.8), though fold-to-bet fell against the control bot too (−7.9). For the 14B model, it made play against the maniac worse.

For small models, giving the right information was easier than getting the model to use it. Future work could add a placebo-memory condition, test the poker tools one at a time, try a per-action EV tool in blackjack and range-aware equity in poker, and use larger or different model families.

---

## References

[TODO: final reference list and BibTeX; confirm author lists and years for the arXiv entries.]

- Huang, J. et al. (2023). Large language models cannot self-correct reasoning yet. arXiv:2310.01798.
- Newcombe, R. G. (1998). Improved confidence intervals for the difference between binomial proportions based on paired data. *Statistics in Medicine*, 17(22), 2635–2650. (We use method 10.)
- Singla, P., Garg, S., & Singh, V. (2026). Poker Arena: Multi-axis profiling of strategic reasoning and memory in LLMs. arXiv:2606.13815.
- Sadhu, J., Shahad, S., & Marino, K. (2026). DERELAB: Probing defeasible reasoning and confirmation bias in LLMs with a generative benchmark. arXiv:2608.30413.
- Qwen Team (2024). Qwen2.5 technical report. arXiv:2412.15115.
- Shackleford, M. (n.d.). Blackjack basic strategy. Wizard of Odds.
- Other related work from `docs/research/`, to place in Related Work: GTO Wizard Benchmark (arXiv:2603.23660), PokerSkill (2605.30094), Suspicion-Agent (2309.17277), ToolPoker (2602.00528), Agent-Pro (2402.17574), PokerBench (2501.08328), Hypothetical Minds (2407.07086), ExpeL (2308.10144), Generative Agents (2304.03442), Readable Minds (2604.04157).
