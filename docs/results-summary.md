# Results summary (all HCC runs complete, 2026-12-02)

A quick reference for the report (due Dec 17) and the presentation (Dec 8).
All numbers come from generated files; the source of each section is listed.
The report outputs are committed: `results/blackjack/`, `results/headline/`,
`results/poker/` (7b) and `results/poker_qwen2.5-14b/` (tables, charts as PNG and PDF,
summaries). The raw poker matches (`results/poker_runs/`) are not; to rebuild them,
unpack the `hcc_*.tar.gz` archives, then rerun `scripts/headline.py --out results/headline`.

## Blackjack (source: `results/blackjack/`, label v3)

- 24 runs, 0 missing, 0 invalid first decisions (the 7b natural baseline has 6/1,240 invalid across all decisions).
- qwen2.5:14b with Prob+Strat+Self is the best setup: **73.8% natural / 73.0% scenario**
  correct, against a baseline of 53.2% / 57.6%.
- 14b Strat alone: +18.5 pp on natural hands.
- 7b Prob: +11.9 pp on natural hands. No 7b config is significant on scenarios.
- 14b Prob lowers *accuracy on uncovered cells* (natural) from 55.1% to 33.1%; the prob tool hurts uncovered cells in every config that includes it.
- Self-check with the 14b on P+S fixed 84 decisions and broke 21.

## Poker: exploit rate, memory vs no memory (source: `results/headline/headline.md`)

Each row is the change in exploit rate from adding memory, in percentage points (pp),
with the Holm-corrected p-value. Holm is a correction for testing three bots at once.

| Model | Comparison | Calling station | Maniac | Rock |
|---|---|---|---|---|
| 7b | plain → memory | −3.9 (p<.001) | +1.6 (p=.011) | +11.7 (p<.001) |
| 7b | tools → tools+memory | −8.3 (p<.001) | +13.8 (p<.001) | +6.6 (p<.001) |
| 14b | plain → memory | −2.5 (p=.163, n.s.) | −10.6 (p<.001) | **+27.7** (p<.001) |
| 14b | tools → tools+memory | +1.9 (p=.197, n.s.) | −7.1 (p<.001) | **+18.6** (p<.001) |

**Takeaways**

1. Memory raises **exploit rate** against the **rock** in all four comparisons (in chips it does not: 7b tools→tools+memory loses −95.45 bb/100, p 0.0004). The gain is preflop opens; fold-to-bet vs the rock moved the wrong way in all four. Larger for the 14b.
2. Memory does not help in general. Against the maniac, the 14b gets *worse* with memory.
   Against the calling station, the effect is negative or null.
3. The notes are almost always right: they read the bot's habit correctly 97–99% of
   the time. The one exception is 7b tools_memory vs rock, at 81%. Behaviour changes
   much less than the notes do, so the bottleneck is acting on the read, not making it.
4. The 14b's notes almost never contradict themselves (0% contradictions everywhere
   except memory vs rock, at 18%). The 7b's notes contradict themselves 1–32% of the time.

## Poker: winnings (bb/100, point estimates; source: `summary.csv` files)

bb/100 means big blinds won per 100 hands.

| Model | Setup | Calling station | Maniac | Rock | Control |
|---|---|---|---|---|---|
| 7b | plain | +310 | −1249 | −166 | −1697 |
| 7b | memory | +23 | −1360 | −80 | −1850 |
| 7b | tools | +222 | −164 | +23 | −831 |
| 7b | tools_memory | +435 | +138 | −73 | −1058 |
| 14b | plain | +133 | +75 | −90 | −716 |
| 14b | memory | +152 | −634 | −84 | −991 |
| 14b | tools | +237 | +192 | +7 | −403 |
| 14b | tools_memory | +427 | +377 | +44 | −415 |

- The control bot (no habit to exploit) beats every setup.
- In bb/100 point estimates, tools help more than memory (no paired plain-vs-tools test was run). In exploit rate, tools *lower* it vs the maniac at both sizes.
- 14b tools and 14b tools_memory both have positive point estimates vs all three habit bots; 14b tools_memory vs rock has CI [−0.77, 88.97], which includes 0.
- Fallback (unparseable reply) rates are ≤0.1% in every run.
