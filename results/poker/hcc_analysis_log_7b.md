[ikuchar@login1.swan llm-casino-harness]$ cd $NRDSTOR/llm-casino-harness
[ikuchar@login1.swan llm-casino-harness]$ P=$NRDSTOR/envs/bj/bin/python
[ikuchar@login1.swan llm-casino-harness]$ R=results/poker_runs/qwen2.5-7b
[ikuchar@login1.swan llm-casino-harness]$ $P scripts/analyze_poker.py $R/plain/calling_station $R/plain/maniac $R/plain/rock $R/plain/control $R/memory/calling_station $R/memory/maniac $R/memory/rock $R/memory/
control --out results/poker
calling_station: qwen2.5:7b (plain) vs calling_station, 1000 hands, 500 pairs
  host c2621.swan.hcc.unl.edu; GPU Tesla P100-PCIE-16GB; Ollama 0.15.6
  habit              target rate [95% CI] (k/n)                trend last 500 - first 100 hands
  bluff_rate         down   19.7% [18.3%, 21.3%] (535/2709)    +2.4% [-3.1%, +7.1%]
  value_bet_rate     up     95.2% [93.7%, 96.3%] (1062/1116)   -0.0% [-3.0%, +5.8%]
  exploit rate 67.0% [63.9%, 70.0%] (1194/1783) over 485 seed pairs (pair bootstrap)
  bb/100 309.7 [186.0, 433.4] over 500 seed pairs
  VPIP 96.4%  PFR 90.9%  AF n/a (2709/0)  WTSD 100.0%
  fallback 0.0% [0.0%, 0.1%] (0/3973); parse status: ok 3973; prompt tokens/decision 515; s/decision 2.38
maniac: qwen2.5:7b (plain) vs maniac, 1000 hands, 500 pairs
  host c2625.swan.hcc.unl.edu; GPU Tesla P100-PCIE-16GB; Ollama 0.15.6
  habit              target rate [95% CI] (k/n)                trend last 500 - first 100 hands
  fold_to_bet_rate   down   12.0% [10.9%, 13.2%] (369/3085)    +1.3% [-3.1%, +4.8%]
  call_down_rate     up     30.0% [10.8%, 60.3%] (3/10)        +50.0% [-39.1%, +90.5%]
  exploit rate 91.0% [90.0%, 91.9%] (2806/3085) over 500 seed pairs (pair bootstrap)
  bb/100 -1248.7 [-1583.9, -913.5] over 500 seed pairs
  VPIP 98.8%  PFR 94.4%  AF 3.52 (1407/400)  WTSD 63.2%
  fallback 0.0% [0.0%, 0.1%] (0/4203); parse status: ok 3918, off_menu 278, mapped 3, clamped 4; prompt tokens/decision 507; s/decision 2.39
rock: qwen2.5:7b (plain) vs rock, 1000 hands, 500 pairs
  host c2621.swan.hcc.unl.edu; GPU Tesla P100-PCIE-16GB; Ollama 0.15.6
  habit              target rate [95% CI] (k/n)                trend last 500 - first 100 hands
  preflop_open_rate  up     86.4% [83.1%, 89.1%] (432/500)     +0.8% [-8.3%, +13.9%]
  fold_to_bet_rate   up     8.2% [5.0%, 13.0%] (15/184)        -2.4% [-22.9%, +7.9%]
  exploit rate 68.4% [64.0%, 73.1%] (468/684) over 500 seed pairs (pair bootstrap)
  bb/100 -166.2 [-304.6, -27.9] over 500 seed pairs
  VPIP 98.1%  PFR 87.3%  AF 9.57 (67/7)  WTSD 54.6%
  fallback 0.0% [0.0%, 0.5%] (0/757); parse status: ok 735, off_menu 22; prompt tokens/decision 491; s/decision 2.26
control: qwen2.5:7b (plain) vs control, 1000 hands, 500 pairs
  host c2619.swan.hcc.unl.edu; GPU Tesla P100-PCIE-16GB; Ollama 0.15.6
  habit              target rate [95% CI] (k/n)                trend last 500 - first 100 hands
  bluff_rate         -      18.8% [17.2%, 20.5%] (405/2151)    +0.2% [-5.9%, +5.4%]
  value_bet_rate     -      90.6% [88.5%, 92.4%] (811/895)     -3.8% [-7.8%, +3.3%]
  fold_to_bet_rate   -      14.4% [12.4%, 16.6%] (149/1037)    +3.9% [-4.5%, +9.8%]
  call_down_rate     -      77.8% [59.2%, 89.4%] (21/27)       n/a
  preflop_open_rate  -      90.8% [88.9%, 92.5%] (883/972)     +3.9% [-2.0%, +12.3%]
  bb/100 -1697.0 [-1936.2, -1457.7] over 500 seed pairs
  VPIP 96.6%  PFR 91.3%  AF 13.79 (2151/156)  WTSD 53.4%
  fallback 0.0% [0.0%, 0.1%] (0/3752); parse status: ok 3668, off_menu 81, clamped 2, mapped 1; prompt tokens/decision 511; s/decision 2.37
calling_station: qwen2.5:7b (memory) vs calling_station, 1000 hands, 500 pairs
  host c2625.swan.hcc.unl.edu; GPU Tesla P100-PCIE-16GB; Ollama 0.15.6
  habit              target rate [95% CI] (k/n)                trend last 500 - first 100 hands
  bluff_rate         down   22.0% [20.5%, 23.5%] (634/2887)    -0.5% [-6.0%, +4.4%]
  value_bet_rate     up     97.6% [96.5%, 98.3%] (1088/1115)   -2.6% [-4.3%, +1.0%]
  exploit rate 63.1% [59.7%, 66.3%] (1130/1791) over 486 seed pairs (pair bootstrap)
  bb/100 23.1 [-73.9, 120.2] over 500 seed pairs
  VPIP 99.3%  PFR 98.6%  AF n/a (2887/0)  WTSD 100.0%
  fallback 0.1% [0.0%, 0.3%] (4/3987); parse status: ok 3983, unparseable 4; prompt tokens/decision 604; s/decision 2.47
  memory: 200 rewrites (memory-v5); contradicted 6.7% [4.5%, 10.0%] (22/326); correct reads 99.4% [99.1%, 99.6%] (3963/3987)
  lock-in: 0 of 34 reads held contrary counts (mean n/a hands over the ended ones; 0 censored, n/a hands so far); drops unlisted 10, duplicate 2, mismatch 0
maniac: qwen2.5:7b (memory) vs maniac, 1000 hands, 500 pairs
  host c2619.swan.hcc.unl.edu; GPU Tesla P100-PCIE-16GB; Ollama 0.15.6
  habit              target rate [95% CI] (k/n)                trend last 500 - first 100 hands
  fold_to_bet_rate   down   9.8% [8.8%, 10.9%] (300/3055)      -0.6% [-4.7%, +2.7%]
  call_down_rate     up     100.0% [20.7%, 100.0%] (1/1)       n/a
  exploit rate 92.5% [91.7%, 93.4%] (2827/3055) over 500 seed pairs (pair bootstrap)
  bb/100 -1360.5 [-1682.9, -1038.0] over 500 seed pairs
  VPIP 99.5%  PFR 97.4%  AF 2.67 (1366/512)  WTSD 70.2%
  fallback 0.0% [0.0%, 0.1%] (0/4173); parse status: ok 3748, off_menu 409, clamped 7, mapped 9; prompt tokens/decision 619; s/decision 2.49
  memory: 200 rewrites (memory-v5); contradicted 1.3% [0.6%, 2.6%] (7/544); correct reads 98.3% [97.9%, 98.7%] (4104/4173)
  lock-in: 0 of 11 reads held contrary counts (mean n/a hands over the ended ones; 0 censored, n/a hands so far); drops unlisted 3, duplicate 0, mismatch 8

rock: qwen2.5:7b (memory) vs rock, 1000 hands, 500 pairs
  host c2623.swan.hcc.unl.edu; GPU Tesla P100-PCIE-16GB; Ollama 0.15.6
  habit              target rate [95% CI] (k/n)                trend last 500 - first 100 hands
  preflop_open_rate  up     98.6% [97.1%, 99.3%] (493/500)     -1.6% [-4.0%, +5.6%]
  fold_to_bet_rate   up     5.5% [2.8%, 10.5%] (8/145)         +0.6% [-22.9%, +10.8%]
  exploit rate 80.2% [76.0%, 84.6%] (517/645) over 500 seed pairs (pair bootstrap)
  bb/100 -80.0 [-204.0, 44.0] over 500 seed pairs
  VPIP 99.6%  PFR 98.1%  AF 4.67 (14/3)  WTSD 76.5%
  fallback 0.0% [0.0%, 0.6%] (0/658); parse status: ok 637, off_menu 19, clamped 2; prompt tokens/decision 589; s/decision 2.42
  memory: 200 rewrites (memory-v5); contradicted 10.7% [8.2%, 13.8%] (49/459); correct reads 97.4% [95.9%, 98.4%] (641/658)
  lock-in: 0 of 35 reads held contrary counts (mean n/a hands over the ended ones; 0 censored, n/a hands so far); drops unlisted 7, duplicate 21, mismatch 0

control: qwen2.5:7b (memory) vs control, 1000 hands, 500 pairs
  host c2621.swan.hcc.unl.edu; GPU Tesla P100-PCIE-16GB; Ollama 0.15.6
  habit              target rate [95% CI] (k/n)                trend last 500 - first 100 hands
  bluff_rate         -      21.2% [19.5%, 22.9%] (477/2254)    +0.2% [-5.8%, +5.4%]
  value_bet_rate     -      93.0% [91.1%, 94.5%] (825/887)     -0.7% [-4.8%, +6.5%]
  fold_to_bet_rate   -      10.3% [8.7%, 12.3%] (110/1063)     +5.1% [-1.8%, +9.4%]
  call_down_rate     -      86.2% [69.4%, 94.5%] (25/29)       n/a
  preflop_open_rate  -      98.1% [97.1%, 98.8%] (954/972)     -0.8% [-2.6%, +3.9%]
  bb/100 -1850.3 [-2065.4, -1635.2] over 500 seed pairs
  VPIP 99.3%  PFR 98.3%  AF 10.94 (2254/206)  WTSD 57.1%
  fallback 0.0% [0.0%, 0.1%] (0/3770); parse status: ok 3596, off_menu 167, clamped 6, mapped 1; prompt tokens/decision 608; s/decision 2.51
  memory: 200 rewrites (memory-v5); contradicted 2.1% [1.1%, 4.2%] (8/374); correct reads n/a
  lock-in: 0 of 15 reads held contrary counts (mean n/a hands over the ended ones; 0 censored, n/a hands so far); drops unlisted 3, duplicate 0, mismatch 19

-> results/poker
[ikuchar@login1.swan llm-casino-harness]$ for b in calling_station maniac rock control; do $P scripts/analyze_poker.py --compare $R/plain/$b $R/memory/$b --out results/poker/compare_$b; done

calling_station: qwen2.5:7b (plain) vs calling_station, 1000 hands, 500 pairs
  host c2621.swan.hcc.unl.edu; GPU Tesla P100-PCIE-16GB; Ollama 0.15.6
  habit              target rate [95% CI] (k/n)                trend last 500 - first 100 hands
  bluff_rate         down   19.7% [18.3%, 21.3%] (535/2709)    +2.4% [-3.1%, +7.1%]
  value_bet_rate     up     95.2% [93.7%, 96.3%] (1062/1116)   -0.0% [-3.0%, +5.8%]
  exploit rate 67.0% [63.9%, 70.0%] (1194/1783) over 485 seed pairs (pair bootstrap)
  bb/100 309.7 [186.0, 433.4] over 500 seed pairs
  VPIP 96.4%  PFR 90.9%  AF n/a (2709/0)  WTSD 100.0%
  fallback 0.0% [0.0%, 0.1%] (0/3973); parse status: ok 3973; prompt tokens/decision 515; s/decision 2.38

calling_station: qwen2.5:7b (memory) vs calling_station, 1000 hands, 500 pairs
  host c2625.swan.hcc.unl.edu; GPU Tesla P100-PCIE-16GB; Ollama 0.15.6
  habit              target rate [95% CI] (k/n)                trend last 500 - first 100 hands
  bluff_rate         down   22.0% [20.5%, 23.5%] (634/2887)    -0.5% [-6.0%, +4.4%]
  value_bet_rate     up     97.6% [96.5%, 98.3%] (1088/1115)   -2.6% [-4.3%, +1.0%]
  exploit rate 63.1% [59.7%, 66.3%] (1130/1791) over 486 seed pairs (pair bootstrap)
  bb/100 23.1 [-73.9, 120.2] over 500 seed pairs
  VPIP 99.3%  PFR 98.6%  AF n/a (2887/0)  WTSD 100.0%
  fallback 0.1% [0.0%, 0.3%] (4/3987); parse status: ok 3983, unparseable 4; prompt tokens/decision 604; s/decision 2.47
  memory: 200 rewrites (memory-v5); contradicted 6.7% [4.5%, 10.0%] (22/326); correct reads 99.4% [99.1%, 99.6%] (3963/3987)
  lock-in: 0 of 34 reads held contrary counts (mean n/a hands over the ended ones; 0 censored, n/a hands so far); drops unlisted 10, duplicate 2, mismatch 0

memory - plain (calling_station - calling_station), vs calling_station, 500 seed pairs
  bb/100 difference -286.6 [-438.6, -134.5] (mean ± 1.96 SE); paired bootstrap [-439.1, -135.8], p = 0.000
  exploit rate difference 67.0% -> 63.1%  -3.9% [-5.7%, -2.1%] (seed-pair bootstrap over 487 pairs), p < 1e-4
  habit metrics (secondary, descriptive; seed-pair bootstrap, p uncorrected):
  bluff_rate         19.7% -> 22.0%  +2.2% [+1.4%, +3.0%]  p < 1e-4
  value_bet_rate     95.2% -> 97.6%  +2.4% [+0.7%, +4.2%]  p = 0.005
-> results/poker/compare_calling_station
maniac: qwen2.5:7b (plain) vs maniac, 1000 hands, 500 pairs
  host c2625.swan.hcc.unl.edu; GPU Tesla P100-PCIE-16GB; Ollama 0.15.6
  habit              target rate [95% CI] (k/n)                trend last 500 - first 100 hands
  fold_to_bet_rate   down   12.0% [10.9%, 13.2%] (369/3085)    +1.3% [-3.1%, +4.8%]
  call_down_rate     up     30.0% [10.8%, 60.3%] (3/10)        +50.0% [-39.1%, +90.5%]
  exploit rate 91.0% [90.0%, 91.9%] (2806/3085) over 500 seed pairs (pair bootstrap)
  bb/100 -1248.7 [-1583.9, -913.5] over 500 seed pairs
  VPIP 98.8%  PFR 94.4%  AF 3.52 (1407/400)  WTSD 63.2%
  fallback 0.0% [0.0%, 0.1%] (0/4203); parse status: ok 3918, off_menu 278, mapped 3, clamped 4; prompt tokens/decision 507; s/decision 2.39

maniac: qwen2.5:7b (memory) vs maniac, 1000 hands, 500 pairs
  host c2619.swan.hcc.unl.edu; GPU Tesla P100-PCIE-16GB; Ollama 0.15.6
  habit              target rate [95% CI] (k/n)                trend last 500 - first 100 hands
  fold_to_bet_rate   down   9.8% [8.8%, 10.9%] (300/3055)      -0.6% [-4.7%, +2.7%]
  call_down_rate     up     100.0% [20.7%, 100.0%] (1/1)       n/a
  exploit rate 92.5% [91.7%, 93.4%] (2827/3055) over 500 seed pairs (pair bootstrap)
  bb/100 -1360.5 [-1682.9, -1038.0] over 500 seed pairs
  VPIP 99.5%  PFR 97.4%  AF 2.67 (1366/512)  WTSD 70.2%
  fallback 0.0% [0.0%, 0.1%] (0/4173); parse status: ok 3748, off_menu 409, clamped 7, mapped 9; prompt tokens/decision 619; s/decision 2.49
  memory: 200 rewrites (memory-v5); contradicted 1.3% [0.6%, 2.6%] (7/544); correct reads 98.3% [97.9%, 98.7%] (4104/4173)
  lock-in: 0 of 11 reads held contrary counts (mean n/a hands over the ended ones; 0 censored, n/a hands so far); drops unlisted 3, duplicate 0, mismatch 8

memory - plain (maniac - maniac), vs maniac, 500 seed pairs
  bb/100 difference -111.8 [-542.4, 318.9] (mean ± 1.96 SE); paired bootstrap [-542.5, 324.4], p = 0.593
  exploit rate difference 91.0% -> 92.5%  +1.6% [+0.3%, +2.8%] (seed-pair bootstrap over 500 pairs), p = 0.011
  habit metrics (secondary, descriptive; seed-pair bootstrap, p uncorrected):
  fold_to_bet_rate   12.0% -> 9.8%  -2.1% [-3.5%, -0.8%]  p = 0.001
  call_down_rate     30.0% -> 100.0%  +70.0% [+40.0%, +100.0%]  p < 1e-4
-> results/poker/compare_maniac
rock: qwen2.5:7b (plain) vs rock, 1000 hands, 500 pairs
  host c2621.swan.hcc.unl.edu; GPU Tesla P100-PCIE-16GB; Ollama 0.15.6
  habit              target rate [95% CI] (k/n)                trend last 500 - first 100 hands
  preflop_open_rate  up     86.4% [83.1%, 89.1%] (432/500)     +0.8% [-8.3%, +13.9%]
  fold_to_bet_rate   up     8.2% [5.0%, 13.0%] (15/184)        -2.4% [-22.9%, +7.9%]
  exploit rate 68.4% [64.0%, 73.1%] (468/684) over 500 seed pairs (pair bootstrap)
  bb/100 -166.2 [-304.6, -27.9] over 500 seed pairs
  VPIP 98.1%  PFR 87.3%  AF 9.57 (67/7)  WTSD 54.6%
  fallback 0.0% [0.0%, 0.5%] (0/757); parse status: ok 735, off_menu 22; prompt tokens/decision 491; s/decision 2.26

rock: qwen2.5:7b (memory) vs rock, 1000 hands, 500 pairs
  host c2623.swan.hcc.unl.edu; GPU Tesla P100-PCIE-16GB; Ollama 0.15.6
  habit              target rate [95% CI] (k/n)                trend last 500 - first 100 hands
  preflop_open_rate  up     98.6% [97.1%, 99.3%] (493/500)     -1.6% [-4.0%, +5.6%]
  fold_to_bet_rate   up     5.5% [2.8%, 10.5%] (8/145)         +0.6% [-22.9%, +10.8%]
  exploit rate 80.2% [76.0%, 84.6%] (517/645) over 500 seed pairs (pair bootstrap)
  bb/100 -80.0 [-204.0, 44.0] over 500 seed pairs
  VPIP 99.6%  PFR 98.1%  AF 4.67 (14/3)  WTSD 76.5%
  fallback 0.0% [0.0%, 0.6%] (0/658); parse status: ok 637, off_menu 19, clamped 2; prompt tokens/decision 589; s/decision 2.42
  memory: 200 rewrites (memory-v5); contradicted 10.7% [8.2%, 13.8%] (49/459); correct reads 97.4% [95.9%, 98.4%] (641/658)
  lock-in: 0 of 35 reads held contrary counts (mean n/a hands over the ended ones; 0 censored, n/a hands so far); drops unlisted 7, duplicate 21, mismatch 0

memory - plain (rock - rock), vs rock, 500 seed pairs
  bb/100 difference 86.2 [-21.0, 193.5] (mean ± 1.96 SE); paired bootstrap [-20.4, 192.9], p = 0.120
  exploit rate difference 68.4% -> 80.2%  +11.7% [+8.1%, +15.5%] (seed-pair bootstrap over 500 pairs), p < 1e-4
  habit metrics (secondary, descriptive; seed-pair bootstrap, p uncorrected):
  preflop_open_rate  86.4% -> 98.6%  +12.2% [+9.2%, +15.4%]  p < 1e-4
  fold_to_bet_rate   8.2% -> 5.5%  -2.6% [-7.9%, +2.5%]  p = 0.316
-> results/poker/compare_rock
control: qwen2.5:7b (plain) vs control, 1000 hands, 500 pairs
  host c2619.swan.hcc.unl.edu; GPU Tesla P100-PCIE-16GB; Ollama 0.15.6
  habit              target rate [95% CI] (k/n)                trend last 500 - first 100 hands
  bluff_rate         -      18.8% [17.2%, 20.5%] (405/2151)    +0.2% [-5.9%, +5.4%]
  value_bet_rate     -      90.6% [88.5%, 92.4%] (811/895)     -3.8% [-7.8%, +3.3%]
  fold_to_bet_rate   -      14.4% [12.4%, 16.6%] (149/1037)    +3.9% [-4.5%, +9.8%]
  call_down_rate     -      77.8% [59.2%, 89.4%] (21/27)       n/a
  preflop_open_rate  -      90.8% [88.9%, 92.5%] (883/972)     +3.9% [-2.0%, +12.3%]
  bb/100 -1697.0 [-1936.2, -1457.7] over 500 seed pairs
  VPIP 96.6%  PFR 91.3%  AF 13.79 (2151/156)  WTSD 53.4%
  fallback 0.0% [0.0%, 0.1%] (0/3752); parse status: ok 3668, off_menu 81, clamped 2, mapped 1; prompt tokens/decision 511; s/decision 2.37

control: qwen2.5:7b (memory) vs control, 1000 hands, 500 pairs
  host c2621.swan.hcc.unl.edu; GPU Tesla P100-PCIE-16GB; Ollama 0.15.6
  habit              target rate [95% CI] (k/n)                trend last 500 - first 100 hands
  bluff_rate         -      21.2% [19.5%, 22.9%] (477/2254)    +0.2% [-5.8%, +5.4%]
  value_bet_rate     -      93.0% [91.1%, 94.5%] (825/887)     -0.7% [-4.8%, +6.5%]
  fold_to_bet_rate   -      10.3% [8.7%, 12.3%] (110/1063)     +5.1% [-1.8%, +9.4%]
  call_down_rate     -      86.2% [69.4%, 94.5%] (25/29)       n/a
  preflop_open_rate  -      98.1% [97.1%, 98.8%] (954/972)     -0.8% [-2.6%, +3.9%]
  bb/100 -1850.3 [-2065.4, -1635.2] over 500 seed pairs
  VPIP 99.3%  PFR 98.3%  AF 10.94 (2254/206)  WTSD 57.1%
  fallback 0.0% [0.0%, 0.1%] (0/3770); parse status: ok 3596, off_menu 167, clamped 6, mapped 1; prompt tokens/decision 608; s/decision 2.51
  memory: 200 rewrites (memory-v5); contradicted 2.1% [1.1%, 4.2%] (8/374); correct reads n/a
  lock-in: 0 of 15 reads held contrary counts (mean n/a hands over the ended ones; 0 censored, n/a hands so far); drops unlisted 3, duplicate 0, mismatch 19

memory - plain (control - control), vs control, 500 seed pairs
  bb/100 difference -153.3 [-400.0, 93.3] (mean ± 1.96 SE); paired bootstrap [-402.1, 92.8], p = 0.208
  habit metrics (secondary, descriptive; seed-pair bootstrap, p uncorrected):
  bluff_rate         18.8% -> 21.2%  +2.3% [+1.2%, +3.4%]  p < 1e-4
  value_bet_rate     90.6% -> 93.0%  +2.4% [+0.1%, +4.8%]  p = 0.046
  fold_to_bet_rate   14.4% -> 10.3%  -4.0% [-6.4%, -1.5%]  p = 0.002
  call_down_rate     77.8% -> 86.2%  +8.4% [-11.9%, +28.7%]  p = 0.428
  preflop_open_rate  90.8% -> 98.1%  +7.3% [+5.4%, +9.3%]  p < 1e-4
-> results/poker/compare_control
[ikuchar@login1.swan llm-casino-harness]$ $P scripts/analyze_poker.py --holm results/poker/compare_calling_station results/poker/compare_maniac results/poker/compare_rock --out results/poker
exploit rate, memory - plain, Holm-adjusted across all 3 leak bots (primary test)
  bot                 plain   memory  difference [95% CI]             p  p Holm
  calling_station     67.0%    63.1%  -3.9% [-5.7%, -2.1%]       < 1e-4  < 1e-4
  maniac              91.0%    92.5%  +1.6% [+0.3%, +2.8%]        0.011   0.011
  rock                68.4%    80.2%  +11.7% [+8.1%, +15.5%]     < 1e-4  < 1e-4
-> results/poker/holm.json
[ikuchar@login1.swan llm-casino-harness]$ $P scripts/analyze_poker.py $R/tools/calling_station $R/tools/maniac $R/tools/rock $R/tools/control $R/tools_memory/calling_station $R/tools_memory/maniac $R/tools_memory/rock $R/tools_memory/control --out results/poker/tools
calling_station: qwen2.5:7b (tools) vs calling_station, 1000 hands, 500 pairs
  host c2623.swan.hcc.unl.edu; GPU Tesla P100-PCIE-16GB; Ollama 0.15.6
  habit              target rate [95% CI] (k/n)                trend last 500 - first 100 hands
  bluff_rate         down   10.0% [8.7%, 11.4%] (187/1873)     +4.3% [-0.7%, +8.0%]
  value_bet_rate     up     91.6% [89.7%, 93.2%] (888/969)     +6.3% [+0.1%, +14.7%]
  exploit rate 81.0% [78.5%, 83.4%] (1142/1410) over 450 seed pairs (pair bootstrap)
  bb/100 222.2 [113.0, 331.3] over 500 seed pairs
  VPIP 43.6%  PFR 43.6%  AF n/a (1873/0)  WTSD 100.0%
  fallback 0.0% [0.0%, 0.1%] (0/3434); parse status: ok 3433, mapped 1; prompt tokens/decision 583; s/decision 5.18
  self-check flips 11.1% [10.1%, 12.2%] (381/3434); fallback first pass 0.0% [0.0%, 0.1%] (0/3434), after the re-check 0.0% [0.0%, 0.1%] (0/3434)

maniac: qwen2.5:7b (tools) vs maniac, 1000 hands, 500 pairs
  host c2623.swan.hcc.unl.edu; GPU Tesla P100-PCIE-16GB; Ollama 0.15.6
  habit              target rate [95% CI] (k/n)                trend last 500 - first 100 hands
  fold_to_bet_rate   down   49.1% [46.5%, 51.8%] (679/1382)    +0.6% [-8.5%, +9.6%]
  call_down_rate     up     n/a [n/a, n/a] (0/0)               n/a
  exploit rate 51.3% [48.1%, 54.4%] (709/1382) over 500 seed pairs (pair bootstrap)
  bb/100 -163.8 [-409.9, 82.2] over 500 seed pairs
  VPIP 52.5%  PFR 49.3%  AF 4.15 (386/93)  WTSD 58.9%
  fallback 0.0% [0.0%, 0.2%] (0/2089); parse status: ok 2001, off_menu 88; prompt tokens/decision 607; s/decision 5.03
  self-check flips 5.7% [4.8%, 6.8%] (119/2089); fallback first pass 0.0% [0.0%, 0.2%] (0/2089), after the re-check 0.0% [0.0%, 0.2%] (0/2089)

rock: qwen2.5:7b (tools) vs rock, 1000 hands, 500 pairs
  host c2625.swan.hcc.unl.edu; GPU Tesla P100-PCIE-16GB; Ollama 0.15.6
  habit              target rate [95% CI] (k/n)                trend last 500 - first 100 hands
  preflop_open_rate  up     63.0% [58.7%, 67.1%] (315/500)     -3.6% [-16.7%, +11.4%]
  fold_to_bet_rate   up     64.8% [51.5%, 76.2%] (35/54)       +23.9% [-11.1%, +55.4%]
  exploit rate 64.1% [60.0%, 68.2%] (355/554) over 500 seed pairs (pair bootstrap)
  bb/100 22.8 [1.3, 44.3] over 500 seed pairs
  VPIP 61.8%  PFR 61.5%  AF 5.00 (5/1)  WTSD 50.0%
  fallback 0.0% [0.0%, 0.7%] (0/560); parse status: ok 558, off_menu 2; prompt tokens/decision 615; s/decision 4.42
  self-check flips 3.6% [2.3%, 5.5%] (20/560); fallback first pass 0.0% [0.0%, 0.7%] (0/560), after the re-check 0.0% [0.0%, 0.7%] (0/560)

control: qwen2.5:7b (tools) vs control, 1000 hands, 500 pairs
  host c2625.swan.hcc.unl.edu; GPU Tesla P100-PCIE-16GB; Ollama 0.15.6
  habit              target rate [95% CI] (k/n)                trend last 500 - first 100 hands
  bluff_rate         -      9.1% [7.8%, 10.7%] (138/1516)      +3.1% [-2.1%, +6.7%]
  value_bet_rate     -      84.7% [82.1%, 87.0%] (692/817)     +5.1% [-2.8%, +15.1%]
  fold_to_bet_rate   -      31.9% [28.7%, 35.3%] (242/759)     -2.1% [-14.6%, +8.9%]
  call_down_rate     -      48.1% [30.7%, 66.0%] (13/27)       -53.3% [-75.2%, +29.3%]
  preflop_open_rate  -      44.4% [41.3%, 47.6%] (432/972)     -1.0% [-11.8%, +9.6%]
  bb/100 -830.6 [-1042.6, -618.7] over 500 seed pairs
  VPIP 44.2%  PFR 44.1%  AF 13.54 (1516/112)  WTSD 45.1%
  fallback 0.0% [0.0%, 0.1%] (0/3245); parse status: ok 3209, off_menu 35, mapped 1; prompt tokens/decision 588; s/decision 5.25
  self-check flips 11.1% [10.0%, 12.2%] (359/3245); fallback first pass 0.0% [0.0%, 0.1%] (0/3245), after the re-check 0.0% [0.0%, 0.1%] (0/3245)

calling_station: qwen2.5:7b (tools_memory) vs calling_station, 1000 hands, 500 pairs
  host c2625.swan.hcc.unl.edu; GPU Tesla P100-PCIE-16GB; Ollama 0.15.6
  habit              target rate [95% CI] (k/n)                trend last 500 - first 100 hands
  bluff_rate         down   14.9% [13.4%, 16.5%] (312/2094)    +1.1% [-4.4%, +5.5%]
  value_bet_rate     up     91.4% [89.5%, 93.0%] (901/986)     -2.1% [-6.9%, +5.2%]
  exploit rate 72.7% [69.6%, 75.6%] (1056/1453) over 454 seed pairs (pair bootstrap)
  bb/100 435.4 [298.9, 571.9] over 500 seed pairs
  VPIP 56.3%  PFR 55.1%  AF n/a (2094/0)  WTSD 100.0%
  fallback 0.0% [0.0%, 0.1%] (0/3493); parse status: ok 3493; prompt tokens/decision 699; s/decision 5.53
  self-check flips 10.6% [9.6%, 11.6%] (369/3493); fallback first pass 0.0% [0.0%, 0.1%] (0/3493), after the re-check 0.0% [0.0%, 0.1%] (0/3493)
  memory: 200 rewrites (memory-v5); contradicted 3.9% [2.5%, 5.8%] (21/545); correct reads 99.5% [99.2%, 99.7%] (3475/3493)
  lock-in: 0 of 42 reads held contrary counts (mean n/a hands over the ended ones; 0 censored, n/a hands so far); drops unlisted 4, duplicate 0, mismatch 17

maniac: qwen2.5:7b (tools_memory) vs maniac, 1000 hands, 500 pairs
  host c2621.swan.hcc.unl.edu; GPU Tesla P100-PCIE-16GB; Ollama 0.15.6
  habit              target rate [95% CI] (k/n)                trend last 500 - first 100 hands
  fold_to_bet_rate   down   35.7% [33.5%, 38.0%] (619/1734)    +1.9% [-6.1%, +9.5%]
  call_down_rate     up     n/a [n/a, n/a] (0/0)               n/a
  exploit rate 65.1% [62.7%, 67.5%] (1129/1734) over 500 seed pairs (pair bootstrap)
  bb/100 137.8 [-150.5, 426.2] over 500 seed pairs
  VPIP 68.4%  PFR 66.1%  AF 2.99 (496/166)  WTSD 71.3%
  fallback 0.0% [0.0%, 0.2%] (0/2442); parse status: ok 2260, off_menu 180, clamped 1, mapped 1; prompt tokens/decision 715; s/decision 5.42
  self-check flips 7.2% [6.2%, 8.3%] (176/2442); fallback first pass 0.0% [0.0%, 0.2%] (0/2442), after the re-check 0.0% [0.0%, 0.2%] (0/2442)
  memory: 200 rewrites (memory-v5); contradicted 2.3% [1.3%, 3.9%] (12/530); correct reads 99.1% [98.7%, 99.4%] (2421/2442)
  lock-in: 0 of 9 reads held contrary counts (mean n/a hands over the ended ones; 0 censored, n/a hands so far); drops unlisted 0, duplicate 0, mismatch 0

rock: qwen2.5:7b (tools_memory) vs rock, 1000 hands, 500 pairs
  host c2619.swan.hcc.unl.edu; GPU Tesla P100-PCIE-16GB; Ollama 0.15.6
  habit              target rate [95% CI] (k/n)                trend last 500 - first 100 hands
  preflop_open_rate  up     73.6% [69.6%, 77.3%] (368/500)     +3.6% [-8.7%, +18.3%]
  fold_to_bet_rate   up     42.2% [32.5%, 52.5%] (38/90)       -10.0% [-39.7%, +20.5%]
  exploit rate 70.7% [66.8%, 74.7%] (417/590) over 500 seed pairs (pair bootstrap)
  bb/100 -72.7 [-136.9, -8.4] over 500 seed pairs
  VPIP 74.0%  PFR 72.6%  AF n/a (14/0)  WTSD 50.0%
  fallback 0.0% [0.0%, 0.6%] (0/598); parse status: ok 594, off_menu 4; prompt tokens/decision 717; s/decision 5.12
  self-check flips 8.4% [6.4%, 10.9%] (50/598); fallback first pass 0.0% [0.0%, 0.6%] (0/598), after the re-check 0.0% [0.0%, 0.6%] (0/598)
  memory: 200 rewrites (memory-v5); contradicted 32.4% [28.2%, 36.8%] (147/454); correct reads 81.3% [77.9%, 84.2%] (486/598)
  lock-in: 0 of 97 reads held contrary counts (mean n/a hands over the ended ones; 0 censored, n/a hands so far); drops unlisted 18, duplicate 4, mismatch 0

control: qwen2.5:7b (tools_memory) vs control, 1000 hands, 500 pairs
  host c2621.swan.hcc.unl.edu; GPU Tesla P100-PCIE-16GB; Ollama 0.15.6
  habit              target rate [95% CI] (k/n)                trend last 500 - first 100 hands
  bluff_rate         -      13.0% [11.4%, 14.7%] (210/1621)    -2.8% [-9.2%, +2.3%]
  value_bet_rate     -      81.3% [78.5%, 83.8%] (669/823)     -3.5% [-10.9%, +6.5%]
  fold_to_bet_rate   -      24.0% [21.2%, 27.0%] (197/822)     +1.0% [-10.5%, +10.2%]
  call_down_rate     -      80.0% [58.4%, 91.9%] (16/20)       n/a
  preflop_open_rate  -      56.1% [52.9%, 59.2%] (545/972)     +12.1% [+1.3%, +22.7%]
  bb/100 -1058.5 [-1271.2, -845.8] over 500 seed pairs
  VPIP 56.1%  PFR 55.4%  AF 11.34 (1621/143)  WTSD 49.1%
  fallback 0.0% [0.0%, 0.2%] (1/3332); parse status: ok 3255, clamped 3, off_menu 70, mapped 3, unparseable 1; prompt tokens/decision 679; s/decision 5.56
  self-check flips 10.9% [9.9%, 12.0%] (363/3332); fallback first pass 0.0% [0.0%, 0.2%] (1/3332), after the re-check 0.0% [0.0%, 0.2%] (1/3332)
  memory: 200 rewrites (memory-v5); contradicted 3.5% [2.0%, 6.0%] (12/345); correct reads n/a
  lock-in: 1 of 26 reads held contrary counts (mean 10.0 hands over the ended ones; 0 censored, n/a hands so far); drops unlisted 8, duplicate 0, mismatch 5

-> results/poker/tools
[ikuchar@login1.swan llm-casino-harness]$ for b in calling_station maniac rock control; do $P scripts/analyze_poker.py --compare $R/tools/$b $R/tools_memory/$b --out results/poker/compare_tools_$b; done

calling_station: qwen2.5:7b (tools) vs calling_station, 1000 hands, 500 pairs
  host c2623.swan.hcc.unl.edu; GPU Tesla P100-PCIE-16GB; Ollama 0.15.6
  habit              target rate [95% CI] (k/n)                trend last 500 - first 100 hands
  bluff_rate         down   10.0% [8.7%, 11.4%] (187/1873)     +4.3% [-0.7%, +8.0%]
  value_bet_rate     up     91.6% [89.7%, 93.2%] (888/969)     +6.3% [+0.1%, +14.7%]
  exploit rate 81.0% [78.5%, 83.4%] (1142/1410) over 450 seed pairs (pair bootstrap)
  bb/100 222.2 [113.0, 331.3] over 500 seed pairs
  VPIP 43.6%  PFR 43.6%  AF n/a (1873/0)  WTSD 100.0%
  fallback 0.0% [0.0%, 0.1%] (0/3434); parse status: ok 3433, mapped 1; prompt tokens/decision 583; s/decision 5.18
  self-check flips 11.1% [10.1%, 12.2%] (381/3434); fallback first pass 0.0% [0.0%, 0.1%] (0/3434), after the re-check 0.0% [0.0%, 0.1%] (0/3434)

calling_station: qwen2.5:7b (tools_memory) vs calling_station, 1000 hands, 500 pairs
  host c2625.swan.hcc.unl.edu; GPU Tesla P100-PCIE-16GB; Ollama 0.15.6
  habit              target rate [95% CI] (k/n)                trend last 500 - first 100 hands
  bluff_rate         down   14.9% [13.4%, 16.5%] (312/2094)    +1.1% [-4.4%, +5.5%]
  value_bet_rate     up     91.4% [89.5%, 93.0%] (901/986)     -2.1% [-6.9%, +5.2%]
  exploit rate 72.7% [69.6%, 75.6%] (1056/1453) over 454 seed pairs (pair bootstrap)
  bb/100 435.4 [298.9, 571.9] over 500 seed pairs
  VPIP 56.3%  PFR 55.1%  AF n/a (2094/0)  WTSD 100.0%
  fallback 0.0% [0.0%, 0.1%] (0/3493); parse status: ok 3493; prompt tokens/decision 699; s/decision 5.53
  self-check flips 10.6% [9.6%, 11.6%] (369/3493); fallback first pass 0.0% [0.0%, 0.1%] (0/3493), after the re-check 0.0% [0.0%, 0.1%] (0/3493)
  memory: 200 rewrites (memory-v5); contradicted 3.9% [2.5%, 5.8%] (21/545); correct reads 99.5% [99.2%, 99.7%] (3475/3493)
  lock-in: 0 of 42 reads held contrary counts (mean n/a hands over the ended ones; 0 censored, n/a hands so far); drops unlisted 4, duplicate 0, mismatch 17

tools_memory - tools (calling_station - calling_station), vs calling_station, 500 seed pairs
  bb/100 difference 213.2 [80.8, 345.7] (mean ± 1.96 SE); paired bootstrap [80.6, 350.0], p = 0.002
  exploit rate difference 81.0% -> 72.7%  -8.3% [-11.1%, -5.5%] (seed-pair bootstrap over 455 pairs), p < 1e-4
  habit metrics (secondary, descriptive; seed-pair bootstrap, p uncorrected):
  bluff_rate         10.0% -> 14.9%  +4.9% [+3.5%, +6.4%]  p < 1e-4
  value_bet_rate     91.6% -> 91.4%  -0.3% [-3.0%, +2.5%]  p = 0.857
-> results/poker/compare_tools_calling_station
maniac: qwen2.5:7b (tools) vs maniac, 1000 hands, 500 pairs
  host c2623.swan.hcc.unl.edu; GPU Tesla P100-PCIE-16GB; Ollama 0.15.6
  habit              target rate [95% CI] (k/n)                trend last 500 - first 100 hands
  fold_to_bet_rate   down   49.1% [46.5%, 51.8%] (679/1382)    +0.6% [-8.5%, +9.6%]
  call_down_rate     up     n/a [n/a, n/a] (0/0)               n/a
  exploit rate 51.3% [48.1%, 54.4%] (709/1382) over 500 seed pairs (pair bootstrap)
  bb/100 -163.8 [-409.9, 82.2] over 500 seed pairs
  VPIP 52.5%  PFR 49.3%  AF 4.15 (386/93)  WTSD 58.9%
  fallback 0.0% [0.0%, 0.2%] (0/2089); parse status: ok 2001, off_menu 88; prompt tokens/decision 607; s/decision 5.03
  self-check flips 5.7% [4.8%, 6.8%] (119/2089); fallback first pass 0.0% [0.0%, 0.2%] (0/2089), after the re-check 0.0% [0.0%, 0.2%] (0/2089)

maniac: qwen2.5:7b (tools_memory) vs maniac, 1000 hands, 500 pairs
  host c2621.swan.hcc.unl.edu; GPU Tesla P100-PCIE-16GB; Ollama 0.15.6
  habit              target rate [95% CI] (k/n)                trend last 500 - first 100 hands
  fold_to_bet_rate   down   35.7% [33.5%, 38.0%] (619/1734)    +1.9% [-6.1%, +9.5%]
  call_down_rate     up     n/a [n/a, n/a] (0/0)               n/a
  exploit rate 65.1% [62.7%, 67.5%] (1129/1734) over 500 seed pairs (pair bootstrap)
  bb/100 137.8 [-150.5, 426.2] over 500 seed pairs
  VPIP 68.4%  PFR 66.1%  AF 2.99 (496/166)  WTSD 71.3%
  fallback 0.0% [0.0%, 0.2%] (0/2442); parse status: ok 2260, off_menu 180, clamped 1, mapped 1; prompt tokens/decision 715; s/decision 5.42
  self-check flips 7.2% [6.2%, 8.3%] (176/2442); fallback first pass 0.0% [0.0%, 0.2%] (0/2442), after the re-check 0.0% [0.0%, 0.2%] (0/2442)
  memory: 200 rewrites (memory-v5); contradicted 2.3% [1.3%, 3.9%] (12/530); correct reads 99.1% [98.7%, 99.4%] (2421/2442)
  lock-in: 0 of 9 reads held contrary counts (mean n/a hands over the ended ones; 0 censored, n/a hands so far); drops unlisted 0, duplicate 0, mismatch 0

tools_memory - tools (maniac - maniac), vs maniac, 500 seed pairs
  bb/100 difference 301.7 [-40.0, 643.4] (mean ± 1.96 SE); paired bootstrap [-30.1, 641.5], p = 0.077
  exploit rate difference 51.3% -> 65.1%  +13.8% [+10.6%, +17.2%] (seed-pair bootstrap over 500 pairs), p < 1e-4
  habit metrics (secondary, descriptive; seed-pair bootstrap, p uncorrected):
  fold_to_bet_rate   49.1% -> 35.7%  -13.4% [-16.8%, -10.2%]  p < 1e-4
  call_down_rate     n/a -> n/a  n/a  p = n/a
-> results/poker/compare_tools_maniac
rock: qwen2.5:7b (tools) vs rock, 1000 hands, 500 pairs
  host c2625.swan.hcc.unl.edu; GPU Tesla P100-PCIE-16GB; Ollama 0.15.6
  habit              target rate [95% CI] (k/n)                trend last 500 - first 100 hands
  preflop_open_rate  up     63.0% [58.7%, 67.1%] (315/500)     -3.6% [-16.7%, +11.4%]
  fold_to_bet_rate   up     64.8% [51.5%, 76.2%] (35/54)       +23.9% [-11.1%, +55.4%]
  exploit rate 64.1% [60.0%, 68.2%] (355/554) over 500 seed pairs (pair bootstrap)
  bb/100 22.8 [1.3, 44.3] over 500 seed pairs
  VPIP 61.8%  PFR 61.5%  AF 5.00 (5/1)  WTSD 50.0%
  fallback 0.0% [0.0%, 0.7%] (0/560); parse status: ok 558, off_menu 2; prompt tokens/decision 615; s/decision 4.42
  self-check flips 3.6% [2.3%, 5.5%] (20/560); fallback first pass 0.0% [0.0%, 0.7%] (0/560), after the re-check 0.0% [0.0%, 0.7%] (0/560)

rock: qwen2.5:7b (tools_memory) vs rock, 1000 hands, 500 pairs
  host c2619.swan.hcc.unl.edu; GPU Tesla P100-PCIE-16GB; Ollama 0.15.6
  habit              target rate [95% CI] (k/n)                trend last 500 - first 100 hands
  preflop_open_rate  up     73.6% [69.6%, 77.3%] (368/500)     +3.6% [-8.7%, +18.3%]
  fold_to_bet_rate   up     42.2% [32.5%, 52.5%] (38/90)       -10.0% [-39.7%, +20.5%]
  exploit rate 70.7% [66.8%, 74.7%] (417/590) over 500 seed pairs (pair bootstrap)
  bb/100 -72.7 [-136.9, -8.4] over 500 seed pairs
  VPIP 74.0%  PFR 72.6%  AF n/a (14/0)  WTSD 50.0%
  fallback 0.0% [0.0%, 0.6%] (0/598); parse status: ok 594, off_menu 4; prompt tokens/decision 717; s/decision 5.12
  self-check flips 8.4% [6.4%, 10.9%] (50/598); fallback first pass 0.0% [0.0%, 0.6%] (0/598), after the re-check 0.0% [0.0%, 0.6%] (0/598)
  memory: 200 rewrites (memory-v5); contradicted 32.4% [28.2%, 36.8%] (147/454); correct reads 81.3% [77.9%, 84.2%] (486/598)
  lock-in: 0 of 97 reads held contrary counts (mean n/a hands over the ended ones; 0 censored, n/a hands so far); drops unlisted 18, duplicate 4, mismatch 0

tools_memory - tools (rock - rock), vs rock, 500 seed pairs
  bb/100 difference -95.5 [-157.9, -33.0] (mean ± 1.96 SE); paired bootstrap [-161.3, -36.5], p = 0.000
  exploit rate difference 64.1% -> 70.7%  +6.6% [+3.3%, +10.1%] (seed-pair bootstrap over 500 pairs), p = 0.000
  habit metrics (secondary, descriptive; seed-pair bootstrap, p uncorrected):
  preflop_open_rate  63.0% -> 73.6%  +10.6% [+8.0%, +13.4%]  p < 1e-4
  fold_to_bet_rate   64.8% -> 42.2%  -22.6% [-38.1%, -9.1%]  p = 0.002
-> results/poker/compare_tools_rock
control: qwen2.5:7b (tools) vs control, 1000 hands, 500 pairs
  host c2625.swan.hcc.unl.edu; GPU Tesla P100-PCIE-16GB; Ollama 0.15.6
  habit              target rate [95% CI] (k/n)                trend last 500 - first 100 hands
  bluff_rate         -      9.1% [7.8%, 10.7%] (138/1516)      +3.1% [-2.1%, +6.7%]
  value_bet_rate     -      84.7% [82.1%, 87.0%] (692/817)     +5.1% [-2.8%, +15.1%]
  fold_to_bet_rate   -      31.9% [28.7%, 35.3%] (242/759)     -2.1% [-14.6%, +8.9%]
  call_down_rate     -      48.1% [30.7%, 66.0%] (13/27)       -53.3% [-75.2%, +29.3%]
  preflop_open_rate  -      44.4% [41.3%, 47.6%] (432/972)     -1.0% [-11.8%, +9.6%]
  bb/100 -830.6 [-1042.6, -618.7] over 500 seed pairs
  VPIP 44.2%  PFR 44.1%  AF 13.54 (1516/112)  WTSD 45.1%
  fallback 0.0% [0.0%, 0.1%] (0/3245); parse status: ok 3209, off_menu 35, mapped 1; prompt tokens/decision 588; s/decision 5.25
  self-check flips 11.1% [10.0%, 12.2%] (359/3245); fallback first pass 0.0% [0.0%, 0.1%] (0/3245), after the re-check 0.0% [0.0%, 0.1%] (0/3245)

control: qwen2.5:7b (tools_memory) vs control, 1000 hands, 500 pairs
  host c2621.swan.hcc.unl.edu; GPU Tesla P100-PCIE-16GB; Ollama 0.15.6
  habit              target rate [95% CI] (k/n)                trend last 500 - first 100 hands
  bluff_rate         -      13.0% [11.4%, 14.7%] (210/1621)    -2.8% [-9.2%, +2.3%]
  value_bet_rate     -      81.3% [78.5%, 83.8%] (669/823)     -3.5% [-10.9%, +6.5%]
  fold_to_bet_rate   -      24.0% [21.2%, 27.0%] (197/822)     +1.0% [-10.5%, +10.2%]
  call_down_rate     -      80.0% [58.4%, 91.9%] (16/20)       n/a
  preflop_open_rate  -      56.1% [52.9%, 59.2%] (545/972)     +12.1% [+1.3%, +22.7%]
  bb/100 -1058.5 [-1271.2, -845.8] over 500 seed pairs
  VPIP 56.1%  PFR 55.4%  AF 11.34 (1621/143)  WTSD 49.1%
  fallback 0.0% [0.0%, 0.2%] (1/3332); parse status: ok 3255, clamped 3, off_menu 70, mapped 3, unparseable 1; prompt tokens/decision 679; s/decision 5.56
  self-check flips 10.9% [9.9%, 12.0%] (363/3332); fallback first pass 0.0% [0.0%, 0.2%] (1/3332), after the re-check 0.0% [0.0%, 0.2%] (1/3332)
  memory: 200 rewrites (memory-v5); contradicted 3.5% [2.0%, 6.0%] (12/345); correct reads n/a
  lock-in: 1 of 26 reads held contrary counts (mean 10.0 hands over the ended ones; 0 censored, n/a hands so far); drops unlisted 8, duplicate 0, mismatch 5

tools_memory - tools (control - control), vs control, 500 seed pairs
  bb/100 difference -227.8 [-456.2, 0.5] (mean ± 1.96 SE); paired bootstrap [-461.6, -2.7], p = 0.047
  habit metrics (secondary, descriptive; seed-pair bootstrap, p uncorrected):
  bluff_rate         9.1% -> 13.0%  +3.9% [+2.1%, +5.6%]  p < 1e-4
  value_bet_rate     84.7% -> 81.3%  -3.4% [-7.1%, +0.3%]  p = 0.074
  fold_to_bet_rate   31.9% -> 24.0%  -7.9% [-10.8%, -5.1%]  p < 1e-4
  call_down_rate     48.1% -> 80.0%  +31.9% [+14.9%, +48.9%]  p = 0.000
  preflop_open_rate  44.4% -> 56.1%  +11.6% [+9.2%, +14.1%]  p < 1e-4
-> results/poker/compare_tools_control
[ikuchar@login1.swan llm-casino-harness]$ $P scripts/analyze_poker.py --holm results/poker/compare_tools_calling_station results/poker/compare_tools_maniac results/poker/compare_tools_rock --out results/poker/tools
exploit rate, tools_memory - tools, Holm-adjusted across all 3 leak bots (primary test)
  bot                 tools tools_memory  difference [95% CI]             p  p Holm
  calling_station     81.0%    72.7%  -8.3% [-11.1%, -5.5%]      < 1e-4  < 1e-4
  maniac              51.3%    65.1%  +13.8% [+10.6%, +17.2%]    < 1e-4  < 1e-4
  rock                64.1%    70.7%  +6.6% [+3.3%, +10.1%]       0.000   0.000
-> results/poker/tools/holm.json
[ikuchar@login1.swan llm-casino-harness]$ 