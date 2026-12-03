# Blackjack harness ablation (label `v3`, seed 2026)

## Method

- Accuracy: first decisions: decision_index 0 of each natural hand; the graded cell of each scenario; Wilson score 95% CIs.
- Difference vs the same model's baseline: Newcombe hybrid score for paired proportions (1998, method 10), 95%.
- Test: exact McNemar (two-sided binomial on the discordant pairs); Holm-Bonferroni within each family (natural, scenario), across all models and configs (natural: 10 tests, scenario: 10 tests).
- EV loss: mean EV loss per paired first decision, config minus baseline (units per 1-unit bet); normal-approximation 95% CI on the per-pair differences.
- Bold p values: Holm-adjusted p < 0.05. Covered/uncovered and flips are descriptive (not tested).

## Runs

| Model | Config | Kind | Folder |
|---|---|---|---|
| qwen2.5:7b | baseline | natural | `/Users/ikuchar/Desktop/projects/llm-casino-harness/.claude/worktrees/ablation-phase/runs/hcc_baseline_v3_seed2026` |
| qwen2.5:7b | baseline | scenario | `/Users/ikuchar/Desktop/projects/llm-casino-harness/.claude/worktrees/ablation-phase/runs/hcc_scenarios_v3_seed2026` |
| qwen2.5:7b | prob | natural | `/Users/ikuchar/Desktop/projects/llm-casino-harness/.claude/worktrees/ablation-phase/runs/hcc_baseline_v3_prob_seed2026` |
| qwen2.5:7b | prob | scenario | `/Users/ikuchar/Desktop/projects/llm-casino-harness/.claude/worktrees/ablation-phase/runs/hcc_scenarios_v3_prob_seed2026` |
| qwen2.5:7b | prob_strat | natural | `/Users/ikuchar/Desktop/projects/llm-casino-harness/.claude/worktrees/ablation-phase/runs/hcc_baseline_v3_prob_strat_seed2026` |
| qwen2.5:7b | prob_strat | scenario | `/Users/ikuchar/Desktop/projects/llm-casino-harness/.claude/worktrees/ablation-phase/runs/hcc_scenarios_v3_prob_strat_seed2026` |
| qwen2.5:7b | prob_strat_self | natural | `/Users/ikuchar/Desktop/projects/llm-casino-harness/.claude/worktrees/ablation-phase/runs/hcc_baseline_v3_prob_strat_self_seed2026` |
| qwen2.5:7b | prob_strat_self | scenario | `/Users/ikuchar/Desktop/projects/llm-casino-harness/.claude/worktrees/ablation-phase/runs/hcc_scenarios_v3_prob_strat_self_seed2026` |
| qwen2.5:7b | strat | natural | `/Users/ikuchar/Desktop/projects/llm-casino-harness/.claude/worktrees/ablation-phase/runs/hcc_baseline_v3_strat_seed2026` |
| qwen2.5:7b | strat | scenario | `/Users/ikuchar/Desktop/projects/llm-casino-harness/.claude/worktrees/ablation-phase/runs/hcc_scenarios_v3_strat_seed2026` |
| qwen2.5:7b | self | natural | `/Users/ikuchar/Desktop/projects/llm-casino-harness/.claude/worktrees/ablation-phase/runs/hcc_baseline_v3_self_seed2026` |
| qwen2.5:7b | self | scenario | `/Users/ikuchar/Desktop/projects/llm-casino-harness/.claude/worktrees/ablation-phase/runs/hcc_scenarios_v3_self_seed2026` |
| qwen2.5:14b | baseline | natural | `/Users/ikuchar/Desktop/projects/llm-casino-harness/.claude/worktrees/ablation-phase/runs/hcc_baseline_v3_seed2026_qwen2.5-14b` |
| qwen2.5:14b | baseline | scenario | `/Users/ikuchar/Desktop/projects/llm-casino-harness/.claude/worktrees/ablation-phase/runs/hcc_scenarios_v3_seed2026_qwen2.5-14b` |
| qwen2.5:14b | prob | natural | `/Users/ikuchar/Desktop/projects/llm-casino-harness/.claude/worktrees/ablation-phase/runs/hcc_baseline_v3_prob_seed2026_qwen2.5-14b` |
| qwen2.5:14b | prob | scenario | `/Users/ikuchar/Desktop/projects/llm-casino-harness/.claude/worktrees/ablation-phase/runs/hcc_scenarios_v3_prob_seed2026_qwen2.5-14b` |
| qwen2.5:14b | prob_strat | natural | `/Users/ikuchar/Desktop/projects/llm-casino-harness/.claude/worktrees/ablation-phase/runs/hcc_baseline_v3_prob_strat_seed2026_qwen2.5-14b` |
| qwen2.5:14b | prob_strat | scenario | `/Users/ikuchar/Desktop/projects/llm-casino-harness/.claude/worktrees/ablation-phase/runs/hcc_scenarios_v3_prob_strat_seed2026_qwen2.5-14b` |
| qwen2.5:14b | prob_strat_self | natural | `/Users/ikuchar/Desktop/projects/llm-casino-harness/.claude/worktrees/ablation-phase/runs/hcc_baseline_v3_prob_strat_self_seed2026_qwen2.5-14b` |
| qwen2.5:14b | prob_strat_self | scenario | `/Users/ikuchar/Desktop/projects/llm-casino-harness/.claude/worktrees/ablation-phase/runs/hcc_scenarios_v3_prob_strat_self_seed2026_qwen2.5-14b` |
| qwen2.5:14b | strat | natural | `/Users/ikuchar/Desktop/projects/llm-casino-harness/.claude/worktrees/ablation-phase/runs/hcc_baseline_v3_strat_seed2026_qwen2.5-14b` |
| qwen2.5:14b | strat | scenario | `/Users/ikuchar/Desktop/projects/llm-casino-harness/.claude/worktrees/ablation-phase/runs/hcc_scenarios_v3_strat_seed2026_qwen2.5-14b` |
| qwen2.5:14b | self | natural | `/Users/ikuchar/Desktop/projects/llm-casino-harness/.claude/worktrees/ablation-phase/runs/hcc_baseline_v3_self_seed2026_qwen2.5-14b` |
| qwen2.5:14b | self | scenario | `/Users/ikuchar/Desktop/projects/llm-casino-harness/.claude/worktrees/ablation-phase/runs/hcc_scenarios_v3_self_seed2026_qwen2.5-14b` |

## Qwen2.5-7B

| Config | Natural acc % [95% CI] | Δ pp [95% CI] | p Holm | ΔEV loss | Scenario acc % [95% CI] | Δ pp [95% CI] | p Holm | ΔEV loss | Invalid (nat / scn) |
|---|---|---|---|---|---|---|---|---|---|
| Baseline | 37.8 [34.7, 41.0] | --- | --- | --- | 45.2 [39.9, 50.5] | --- | --- | --- | 0 / 0 |
| Prob | 49.7 [46.4, 52.9] | +11.9 [+8.0, +15.8] | **<0.001** | -0.175 | 46.7 [41.4, 52.1] | +1.5 [-5.0, +8.0] | 1.000 | -0.050 | 0 / 0 |
| Prob + Strat | 51.1 [47.9, 54.3] | +13.3 [+9.3, +17.3] | **<0.001** | -0.178 | 47.3 [41.9, 52.7] | +2.1 [-4.2, +8.4] | 1.000 | -0.059 | 0 / 0 |
| Prob + Strat + Self | 50.8 [47.5, 54.0] | +13.0 [+9.0, +16.9] | **<0.001** | -0.174 | 46.7 [41.4, 52.1] | +1.5 [-4.9, +7.9] | 1.000 | -0.056 | 0 / 0 |
| Strat | 44.3 [41.1, 47.5] | +6.5 [+2.7, +10.3] | **0.004** | +0.002 | 50.9 [45.5, 56.3] | +5.8 [+0.3, +11.2] | 0.371 | -0.033 | 0 / 0 |
| Self | 39.8 [36.6, 43.0] | +2.0 [+0.7, +3.3] | **0.012** | -0.041 | 47.0 [41.7, 52.4] | +1.8 [+0.2, +3.5] | 0.422 | -0.021 | 0 / 0 |

Best config by scenario accuracy: **Strat** (50.9 [45.5, 56.3]%).

## Qwen2.5-14B

| Config | Natural acc % [95% CI] | Δ pp [95% CI] | p Holm | ΔEV loss | Scenario acc % [95% CI] | Δ pp [95% CI] | p Holm | ΔEV loss | Invalid (nat / scn) |
|---|---|---|---|---|---|---|---|---|---|
| Baseline | 53.2 [49.9, 56.4] | --- | --- | --- | 57.6 [52.2, 62.8] | --- | --- | --- | 0 / 0 |
| Prob | 58.3 [55.0, 61.4] | +5.1 [+1.4, +8.7] | **0.015** | -0.106 | 53.9 [48.5, 59.2] | -3.6 [-10.0, +2.8] | 1.000 | -0.052 | 0 / 0 |
| Prob + Strat | 66.9 [63.7, 69.8] | +13.7 [+10.1, +17.2] | **<0.001** | -0.142 | 67.6 [62.3, 72.4] | +10.0 [+4.1, +15.8] | **0.011** | -0.110 | 0 / 0 |
| Prob + Strat + Self | 73.8 [70.8, 76.5] | +20.6 [+17.0, +24.1] | **<0.001** | -0.161 | 73.0 [68.0, 77.5] | +15.5 [+9.3, +21.4] | **<0.001** | -0.122 | 0 / 0 |
| Strat | 71.7 [68.7, 74.5] | +18.5 [+15.1, +21.9] | **<0.001** | -0.147 | 68.8 [63.6, 73.5] | +11.2 [+5.6, +16.7] | **0.001** | -0.103 | 0 / 0 |
| Self | 55.0 [51.7, 58.2] | +1.8 [-0.1, +3.6] | 0.076 | -0.038 | 56.7 [51.3, 61.9] | -0.9 [-4.2, +2.4] | 1.000 | +0.006 | 0 / 0 |

Best config by scenario accuracy: **Prob + Strat + Self** (73.0 [68.0, 77.5]%).

## Covered vs uncovered cells (first decisions, descriptive)

| Model | Config | Natural covered | Natural uncovered | Scenario covered | Scenario uncovered |
|---|---|---|---|---|---|
| Qwen2.5-7B | Baseline | 36.8 [33.5, 40.3] (n=790) | 44.1 [35.4, 53.1] (n=118) | 42.2 [36.0, 48.8] (n=225) | 51.4 [42.0, 60.8] (n=105) |
| Qwen2.5-7B | Prob | 51.3 [47.8, 54.7] (n=790) | 39.0 [30.7, 48.0] (n=118) | 47.6 [41.1, 54.1] (n=225) | 44.8 [35.6, 54.3] (n=105) |
| Qwen2.5-7B | Prob + Strat | 54.6 [51.1, 58.0] (n=790) | 28.0 [20.7, 36.7] (n=118) | 50.2 [43.7, 56.7] (n=225) | 41.0 [32.0, 50.5] (n=105) |
| Qwen2.5-7B | Prob + Strat + Self | 54.2 [50.7, 57.6] (n=790) | 28.0 [20.7, 36.7] (n=118) | 49.3 [42.9, 55.8] (n=225) | 41.0 [32.0, 50.5] (n=105) |
| Qwen2.5-7B | Strat | 44.2 [40.8, 47.7] (n=790) | 44.9 [36.2, 53.9] (n=118) | 52.0 [45.5, 58.4] (n=225) | 48.6 [39.2, 58.0] (n=105) |
| Qwen2.5-7B | Self | 39.0 [35.6, 42.4] (n=790) | 44.9 [36.2, 53.9] (n=118) | 44.4 [38.1, 51.0] (n=225) | 52.4 [42.9, 61.7] (n=105) |
| Qwen2.5-14B | Baseline | 52.9 [49.4, 56.4] (n=790) | 55.1 [46.1, 63.8] (n=118) | 58.7 [52.1, 64.9] (n=225) | 55.2 [45.7, 64.4] (n=105) |
| Qwen2.5-14B | Prob | 62.0 [58.6, 65.3] (n=790) | 33.1 [25.2, 42.0] (n=118) | 61.8 [55.3, 67.9] (n=225) | 37.1 [28.5, 46.7] (n=105) |
| Qwen2.5-14B | Prob + Strat | 70.3 [67.0, 73.3] (n=790) | 44.1 [35.4, 53.1] (n=118) | 77.8 [71.9, 82.7] (n=225) | 45.7 [36.5, 55.2] (n=105) |
| Qwen2.5-14B | Prob + Strat + Self | 78.4 [75.3, 81.1] (n=790) | 43.2 [34.6, 52.2] (n=118) | 85.8 [80.6, 89.7] (n=225) | 45.7 [36.5, 55.2] (n=105) |
| Qwen2.5-14B | Strat | 75.4 [72.3, 78.3] (n=790) | 46.6 [37.9, 55.6] (n=118) | 79.6 [73.8, 84.3] (n=225) | 45.7 [36.5, 55.2] (n=105) |
| Qwen2.5-14B | Self | 54.9 [51.5, 58.4] (n=790) | 55.1 [46.1, 63.8] (n=118) | 59.6 [53.0, 65.8] (n=225) | 50.5 [41.1, 59.9] (n=105) |

## Self-evaluation flips (first decisions)

| Model | Config | Kind | n | First acc % | Final acc % | Flips | Fixes | Breaks | Wrong→wrong | Second reply invalid |
|---|---|---|---|---|---|---|---|---|---|---|
| Qwen2.5-7B | Prob + Strat + Self | Natural run | 908 | 51.1 | 50.8 | 15 | 3 | 6 | 6 | 0 |
| Qwen2.5-7B | Prob + Strat + Self | Scenario set | 330 | 47.3 | 46.7 | 3 | 0 | 2 | 1 | 0 |
| Qwen2.5-7B | Self | Natural run | 908 | 37.8 | 39.8 | 47 | 27 | 9 | 11 | 0 |
| Qwen2.5-7B | Self | Scenario set | 330 | 45.2 | 47.0 | 11 | 7 | 1 | 3 | 0 |
| Qwen2.5-14B | Prob + Strat + Self | Natural run | 908 | 66.9 | 73.8 | 107 | 84 | 21 | 2 | 0 |
| Qwen2.5-14B | Prob + Strat + Self | Scenario set | 330 | 67.9 | 73.0 | 27 | 20 | 3 | 4 | 0 |
| Qwen2.5-14B | Self | Natural run | 908 | 53.2 | 55.0 | 151 | 44 | 28 | 79 | 0 |
| Qwen2.5-14B | Self | Scenario set | 330 | 56.7 | 56.7 | 45 | 15 | 15 | 15 | 0 |

## Charts

### Accuracy by configuration

![Accuracy by configuration](charts/accuracy_by_config.png)

Vector: [`charts/accuracy_by_config.pdf`](charts/accuracy_by_config.pdf)

### Covered vs uncovered cells

![Covered vs uncovered cells](charts/coverage_by_config.png)

Vector: [`charts/coverage_by_config.pdf`](charts/coverage_by_config.pdf)

### Self-evaluation fixes and breaks

![Self-evaluation fixes and breaks](charts/self_eval_flips.png)

Vector: [`charts/self_eval_flips.pdf`](charts/self_eval_flips.pdf)

### Qwen2.5-7B: best config vs baseline (scenario cells)

![Qwen2.5-7B: best config vs baseline (scenario cells)](charts/scenario_heatmap_qwen2.5-7b.png)

Vector: [`charts/scenario_heatmap_qwen2.5-7b.pdf`](charts/scenario_heatmap_qwen2.5-7b.pdf)

### Qwen2.5-14B: best config vs baseline (scenario cells)

![Qwen2.5-14B: best config vs baseline (scenario cells)](charts/scenario_heatmap_qwen2.5-14b.png)

Vector: [`charts/scenario_heatmap_qwen2.5-14b.pdf`](charts/scenario_heatmap_qwen2.5-14b.pdf)

## LaTeX tables

`\input{...}` these (needs `\usepackage{booktabs}`):

- `tables/ablation_qwen2.5-7b.tex`: main table, qwen2.5:7b
- `tables/ablation_qwen2.5-14b.tex`: main table, qwen2.5:14b
- `tables/coverage.tex`: covered vs uncovered accuracy
- `tables/self_eval_flips.tex`: self-evaluation fixes and breaks
