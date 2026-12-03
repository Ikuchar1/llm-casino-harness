# Headline numbers

## Blackjack: EV loss vs baseline

| Model | Config | Kind | EV loss | Baseline EV loss | ΔEV loss [95% CI] | Δ acc pp [95% CI] | p Holm (acc) |
|---|---|---|---|---|---|---|---|
| Qwen2.5-7B | Prob | natural | 0.161 | 0.336 | -0.175 [-0.212, -0.138] | +11.9 [+8.0, +15.8] | <0.001 |
| Qwen2.5-7B | Prob | scenario | 0.180 | 0.230 | -0.050 [-0.102, +0.001] | +1.5 [-5.0, +8.0] | 1.000 |
| Qwen2.5-7B | Prob + Strat | natural | 0.158 | 0.336 | -0.178 [-0.216, -0.140] | +13.3 [+9.3, +17.3] | <0.001 |
| Qwen2.5-7B | Prob + Strat | scenario | 0.172 | 0.230 | -0.059 [-0.108, -0.009] | +2.1 [-4.2, +8.4] | 1.000 |
| Qwen2.5-7B | Prob + Strat + Self | natural | 0.162 | 0.336 | -0.174 [-0.211, -0.137] | +13.0 [+9.0, +16.9] | <0.001 |
| Qwen2.5-7B | Prob + Strat + Self | scenario | 0.174 | 0.230 | -0.056 [-0.105, -0.007] | +1.5 [-4.9, +7.9] | 1.000 |
| Qwen2.5-7B | Strat | natural | 0.339 | 0.336 | +0.002 [-0.043, +0.048] | +6.5 [+2.7, +10.3] | 0.004 |
| Qwen2.5-7B | Strat | scenario | 0.197 | 0.230 | -0.033 [-0.072, +0.006] | +5.8 [+0.3, +11.2] | 0.371 |
| Qwen2.5-7B | Self | natural | 0.295 | 0.336 | -0.041 [-0.061, -0.021] | +2.0 [+0.7, +3.3] | 0.012 |
| Qwen2.5-7B | Self | scenario | 0.210 | 0.230 | -0.021 [-0.041, -0.001] | +1.8 [+0.2, +3.5] | 0.422 |
| Qwen2.5-14B | Prob | natural | 0.109 | 0.215 | -0.106 [-0.135, -0.076] | +5.1 [+1.4, +8.7] | 0.015 |
| Qwen2.5-14B | Prob | scenario | 0.116 | 0.168 | -0.052 [-0.096, -0.008] | -3.6 [-10.0, +2.8] | 1.000 |
| Qwen2.5-14B | Prob + Strat | natural | 0.072 | 0.215 | -0.142 [-0.171, -0.114] | +13.7 [+10.1, +17.2] | <0.001 |
| Qwen2.5-14B | Prob + Strat | scenario | 0.059 | 0.168 | -0.110 [-0.151, -0.068] | +10.0 [+4.1, +15.8] | 0.011 |
| Qwen2.5-14B | Prob + Strat + Self | natural | 0.054 | 0.215 | -0.161 [-0.189, -0.132] | +20.6 [+17.0, +24.1] | <0.001 |
| Qwen2.5-14B | Prob + Strat + Self | scenario | 0.046 | 0.168 | -0.122 [-0.165, -0.080] | +15.5 [+9.3, +21.4] | <0.001 |
| Qwen2.5-14B | Strat | natural | 0.068 | 0.215 | -0.147 [-0.177, -0.117] | +18.5 [+15.1, +21.9] | <0.001 |
| Qwen2.5-14B | Strat | scenario | 0.065 | 0.168 | -0.103 [-0.146, -0.060] | +11.2 [+5.6, +16.7] | 0.001 |
| Qwen2.5-14B | Self | natural | 0.177 | 0.215 | -0.038 [-0.058, -0.018] | +1.8 [-0.1, +3.6] | 0.076 |
| Qwen2.5-14B | Self | scenario | 0.175 | 0.168 | +0.006 [-0.018, +0.030] | -0.9 [-4.2, +2.4] | 1.000 |

Source: `results/blackjack/report.json` (EV loss in units per 1-unit bet, per paired first decision; ΔEV loss = config minus baseline, lower is better; p Holm (acc) is the first-decision accuracy test's, Holm-adjusted, not a test of the EV change).

![Blackjack ΔEV loss by config](blackjack_ev_loss.png)

## Poker: qwen2.5:7b, plain vs memory

| Bot | Plain exploit rate | Memory exploit rate | Diff pp [95% CI] | p | p Holm |
|---|---|---|---|---|---|
| Calling station | 67.0% | 63.1% | -3.9 [-5.7, -2.1] | <0.001 | <0.001 |
| Maniac | 91.0% | 92.5% | +1.6 [+0.3, +2.8] | 0.011 | 0.011 |
| Rock | 68.4% | 80.2% | +11.7 [+8.1, +15.5] | <0.001 | <0.001 |

Diff = Memory minus Plain on the same seed pairs. Sources: `results/poker/compare_calling_station/comparison.json`, `results/poker/compare_maniac/comparison.json`, `results/poker/compare_rock/comparison.json`, `results/poker/holm.json` (p Holm).

Control (no habit to exploit), Memory minus Plain over 500 seed pairs: bb/100 -153.3 [-402.1, +92.8] (paired bootstrap 95% CI, bootstrap p 0.208); habits, uncorrected: bluff_rate +2.3 [+1.2, +3.4] pp (p <0.001); value_bet_rate +2.4 [+0.1, +4.8] pp (p 0.046); fold_to_bet_rate -4.0 [-6.4, -1.5] pp (p 0.002); call_down_rate +8.4 [-11.9, +28.7] pp (p 0.428); preflop_open_rate +7.3 [+5.4, +9.3] pp (p <0.001). Source: `results/poker/compare_control/comparison.json`.

## Poker: qwen2.5:7b, tools vs tools_memory

| Bot | Tools exploit rate | Tools + memory exploit rate | Diff pp [95% CI] | p | p Holm |
|---|---|---|---|---|---|
| Calling station | 81.0% | 72.7% | -8.3 [-11.1, -5.5] | <0.001 | <0.001 |
| Maniac | 51.3% | 65.1% | +13.8 [+10.6, +17.2] | <0.001 | <0.001 |
| Rock | 64.1% | 70.7% | +6.6 [+3.3, +10.1] | <0.001 | <0.001 |

Diff = Tools + memory minus Tools on the same seed pairs. Sources: `results/poker/compare_tools_calling_station/comparison.json`, `results/poker/compare_tools_maniac/comparison.json`, `results/poker/compare_tools_rock/comparison.json`, `results/poker/tools/holm.json` (p Holm).

Control (no habit to exploit), Tools + memory minus Tools over 500 seed pairs: bb/100 -227.8 [-461.6, -2.7] (paired bootstrap 95% CI, bootstrap p 0.047); habits, uncorrected: bluff_rate +3.9 [+2.1, +5.6] pp (p <0.001); value_bet_rate -3.4 [-7.1, +0.3] pp (p 0.074); fold_to_bet_rate -7.9 [-10.8, -5.1] pp (p <0.001); call_down_rate +31.9 [+14.9, +48.9] pp (p <0.001); preflop_open_rate +11.6 [+9.2, +14.1] pp (p <0.001). Source: `results/poker/compare_tools_control/comparison.json`.

## Poker: qwen2.5:14b, plain vs memory

| Bot | Plain exploit rate | Memory exploit rate | Diff pp [95% CI] | p | p Holm |
|---|---|---|---|---|---|
| Calling station | 66.7% | 64.2% | -2.5 [-5.9, +1.0] | 0.163 | 0.163 |
| Maniac | 76.4% | 65.9% | -10.6 [-13.0, -8.1] | <0.001 | <0.001 |
| Rock | 57.8% | 85.5% | +27.7 [+22.6, +32.8] | <0.001 | <0.001 |

Diff = Memory minus Plain on the same seed pairs. Sources: `results/poker_qwen2.5-14b/compare_calling_station/comparison.json`, `results/poker_qwen2.5-14b/compare_maniac/comparison.json`, `results/poker_qwen2.5-14b/compare_rock/comparison.json`, `results/poker_qwen2.5-14b/holm.json` (p Holm).

Control (no habit to exploit), Memory minus Plain over 500 seed pairs: bb/100 -274.7 [-524.5, -26.6] (paired bootstrap 95% CI, bootstrap p 0.029); habits, uncorrected: bluff_rate +3.9 [+1.8, +5.9] pp (p <0.001); value_bet_rate +7.3 [+3.2, +11.3] pp (p <0.001); fold_to_bet_rate +3.3 [-0.4, +7.0] pp (p 0.079); call_down_rate -1.2 [-28.6, +28.6] pp (p 0.946); preflop_open_rate +15.7 [+11.9, +19.6] pp (p <0.001). Source: `results/poker_qwen2.5-14b/compare_control/comparison.json`.

## Poker: qwen2.5:14b, tools vs tools_memory

| Bot | Tools exploit rate | Tools + memory exploit rate | Diff pp [95% CI] | p | p Holm |
|---|---|---|---|---|---|
| Calling station | 83.3% | 85.1% | +1.9 [-1.0, +4.7] | 0.197 | 0.197 |
| Maniac | 68.8% | 61.7% | -7.1 [-9.7, -4.4] | <0.001 | <0.001 |
| Rock | 65.2% | 83.8% | +18.6 [+14.6, +22.7] | <0.001 | <0.001 |

Diff = Tools + memory minus Tools on the same seed pairs. Sources: `results/poker_qwen2.5-14b/compare_tools_calling_station/comparison.json`, `results/poker_qwen2.5-14b/compare_tools_maniac/comparison.json`, `results/poker_qwen2.5-14b/compare_tools_rock/comparison.json`, `results/poker_qwen2.5-14b/tools/holm.json` (p Holm).

Control (no habit to exploit), Tools + memory minus Tools over 500 seed pairs: bb/100 -12.0 [-181.6, +161.2] (paired bootstrap 95% CI, bootstrap p 0.912); habits, uncorrected: bluff_rate +1.1 [-0.4, +2.7] pp (p 0.150); value_bet_rate +6.4 [+2.4, +10.4] pp (p 0.002); fold_to_bet_rate -4.0 [-7.1, -1.0] pp (p 0.008); call_down_rate +14.1 [-4.0, +32.6] pp (p 0.126); preflop_open_rate +4.9 [+3.0, +6.9] pp (p <0.001). Source: `results/poker_qwen2.5-14b/compare_tools_control/comparison.json`.

![Poker exploit-rate difference per bot](poker_exploit_diff.png)

## Memory: the notes' reads

| Model | Setup | Bot | Correct read | Contradicted | Lock-in: contrary reads | Mean hands locked | Censored |
|---|---|---|---|---|---|---|---|
| qwen2.5:7b | memory | Calling station | 99.4% (3963/3987) | 6.7% (22/326) | 0 | n/a | 0 |
| qwen2.5:7b | memory | Maniac | 98.3% (4104/4173) | 1.3% (7/544) | 0 | n/a | 0 |
| qwen2.5:7b | memory | Rock | 97.4% (641/658) | 10.7% (49/459) | 0 | n/a | 0 |
| qwen2.5:7b | memory | Control | n/a | 2.1% (8/374) | 0 | n/a | 0 |
| qwen2.5:7b | tools_memory | Calling station | 99.5% (3475/3493) | 3.9% (21/545) | 0 | n/a | 0 |
| qwen2.5:7b | tools_memory | Maniac | 99.1% (2421/2442) | 2.3% (12/530) | 0 | n/a | 0 |
| qwen2.5:7b | tools_memory | Rock | 81.3% (486/598) | 32.4% (147/454) | 0 | n/a | 0 |
| qwen2.5:7b | tools_memory | Control | n/a | 3.5% (12/345) | 1 | 10.0 | 0 |
| qwen2.5:14b | memory | Calling station | 99.4% (3644/3665) | 0.0% (0/599) | 0 | n/a | 0 |
| qwen2.5:14b | memory | Maniac | 99.3% (2762/2781) | 0.0% (0/600) | 0 | n/a | 0 |
| qwen2.5:14b | memory | Rock | 98.6% (636/645) | 18.3% (106/579) | 0 | n/a | 0 |
| qwen2.5:14b | memory | Control | n/a | 0.0% (0/598) | 0 | n/a | 0 |
| qwen2.5:14b | tools_memory | Calling station | 99.5% (3508/3526) | 0.0% (0/599) | 0 | n/a | 0 |
| qwen2.5:14b | tools_memory | Maniac | 98.7% (2478/2510) | 0.0% (0/600) | 0 | n/a | 0 |
| qwen2.5:14b | tools_memory | Rock | 97.8% (615/629) | 0.0% (0/600) | 0 | n/a | 0 |
| qwen2.5:14b | tools_memory | Control | n/a | 0.0% (0/599) | 0 | n/a | 0 |

Correct read: share of the model's decisions whose notes held a CONFIRMED read of the bot's true habit (n/a for the control). Contradicted: share of reads whose own text points the other way from their evidence. Lock-in: reads held while their evidence pointed the other way; mean hands locked over those that ended; censored: still held at the last rewrite. Sources: `results/poker/summary.json`, `results/poker/tools/summary.json`, `results/poker_qwen2.5-14b/summary.json`, `results/poker_qwen2.5-14b/tools/summary.json`.
