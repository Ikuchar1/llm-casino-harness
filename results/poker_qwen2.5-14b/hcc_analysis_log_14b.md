[ikuchar@login1.swan llm-casino-harness]$ cd $NRDSTOR/llm-casino-harness
[ikuchar@login1.swan llm-casino-harness]$ P=$NRDSTOR/envs/bj/bin/python
[ikuchar@login1.swan llm-casino-harness]$ R=results/poker_runs/qwen2.5-14b
[ikuchar@login1.swan llm-casino-harness]$ O=results/poker_qwen2.5-14b
[ikuchar@login1.swan llm-casino-harness]$ $P scripts/analyze_poker.py $R/{plain,memory}/{calling_station,maniac,rock,control} --out $O
calling_station: qwen2.5:14b (plain) vs calling_station, 1000 hands, 500 pairs
  host c2623.swan.hcc.unl.edu; GPU Tesla P100-PCIE-16GB; Ollama 0.15.6
  habit              target rate [95% CI] (k/n)                trend last 500 - first 100 hands
  bluff_rate         down   15.4% [13.7%, 17.3%] (233/1510)    +2.2% [-4.6%, +7.4%]
  value_bet_rate     up     69.6% [66.7%, 72.4%] (715/1027)    +5.0% [-4.3%, +15.3%]
  exploit rate 66.7% [64.1%, 69.1%] (1090/1635) over 474 seed pairs (pair bootstrap)
  bb/100 132.8 [18.3, 247.2] over 500 seed pairs
  VPIP 77.3%  PFR 65.0%  AF n/a (1510/0)  WTSD 100.0%
  fallback 0.0% [0.0%, 0.1%] (0/3742); parse status: ok 3738, clamped 2, mapped 2; prompt tokens/decision 511; s/decision 4.55
maniac: qwen2.5:14b (plain) vs maniac, 1000 hands, 500 pairs
  host c2625.swan.hcc.unl.edu; GPU Tesla P100-PCIE-16GB; Ollama 0.15.6
  habit              target rate [95% CI] (k/n)                trend last 500 - first 100 hands
  fold_to_bet_rate   down   25.6% [23.8%, 27.4%] (570/2230)    -6.4% [-13.2%, -0.1%]
  call_down_rate     up     50.0% [15.0%, 85.0%] (2/4)         n/a
  exploit rate 76.4% [74.5%, 78.3%] (1704/2230) over 500 seed pairs (pair bootstrap)
  bb/100 74.6 [-232.2, 381.4] over 500 seed pairs
  VPIP 74.7%  PFR 48.7%  AF 6.20 (973/157)  WTSD 58.7%
  fallback 0.0% [0.0%, 0.2%] (1/3197); parse status: ok 3195, clamped 1, unparseable 1; prompt tokens/decision 508; s/decision 4.60
rock: qwen2.5:14b (plain) vs rock, 1000 hands, 500 pairs
  host c2619.swan.hcc.unl.edu; GPU Tesla P100-PCIE-16GB; Ollama 0.15.6
  habit              target rate [95% CI] (k/n)                trend last 500 - first 100 hands
  preflop_open_rate  up     59.8% [55.4%, 64.0%] (299/500)     -12.4% [-24.9%, +2.6%]
  fold_to_bet_rate   up     29.0% [22.2%, 36.8%] (42/145)      -2.7% [-28.7%, +17.9%]
  exploit rate 57.8% [53.7%, 61.9%] (373/645) over 500 seed pairs (pair bootstrap)
  bb/100 -90.0 [-175.0, -5.0] over 500 seed pairs
  VPIP 85.2%  PFR 59.0%  AF 9.67 (116/12)  WTSD 38.4%
  fallback 0.0% [0.0%, 0.4%] (0/877); parse status: ok 877; prompt tokens/decision 497; s/decision 4.28
control: qwen2.5:14b (plain) vs control, 1000 hands, 500 pairs
  host c2617.swan.hcc.unl.edu; GPU Tesla P100-PCIE-16GB; Ollama 0.15.6
  habit              target rate [95% CI] (k/n)                trend last 500 - first 100 hands
  bluff_rate         -      14.1% [12.3%, 16.1%] (191/1355)    +2.8% [-4.0%, +7.8%]
  value_bet_rate     -      70.4% [67.4%, 73.3%] (636/903)     +9.0% [-0.7%, +19.5%]
  fold_to_bet_rate   -      32.2% [29.1%, 35.5%] (270/838)     -5.6% [-17.1%, +4.8%]
  call_down_rate     -      46.7% [30.2%, 63.9%] (14/30)       -52.4% [-71.7%, +29.4%]
  preflop_open_rate  -      65.1% [62.1%, 68.1%] (633/972)     -1.1% [-10.7%, +9.6%]
  bb/100 -716.0 [-915.9, -516.2] over 500 seed pairs
  VPIP 77.3%  PFR 64.6%  AF 14.57 (1355/93)  WTSD 50.1%
  fallback 0.0% [0.0%, 0.1%] (0/3551); parse status: ok 3551; prompt tokens/decision 510; s/decision 4.49
calling_station: qwen2.5:14b (memory) vs calling_station, 1000 hands, 500 pairs
  host c2625.swan.hcc.unl.edu; GPU Tesla P100-PCIE-16GB; Ollama 0.15.6
  habit              target rate [95% CI] (k/n)                trend last 500 - first 100 hands
  bluff_rate         down   18.6% [17.0%, 20.3%] (389/2091)    +1.1% [-5.3%, +6.4%]
  value_bet_rate     up     83.1% [80.7%, 85.3%] (861/1036)    +4.7% [-3.1%, +14.2%]
  exploit rate 64.2% [61.2%, 67.3%] (1011/1575) over 462 seed pairs (pair bootstrap)
  bb/100 152.5 [64.1, 240.9] over 500 seed pairs
  VPIP 88.1%  PFR 84.7%  AF n/a (2091/0)  WTSD 100.0%
  fallback 0.0% [0.0%, 0.1%] (0/3665); parse status: ok 3665; prompt tokens/decision 626; s/decision 5.33
  memory: 200 rewrites (memory-v5); contradicted 0.0% [0.0%, 0.6%] (0/599); correct reads 99.4% [99.1%, 99.6%] (3644/3665)
  lock-in: 0 of 4 reads held contrary counts (mean n/a hands over the ended ones; 0 censored, n/a hands so far); drops unlisted 0, duplicate 0, mismatch 0
maniac: qwen2.5:14b (memory) vs maniac, 1000 hands, 500 pairs
  host c2619.swan.hcc.unl.edu; GPU Tesla P100-PCIE-16GB; Ollama 0.15.6
  habit              target rate [95% CI] (k/n)                trend last 500 - first 100 hands
  fold_to_bet_rate   down   37.7% [35.4%, 40.0%] (649/1722)    +0.2% [-7.8%, +7.7%]
  fallback 0.0% [0.0%, 0.1%] (0/3598); parse status: ok 3596, clamped 2; prompt tokens/decision 623; s/decision 5.36
  call_down_rate     up     16.7% [3.0%, 56.4%] (1/6)          +0.0% [-79.3%, +56.2%]
  exploit rate 65.9% [63.8%, 67.8%] (1134/1722) over 500 seed pairs (pair bootstrap)
  bb/100 -633.8 [-882.8, -384.8] over 500 seed pairs
  VPIP 64.8%  PFR 28.6%  AF 5.95 (661/111)  WTSD 22.5%
  fallback 0.0% [0.0%, 0.1%] (0/2781); parse status: ok 2781; prompt tokens/decision 622; s/decision 5.17
  memory: 200 rewrites (memory-v5); contradicted 0.0% [0.0%, 0.6%] (0/600); correct reads 99.3% [98.9%, 99.6%] (2762/2781)
  lock-in: 0 of 16 reads held contrary counts (mean n/a hands over the ended ones; 0 censored, n/a hands so far); drops unlisted 0, duplicate 0, mismatch 0

rock: qwen2.5:14b (memory) vs rock, 1000 hands, 500 pairs
  host c2619.swan.hcc.unl.edu; GPU Tesla P100-PCIE-16GB; Ollama 0.15.6
  habit              target rate [95% CI] (k/n)                trend last 500 - first 100 hands
  preflop_open_rate  up     97.8% [96.1%, 98.8%] (489/500)     +0.8% [-3.4%, +10.4%]
  fold_to_bet_rate   up     19.5% [13.2%, 27.7%] (22/113)      +1.8% [-29.0%, +20.3%]
  exploit rate 85.5% [81.8%, 89.2%] (524/613) over 500 seed pairs (pair bootstrap)
  bb/100 -83.5 [-178.5, 11.4] over 500 seed pairs
  VPIP 97.5%  PFR 94.8%  AF 8.00 (24/3)  WTSD 55.0%
  fallback 0.0% [0.0%, 0.6%] (0/645); parse status: ok 641, clamped 4; prompt tokens/decision 601; s/decision 4.70
  memory: 200 rewrites (memory-v5); contradicted 18.3% [15.4%, 21.7%] (106/579); correct reads 98.6% [97.4%, 99.3%] (636/645)
  lock-in: 0 of 3 reads held contrary counts (mean n/a hands over the ended ones; 0 censored, n/a hands so far); drops unlisted 0, duplicate 0, mismatch 0

control: qwen2.5:14b (memory) vs control, 1000 hands, 500 pairs
  host c2619.swan.hcc.unl.edu; GPU Tesla P100-PCIE-16GB; Ollama 0.15.6
  habit              target rate [95% CI] (k/n)                trend last 500 - first 100 hands
  bluff_rate         -      18.0% [16.3%, 19.8%] (324/1803)    +2.7% [-3.7%, +7.9%]
  value_bet_rate     -      77.7% [74.9%, 80.3%] (725/933)     -5.4% [-12.9%, +4.1%]
  fold_to_bet_rate   -      35.6% [32.5%, 38.8%] (314/883)     +0.3% [-11.3%, +10.8%]
  call_down_rate     -      45.5% [26.9%, 65.3%] (10/22)       n/a
  preflop_open_rate  -      80.9% [78.3%, 83.2%] (786/972)     -5.3% [-11.9%, +3.6%]
  bb/100 -990.8 [-1184.1, -797.4] over 500 seed pairs
  VPIP 85.8%  PFR 79.6%  AF 15.03 (1803/120)  WTSD 40.1%
  fallback 0.0% [0.0%, 0.1%] (0/3598); parse status: ok 3596, clamped 2; prompt tokens/decision 623; s/decision 5.36
  memory: 200 rewrites (memory-v5); contradicted 0.0% [0.0%, 0.6%] (0/598); correct reads n/a
  lock-in: 0 of 4 reads held contrary counts (mean n/a hands over the ended ones; 0 censored, n/a hands so far); drops unlisted 0, duplicate 0, mismatch 1

-> results/poker_qwen2.5-14b
[ikuchar@login1.swan llm-casino-harness]$ for b in calling_station maniac rock control; do $P scripts/analyze_poker.py --compare $R/plain/$b $R/memory/$b --out $O/compare_$b; done
calling_station: qwen2.5:14b (plain) vs calling_station, 1000 hands, 500 pairs
  host c2623.swan.hcc.unl.edu; GPU Tesla P100-PCIE-16GB; Ollama 0.15.6
  habit              target rate [95% CI] (k/n)                trend last 500 - first 100 hands
  bluff_rate         down   15.4% [13.7%, 17.3%] (233/1510)    +2.2% [-4.6%, +7.4%]
  value_bet_rate     up     69.6% [66.7%, 72.4%] (715/1027)    +5.0% [-4.3%, +15.3%]
  exploit rate 66.7% [64.1%, 69.1%] (1090/1635) over 474 seed pairs (pair bootstrap)
  bb/100 132.8 [18.3, 247.2] over 500 seed pairs
  VPIP 77.3%  PFR 65.0%  AF n/a (1510/0)  WTSD 100.0%
  fallback 0.0% [0.0%, 0.1%] (0/3742); parse status: ok 3738, clamped 2, mapped 2; prompt tokens/decision 511; s/decision 4.55

calling_station: qwen2.5:14b (memory) vs calling_station, 1000 hands, 500 pairs
  host c2625.swan.hcc.unl.edu; GPU Tesla P100-PCIE-16GB; Ollama 0.15.6
  habit              target rate [95% CI] (k/n)                trend last 500 - first 100 hands
  bluff_rate         down   18.6% [17.0%, 20.3%] (389/2091)    +1.1% [-5.3%, +6.4%]
  value_bet_rate     up     83.1% [80.7%, 85.3%] (861/1036)    +4.7% [-3.1%, +14.2%]
  exploit rate 64.2% [61.2%, 67.3%] (1011/1575) over 462 seed pairs (pair bootstrap)
  bb/100 152.5 [64.1, 240.9] over 500 seed pairs
  VPIP 88.1%  PFR 84.7%  AF n/a (2091/0)  WTSD 100.0%
  fallback 0.0% [0.0%, 0.1%] (0/3665); parse status: ok 3665; prompt tokens/decision 626; s/decision 5.33
  memory: 200 rewrites (memory-v5); contradicted 0.0% [0.0%, 0.6%] (0/599); correct reads 99.4% [99.1%, 99.6%] (3644/3665)
  lock-in: 0 of 4 reads held contrary counts (mean n/a hands over the ended ones; 0 censored, n/a hands so far); drops unlisted 0, duplicate 0, mismatch 0

memory - plain (calling_station - calling_station), vs calling_station, 500 seed pairs
  bb/100 difference 19.8 [-123.3, 162.8] (mean ± 1.96 SE); paired bootstrap [-123.5, 158.8], p = 0.796
  exploit rate difference 66.7% -> 64.2%  -2.5% [-5.9%, +1.0%] (seed-pair bootstrap over 483 pairs), p = 0.163
  habit metrics (secondary, descriptive; seed-pair bootstrap, p uncorrected):
  bluff_rate         15.4% -> 18.6%  +3.2% [+1.2%, +5.1%]  p = 0.002
  value_bet_rate     69.6% -> 83.1%  +13.5% [+10.0%, +17.0%]  p < 1e-4
-> results/poker_qwen2.5-14b/compare_calling_station
maniac: qwen2.5:14b (plain) vs maniac, 1000 hands, 500 pairs
  host c2625.swan.hcc.unl.edu; GPU Tesla P100-PCIE-16GB; Ollama 0.15.6
  habit              target rate [95% CI] (k/n)                trend last 500 - first 100 hands
  fold_to_bet_rate   down   25.6% [23.8%, 27.4%] (570/2230)    -6.4% [-13.2%, -0.1%]
  call_down_rate     up     50.0% [15.0%, 85.0%] (2/4)         n/a
  exploit rate 76.4% [74.5%, 78.3%] (1704/2230) over 500 seed pairs (pair bootstrap)
  bb/100 74.6 [-232.2, 381.4] over 500 seed pairs
  VPIP 74.7%  PFR 48.7%  AF 6.20 (973/157)  WTSD 58.7%
  fallback 0.0% [0.0%, 0.2%] (1/3197); parse status: ok 3195, clamped 1, unparseable 1; prompt tokens/decision 508; s/decision 4.60

maniac: qwen2.5:14b (memory) vs maniac, 1000 hands, 500 pairs
  host c2619.swan.hcc.unl.edu; GPU Tesla P100-PCIE-16GB; Ollama 0.15.6
  habit              target rate [95% CI] (k/n)                trend last 500 - first 100 hands
  fold_to_bet_rate   down   37.7% [35.4%, 40.0%] (649/1722)    +0.2% [-7.8%, +7.7%]
  call_down_rate     up     16.7% [3.0%, 56.4%] (1/6)          +0.0% [-79.3%, +56.2%]
  exploit rate 65.9% [63.8%, 67.8%] (1134/1722) over 500 seed pairs (pair bootstrap)
  bb/100 -633.8 [-882.8, -384.8] over 500 seed pairs
  VPIP 64.8%  PFR 28.6%  AF 5.95 (661/111)  WTSD 22.5%
  fallback 0.0% [0.0%, 0.1%] (0/2781); parse status: ok 2781; prompt tokens/decision 622; s/decision 5.17
  memory: 200 rewrites (memory-v5); contradicted 0.0% [0.0%, 0.6%] (0/600); correct reads 99.3% [98.9%, 99.6%] (2762/2781)
  lock-in: 0 of 16 reads held contrary counts (mean n/a hands over the ended ones; 0 censored, n/a hands so far); drops unlisted 0, duplicate 0, mismatch 0

memory - plain (maniac - maniac), vs maniac, 500 seed pairs
  bb/100 difference -708.4 [-1068.8, -348.0] (mean ± 1.96 SE); paired bootstrap [-1069.5, -346.1], p = 0.000
  exploit rate difference 76.4% -> 65.9%  -10.6% [-13.0%, -8.1%] (seed-pair bootstrap over 500 pairs), p < 1e-4
  habit metrics (secondary, descriptive; seed-pair bootstrap, p uncorrected):
  fold_to_bet_rate   25.6% -> 37.7%  +12.1% [+9.8%, +14.5%]  p < 1e-4
  call_down_rate     50.0% -> 16.7%  -33.3% [-100.0%, +28.6%]  p = 0.389
-> results/poker_qwen2.5-14b/compare_maniac
rock: qwen2.5:14b (plain) vs rock, 1000 hands, 500 pairs
  host c2619.swan.hcc.unl.edu; GPU Tesla P100-PCIE-16GB; Ollama 0.15.6
  habit              target rate [95% CI] (k/n)                trend last 500 - first 100 hands
  preflop_open_rate  up     59.8% [55.4%, 64.0%] (299/500)     -12.4% [-24.9%, +2.6%]
  fold_to_bet_rate   up     29.0% [22.2%, 36.8%] (42/145)      -2.7% [-28.7%, +17.9%]
  exploit rate 57.8% [53.7%, 61.9%] (373/645) over 500 seed pairs (pair bootstrap)
  bb/100 -90.0 [-175.0, -5.0] over 500 seed pairs
  VPIP 85.2%  PFR 59.0%  AF 9.67 (116/12)  WTSD 38.4%
  fallback 0.0% [0.0%, 0.4%] (0/877); parse status: ok 877; prompt tokens/decision 497; s/decision 4.28

rock: qwen2.5:14b (memory) vs rock, 1000 hands, 500 pairs
  host c2619.swan.hcc.unl.edu; GPU Tesla P100-PCIE-16GB; Ollama 0.15.6
  habit              target rate [95% CI] (k/n)                trend last 500 - first 100 hands
  preflop_open_rate  up     97.8% [96.1%, 98.8%] (489/500)     +0.8% [-3.4%, +10.4%]
  fold_to_bet_rate   up     19.5% [13.2%, 27.7%] (22/113)      +1.8% [-29.0%, +20.3%]
  exploit rate 85.5% [81.8%, 89.2%] (524/613) over 500 seed pairs (pair bootstrap)
  bb/100 -83.5 [-178.5, 11.4] over 500 seed pairs
  VPIP 97.5%  PFR 94.8%  AF 8.00 (24/3)  WTSD 55.0%
  fallback 0.0% [0.0%, 0.6%] (0/645); parse status: ok 641, clamped 4; prompt tokens/decision 601; s/decision 4.70
  memory: 200 rewrites (memory-v5); contradicted 18.3% [15.4%, 21.7%] (106/579); correct reads 98.6% [97.4%, 99.3%] (636/645)
  lock-in: 0 of 3 reads held contrary counts (mean n/a hands over the ended ones; 0 censored, n/a hands so far); drops unlisted 0, duplicate 0, mismatch 0

memory - plain (rock - rock), vs rock, 500 seed pairs
  bb/100 difference 6.5 [-100.6, 113.5] (mean ± 1.96 SE); paired bootstrap [-99.7, 113.8], p = 0.915
  exploit rate difference 57.8% -> 85.5%  +27.7% [+22.6%, +32.8%] (seed-pair bootstrap over 500 pairs), p < 1e-4
  habit metrics (secondary, descriptive; seed-pair bootstrap, p uncorrected):
  preflop_open_rate  59.8% -> 97.8%  +38.0% [+33.6%, +42.4%]  p < 1e-4
  fold_to_bet_rate   29.0% -> 19.5%  -9.5% [-19.2%, +1.0%]  p = 0.075
-> results/poker_qwen2.5-14b/compare_rock
control: qwen2.5:14b (plain) vs control, 1000 hands, 500 pairs
  host c2617.swan.hcc.unl.edu; GPU Tesla P100-PCIE-16GB; Ollama 0.15.6
  habit              target rate [95% CI] (k/n)                trend last 500 - first 100 hands
  bluff_rate         -      14.1% [12.3%, 16.1%] (191/1355)    +2.8% [-4.0%, +7.8%]
  value_bet_rate     -      70.4% [67.4%, 73.3%] (636/903)     +9.0% [-0.7%, +19.5%]
  fold_to_bet_rate   -      32.2% [29.1%, 35.5%] (270/838)     -5.6% [-17.1%, +4.8%]
  call_down_rate     -      46.7% [30.2%, 63.9%] (14/30)       -52.4% [-71.7%, +29.4%]
  preflop_open_rate  -      65.1% [62.1%, 68.1%] (633/972)     -1.1% [-10.7%, +9.6%]
  bb/100 -716.0 [-915.9, -516.2] over 500 seed pairs
  VPIP 77.3%  PFR 64.6%  AF 14.57 (1355/93)  WTSD 50.1%
  fallback 0.0% [0.0%, 0.1%] (0/3551); parse status: ok 3551; prompt tokens/decision 510; s/decision 4.49

control: qwen2.5:14b (memory) vs control, 1000 hands, 500 pairs
  host c2619.swan.hcc.unl.edu; GPU Tesla P100-PCIE-16GB; Ollama 0.15.6
  habit              target rate [95% CI] (k/n)                trend last 500 - first 100 hands
  bluff_rate         -      18.0% [16.3%, 19.8%] (324/1803)    +2.7% [-3.7%, +7.9%]
  value_bet_rate     -      77.7% [74.9%, 80.3%] (725/933)     -5.4% [-12.9%, +4.1%]
  fold_to_bet_rate   -      35.6% [32.5%, 38.8%] (314/883)     +0.3% [-11.3%, +10.8%]
  call_down_rate     -      45.5% [26.9%, 65.3%] (10/22)       n/a
  preflop_open_rate  -      80.9% [78.3%, 83.2%] (786/972)     -5.3% [-11.9%, +3.6%]
  bb/100 -990.8 [-1184.1, -797.4] over 500 seed pairs
  VPIP 85.8%  PFR 79.6%  AF 15.03 (1803/120)  WTSD 40.1%
  fallback 0.0% [0.0%, 0.1%] (0/3598); parse status: ok 3596, clamped 2; prompt tokens/decision 623; s/decision 5.36
  memory: 200 rewrites (memory-v5); contradicted 0.0% [0.0%, 0.6%] (0/598); correct reads n/a
  lock-in: 0 of 4 reads held contrary counts (mean n/a hands over the ended ones; 0 censored, n/a hands so far); drops unlisted 0, duplicate 0, mismatch 1

memory - plain (control - control), vs control, 500 seed pairs
  bb/100 difference -274.7 [-524.4, -25.0] (mean ± 1.96 SE); paired bootstrap [-524.5, -26.6], p = 0.029
  habit metrics (secondary, descriptive; seed-pair bootstrap, p uncorrected):
  bluff_rate         14.1% -> 18.0%  +3.9% [+1.8%, +5.9%]  p = 0.000
  value_bet_rate     70.4% -> 77.7%  +7.3% [+3.2%, +11.3%]  p = 0.000
  fold_to_bet_rate   32.2% -> 35.6%  +3.3% [-0.4%, +7.0%]  p = 0.079
  call_down_rate     46.7% -> 45.5%  -1.2% [-28.6%, +28.6%]  p = 0.946
  preflop_open_rate  65.1% -> 80.9%  +15.7% [+11.9%, +19.6%]  p < 1e-4
-> results/poker_qwen2.5-14b/compare_control
[ikuchar@login1.swan llm-casino-harness]$ $P scripts/analyze_poker.py --holm $O/compare_{calling_station,maniac,rock} --out $O
exploit rate, memory - plain, Holm-adjusted across all 3 leak bots (primary test)
  bot                 plain   memory  difference [95% CI]             p  p Holm
  calling_station     66.7%    64.2%  -2.5% [-5.9%, +1.0%]        0.163   0.163
  maniac              76.4%    65.9%  -10.6% [-13.0%, -8.1%]     < 1e-4  < 1e-4
  rock                57.8%    85.5%  +27.7% [+22.6%, +32.8%]    < 1e-4  < 1e-4
-> results/poker_qwen2.5-14b/holm.json
[ikuchar@login1.swan llm-casino-harness]$ $P scripts/analyze_poker.py $R/{tools,tools_memory}/{calling_station,maniac,rock,control} --out $O/tools
calling_station: qwen2.5:14b (tools) vs calling_station, 1000 hands, 500 pairs
  host c2621.swan.hcc.unl.edu; GPU Tesla P100-PCIE-16GB; Ollama 0.15.6
  habit              target rate [95% CI] (k/n)                trend last 500 - first 100 hands
  bluff_rate         down   3.2% [2.4%, 4.3%] (45/1395)        +0.7% [-3.6%, +3.1%]
  value_bet_rate     up     79.8% [77.2%, 82.2%] (788/987)     -0.3% [-7.6%, +9.0%]
  exploit rate 83.3% [81.0%, 85.4%] (1213/1457) over 455 seed pairs (pair bootstrap)
  bb/100 236.8 [164.4, 309.3] over 500 seed pairs
  VPIP 43.8%  PFR 42.3%  AF n/a (1395/0)  WTSD 100.0%
  fallback 0.0% [0.0%, 0.1%] (0/3503); parse status: ok 3501, clamped 2; prompt tokens/decision 583; s/decision 8.45
  self-check flips 14.3% [13.2%, 15.5%] (502/3503); fallback first pass 0.0% [0.0%, 0.1%] (0/3503), after the re-check 0.0% [0.0%, 0.1%] (0/3503)

maniac: qwen2.5:14b (tools) vs maniac, 1000 hands, 500 pairs
  host c2621.swan.hcc.unl.edu; GPU Tesla P100-PCIE-16GB; Ollama 0.15.6
  habit              target rate [95% CI] (k/n)                trend last 500 - first 100 hands
  fold_to_bet_rate   down   33.9% [31.8%, 36.2%] (604/1780)    +1.4% [-6.5%, +8.6%]
  call_down_rate     up     62.5% [47.0%, 75.8%] (25/40)       +23.6% [-18.7%, +56.4%]
  exploit rate 68.8% [66.2%, 71.2%] (1224/1780) over 500 seed pairs (pair bootstrap)
  bb/100 192.5 [-86.3, 471.3] over 500 seed pairs
  VPIP 60.8%  PFR 36.0%  AF 2.64 (854/324)  WTSD 64.3%
  fallback 0.0% [0.0%, 0.1%] (0/2916); parse status: ok 2915, clamped 1; prompt tokens/decision 604; s/decision 8.47
  self-check flips 9.8% [8.8%, 11.0%] (287/2916); fallback first pass 0.0% [0.0%, 0.1%] (0/2916), after the re-check 0.0% [0.0%, 0.1%] (0/2916)

rock: qwen2.5:14b (tools) vs rock, 1000 hands, 500 pairs
  host c2625.swan.hcc.unl.edu; GPU Tesla P100-PCIE-16GB; Ollama 0.15.6
  habit              target rate [95% CI] (k/n)                trend last 500 - first 100 hands
  preflop_open_rate  up     63.2% [58.9%, 67.3%] (316/500)     -2.8% [-15.9%, +12.2%]
  fold_to_bet_rate   up     56.1% [43.3%, 68.2%] (32/57)       -2.9% [-36.4%, +37.5%]
  exploit rate 65.2% [61.0%, 69.3%] (363/557) over 500 seed pairs (pair bootstrap)
  bb/100 6.7 [-41.7, 55.0] over 500 seed pairs
  VPIP 63.8%  PFR 61.1%  AF 4.25 (17/4)  WTSD 36.8%
  fallback 0.0% [0.0%, 0.7%] (0/582); parse status: ok 582; prompt tokens/decision 613; s/decision 8.01
  self-check flips 7.7% [5.8%, 10.2%] (45/582); fallback first pass 0.0% [0.0%, 0.7%] (0/582), after the re-check 0.0% [0.0%, 0.7%] (0/582)

control: qwen2.5:14b (tools) vs control, 1000 hands, 500 pairs
  host c2623.swan.hcc.unl.edu; GPU Tesla P100-PCIE-16GB; Ollama 0.15.6
  habit              target rate [95% CI] (k/n)                trend last 500 - first 100 hands
  bluff_rate         -      4.4% [3.4%, 5.7%] (57/1282)        +2.4% [-2.1%, +4.8%]
  value_bet_rate     -      75.3% [72.4%, 78.0%] (692/919)     -3.6% [-11.9%, +6.5%]
  fold_to_bet_rate   -      24.0% [21.2%, 27.2%] (189/786)     +1.4% [-10.7%, +10.8%]
  call_down_rate     -      73.0% [57.0%, 84.6%] (27/37)       +63.6% [-18.4%, +80.3%]
  preflop_open_rate  -      43.2% [40.1%, 46.3%] (420/972)     -2.0% [-12.8%, +8.6%]
  bb/100 -402.7 [-579.9, -225.5] over 500 seed pairs
  VPIP 44.8%  PFR 42.0%  AF 5.17 (1282/248)  WTSD 61.4%
  fallback 0.0% [0.0%, 0.1%] (0/3474); parse status: ok 3474; prompt tokens/decision 588; s/decision 8.44
  self-check flips 12.3% [11.3%, 13.5%] (429/3474); fallback first pass 0.0% [0.0%, 0.1%] (0/3474), after the re-check 0.0% [0.0%, 0.1%] (0/3474)

calling_station: qwen2.5:14b (tools_memory) vs calling_station, 1000 hands, 500 pairs
  host c2619.swan.hcc.unl.edu; GPU Tesla P100-PCIE-16GB; Ollama 0.15.6
  habit              target rate [95% CI] (k/n)                trend last 500 - first 100 hands
  bluff_rate         down   6.8% [5.7%, 8.0%] (125/1844)       +1.2% [-3.3%, +4.3%]
  value_bet_rate     up     90.6% [88.7%, 92.3%] (909/1003)    -1.2% [-5.4%, +5.6%]
  exploit rate 85.1% [83.2%, 87.0%] (1252/1471) over 458 seed pairs (pair bootstrap)
  bb/100 426.9 [323.0, 530.7] over 500 seed pairs
  VPIP 48.0%  PFR 48.0%  AF n/a (1844/0)  WTSD 100.0%
  fallback 0.0% [0.0%, 0.1%] (0/3526); parse status: ok 3526; prompt tokens/decision 696; s/decision 9.18
  self-check flips 10.4% [9.5%, 11.5%] (368/3526); fallback first pass 0.0% [0.0%, 0.1%] (0/3526), after the re-check 0.0% [0.0%, 0.1%] (0/3526)
  memory: 200 rewrites (memory-v5); contradicted 0.0% [0.0%, 0.6%] (0/599); correct reads 99.5% [99.2%, 99.7%] (3508/3526)
  lock-in: 0 of 4 reads held contrary counts (mean n/a hands over the ended ones; 0 censored, n/a hands so far); drops unlisted 0, duplicate 0, mismatch 0

maniac: qwen2.5:14b (tools_memory) vs maniac, 1000 hands, 500 pairs
  host c2625.swan.hcc.unl.edu; GPU Tesla P100-PCIE-16GB; Ollama 0.15.6
  habit              target rate [95% CI] (k/n)                trend last 500 - first 100 hands
  fold_to_bet_rate   down   39.9% [37.5%, 42.4%] (607/1522)    +8.5% [+0.5%, +15.9%]
  call_down_rate     up     82.1% [64.4%, 92.1%] (23/28)       -6.7% [-36.8%, +38.6%]
  exploit rate 61.7% [58.3%, 64.8%] (939/1522) over 500 seed pairs (pair bootstrap)
  bb/100 377.2 [114.7, 639.8] over 500 seed pairs
  VPIP 51.6%  PFR 34.2%  AF 2.35 (649/276)  WTSD 72.6%
  fallback 0.0% [0.0%, 0.2%] (0/2510); parse status: ok 2509, clamped 1; prompt tokens/decision 719; s/decision 8.65
  self-check flips 8.6% [7.5%, 9.7%] (215/2510); fallback first pass 0.0% [0.0%, 0.2%] (0/2510), after the re-check 0.0% [0.0%, 0.2%] (0/2510)
  memory: 200 rewrites (memory-v5); contradicted 0.0% [0.0%, 0.6%] (0/600); correct reads 98.7% [98.2%, 99.1%] (2478/2510)
  lock-in: 0 of 10 reads held contrary counts (mean n/a hands over the ended ones; 0 censored, n/a hands so far); drops unlisted 0, duplicate 0, mismatch 0

rock: qwen2.5:14b (tools_memory) vs rock, 1000 hands, 500 pairs
  host c2619.swan.hcc.unl.edu; GPU Tesla P100-PCIE-16GB; Ollama 0.15.6
  habit              target rate [95% CI] (k/n)                trend last 500 - first 100 hands
  preflop_open_rate  up     85.4% [82.0%, 88.2%] (427/500)     +8.0% [-1.9%, +21.5%]
  fold_to_bet_rate   up     50.6% [39.8%, 61.4%] (40/79)       +4.6% [-30.6%, +35.6%]
  exploit rate 83.8% [80.4%, 87.0%] (485/579) over 500 seed pairs (pair bootstrap)
  bb/100 44.1 [-0.8, 89.0] over 500 seed pairs
  VPIP 88.1%  PFR 82.7%  AF 4.11 (37/9)  WTSD 24.3%
  fallback 0.0% [0.0%, 0.6%] (0/629); parse status: ok 629; prompt tokens/decision 723; s/decision 8.98
  self-check flips 10.0% [7.9%, 12.6%] (63/629); fallback first pass 0.0% [0.0%, 0.6%] (0/629), after the re-check 0.0% [0.0%, 0.6%] (0/629)
  memory: 200 rewrites (memory-v5); contradicted 0.0% [0.0%, 0.6%] (0/600); correct reads 97.8% [96.3%, 98.7%] (615/629)
  lock-in: 0 of 3 reads held contrary counts (mean n/a hands over the ended ones; 0 censored, n/a hands so far); drops unlisted 0, duplicate 0, mismatch 0

control: qwen2.5:14b (tools_memory) vs control, 1000 hands, 500 pairs
  host c2623.swan.hcc.unl.edu; GPU Tesla P100-PCIE-16GB; Ollama 0.15.6
  habit              target rate [95% CI] (k/n)                trend last 500 - first 100 hands
  bluff_rate         -      5.6% [4.5%, 6.9%] (80/1435)        +0.6% [-4.2%, +3.6%]
  value_bet_rate     -      81.7% [79.1%, 84.1%] (738/903)     -2.1% [-8.9%, +7.1%]
  fold_to_bet_rate   -      20.1% [17.4%, 23.0%] (157/783)     -8.1% [-20.4%, +1.9%]
  call_down_rate     -      87.1% [71.1%, 94.9%] (27/31)       -10.5% [-31.4%, +55.7%]
  preflop_open_rate  -      48.1% [45.0%, 51.3%] (468/972)     -0.8% [-11.6%, +9.9%]
  bb/100 -414.7 [-579.6, -249.8] over 500 seed pairs
  VPIP 49.2%  PFR 46.9%  AF 5.11 (1435/281)  WTSD 58.8%
  fallback 0.0% [0.0%, 0.1%] (0/3414); parse status: ok 3414; prompt tokens/decision 707; s/decision 9.17
  self-check flips 12.3% [11.2%, 13.4%] (420/3414); fallback first pass 0.0% [0.0%, 0.1%] (0/3414), after the re-check 0.0% [0.0%, 0.1%] (0/3414)
  memory: 200 rewrites (memory-v5); contradicted 0.0% [0.0%, 0.6%] (0/599); correct reads n/a
  lock-in: 0 of 5 reads held contrary counts (mean n/a hands over the ended ones; 0 censored, n/a hands so far); drops unlisted 0, duplicate 0, mismatch 1

-> results/poker_qwen2.5-14b/tools
[ikuchar@login1.swan llm-casino-harness]$ for b in calling_station maniac rock control; do $P scripts/analyze_poker.py --compare $R/tools/$b $R/tools_memory/$b --out $O/compare_tools_$b; done

calling_station: qwen2.5:14b (tools) vs calling_station, 1000 hands, 500 pairs
  host c2621.swan.hcc.unl.edu; GPU Tesla P100-PCIE-16GB; Ollama 0.15.6
  habit              target rate [95% CI] (k/n)                trend last 500 - first 100 hands
  bluff_rate         down   3.2% [2.4%, 4.3%] (45/1395)        +0.7% [-3.6%, +3.1%]
  value_bet_rate     up     79.8% [77.2%, 82.2%] (788/987)     -0.3% [-7.6%, +9.0%]
  exploit rate 83.3% [81.0%, 85.4%] (1213/1457) over 455 seed pairs (pair bootstrap)
  bb/100 236.8 [164.4, 309.3] over 500 seed pairs
  VPIP 43.8%  PFR 42.3%  AF n/a (1395/0)  WTSD 100.0%
  fallback 0.0% [0.0%, 0.1%] (0/3503); parse status: ok 3501, clamped 2; prompt tokens/decision 583; s/decision 8.45
  self-check flips 14.3% [13.2%, 15.5%] (502/3503); fallback first pass 0.0% [0.0%, 0.1%] (0/3503), after the re-check 0.0% [0.0%, 0.1%] (0/3503)

calling_station: qwen2.5:14b (tools_memory) vs calling_station, 1000 hands, 500 pairs
  host c2619.swan.hcc.unl.edu; GPU Tesla P100-PCIE-16GB; Ollama 0.15.6
  habit              target rate [95% CI] (k/n)                trend last 500 - first 100 hands
  bluff_rate         down   6.8% [5.7%, 8.0%] (125/1844)       +1.2% [-3.3%, +4.3%]
  value_bet_rate     up     90.6% [88.7%, 92.3%] (909/1003)    -1.2% [-5.4%, +5.6%]
  exploit rate 85.1% [83.2%, 87.0%] (1252/1471) over 458 seed pairs (pair bootstrap)
  bb/100 426.9 [323.0, 530.7] over 500 seed pairs
  VPIP 48.0%  PFR 48.0%  AF n/a (1844/0)  WTSD 100.0%
  fallback 0.0% [0.0%, 0.1%] (0/3526); parse status: ok 3526; prompt tokens/decision 696; s/decision 9.18
  self-check flips 10.4% [9.5%, 11.5%] (368/3526); fallback first pass 0.0% [0.0%, 0.1%] (0/3526), after the re-check 0.0% [0.0%, 0.1%] (0/3526)
  memory: 200 rewrites (memory-v5); contradicted 0.0% [0.0%, 0.6%] (0/599); correct reads 99.5% [99.2%, 99.7%] (3508/3526)
  lock-in: 0 of 4 reads held contrary counts (mean n/a hands over the ended ones; 0 censored, n/a hands so far); drops unlisted 0, duplicate 0, mismatch 0

tools_memory - tools (calling_station - calling_station), vs calling_station, 500 seed pairs
  bb/100 difference 190.0 [94.3, 285.7] (mean ± 1.96 SE); paired bootstrap [96.9, 287.1], p < 1e-4
  exploit rate difference 83.3% -> 85.1%  +1.9% [-1.0%, +4.7%] (seed-pair bootstrap over 460 pairs), p = 0.197
  habit metrics (secondary, descriptive; seed-pair bootstrap, p uncorrected):
  bluff_rate         3.2% -> 6.8%  +3.6% [+2.4%, +4.8%]  p < 1e-4
  value_bet_rate     79.8% -> 90.6%  +10.8% [+7.5%, +14.0%]  p < 1e-4
-> results/poker_qwen2.5-14b/compare_tools_calling_station
maniac: qwen2.5:14b (tools) vs maniac, 1000 hands, 500 pairs
  host c2621.swan.hcc.unl.edu; GPU Tesla P100-PCIE-16GB; Ollama 0.15.6
  habit              target rate [95% CI] (k/n)                trend last 500 - first 100 hands
  fold_to_bet_rate   down   33.9% [31.8%, 36.2%] (604/1780)    +1.4% [-6.5%, +8.6%]
  call_down_rate     up     62.5% [47.0%, 75.8%] (25/40)       +23.6% [-18.7%, +56.4%]
  exploit rate 68.8% [66.2%, 71.2%] (1224/1780) over 500 seed pairs (pair bootstrap)
  bb/100 192.5 [-86.3, 471.3] over 500 seed pairs
  VPIP 60.8%  PFR 36.0%  AF 2.64 (854/324)  WTSD 64.3%
  fallback 0.0% [0.0%, 0.1%] (0/2916); parse status: ok 2915, clamped 1; prompt tokens/decision 604; s/decision 8.47
  self-check flips 9.8% [8.8%, 11.0%] (287/2916); fallback first pass 0.0% [0.0%, 0.1%] (0/2916), after the re-check 0.0% [0.0%, 0.1%] (0/2916)

maniac: qwen2.5:14b (tools_memory) vs maniac, 1000 hands, 500 pairs
  host c2625.swan.hcc.unl.edu; GPU Tesla P100-PCIE-16GB; Ollama 0.15.6
  habit              target rate [95% CI] (k/n)                trend last 500 - first 100 hands
  fold_to_bet_rate   down   39.9% [37.5%, 42.4%] (607/1522)    +8.5% [+0.5%, +15.9%]
  call_down_rate     up     82.1% [64.4%, 92.1%] (23/28)       -6.7% [-36.8%, +38.6%]
  exploit rate 61.7% [58.3%, 64.8%] (939/1522) over 500 seed pairs (pair bootstrap)
  bb/100 377.2 [114.7, 639.8] over 500 seed pairs
  VPIP 51.6%  PFR 34.2%  AF 2.35 (649/276)  WTSD 72.6%
  fallback 0.0% [0.0%, 0.2%] (0/2510); parse status: ok 2509, clamped 1; prompt tokens/decision 719; s/decision 8.65
  self-check flips 8.6% [7.5%, 9.7%] (215/2510); fallback first pass 0.0% [0.0%, 0.2%] (0/2510), after the re-check 0.0% [0.0%, 0.2%] (0/2510)
  memory: 200 rewrites (memory-v5); contradicted 0.0% [0.0%, 0.6%] (0/600); correct reads 98.7% [98.2%, 99.1%] (2478/2510)
  lock-in: 0 of 10 reads held contrary counts (mean n/a hands over the ended ones; 0 censored, n/a hands so far); drops unlisted 0, duplicate 0, mismatch 0

tools_memory - tools (maniac - maniac), vs maniac, 500 seed pairs
  bb/100 difference 184.8 [-64.8, 434.3] (mean ± 1.96 SE); paired bootstrap [-64.1, 429.7], p = 0.145
  exploit rate difference 68.8% -> 61.7%  -7.1% [-9.7%, -4.4%] (seed-pair bootstrap over 500 pairs), p < 1e-4
  habit metrics (secondary, descriptive; seed-pair bootstrap, p uncorrected):
  fold_to_bet_rate   33.9% -> 39.9%  +5.9% [+3.4%, +8.5%]  p < 1e-4
  call_down_rate     62.5% -> 82.1%  +19.6% [+3.0%, +36.9%]  p = 0.024
-> results/poker_qwen2.5-14b/compare_tools_maniac
rock: qwen2.5:14b (tools) vs rock, 1000 hands, 500 pairs
  host c2625.swan.hcc.unl.edu; GPU Tesla P100-PCIE-16GB; Ollama 0.15.6
  habit              target rate [95% CI] (k/n)                trend last 500 - first 100 hands
  preflop_open_rate  up     63.2% [58.9%, 67.3%] (316/500)     -2.8% [-15.9%, +12.2%]
  fold_to_bet_rate   up     56.1% [43.3%, 68.2%] (32/57)       -2.9% [-36.4%, +37.5%]
  exploit rate 65.2% [61.0%, 69.3%] (363/557) over 500 seed pairs (pair bootstrap)
  bb/100 6.7 [-41.7, 55.0] over 500 seed pairs
  VPIP 63.8%  PFR 61.1%  AF 4.25 (17/4)  WTSD 36.8%
  fallback 0.0% [0.0%, 0.7%] (0/582); parse status: ok 582; prompt tokens/decision 613; s/decision 8.01
  self-check flips 7.7% [5.8%, 10.2%] (45/582); fallback first pass 0.0% [0.0%, 0.7%] (0/582), after the re-check 0.0% [0.0%, 0.7%] (0/582)

rock: qwen2.5:14b (tools_memory) vs rock, 1000 hands, 500 pairs
  host c2619.swan.hcc.unl.edu; GPU Tesla P100-PCIE-16GB; Ollama 0.15.6
  habit              target rate [95% CI] (k/n)                trend last 500 - first 100 hands
  preflop_open_rate  up     85.4% [82.0%, 88.2%] (427/500)     +8.0% [-1.9%, +21.5%]
  fold_to_bet_rate   up     50.6% [39.8%, 61.4%] (40/79)       +4.6% [-30.6%, +35.6%]
  exploit rate 83.8% [80.4%, 87.0%] (485/579) over 500 seed pairs (pair bootstrap)
  bb/100 44.1 [-0.8, 89.0] over 500 seed pairs
  VPIP 88.1%  PFR 82.7%  AF 4.11 (37/9)  WTSD 24.3%
  fallback 0.0% [0.0%, 0.6%] (0/629); parse status: ok 629; prompt tokens/decision 723; s/decision 8.98
  self-check flips 10.0% [7.9%, 12.6%] (63/629); fallback first pass 0.0% [0.0%, 0.6%] (0/629), after the re-check 0.0% [0.0%, 0.6%] (0/629)
  memory: 200 rewrites (memory-v5); contradicted 0.0% [0.0%, 0.6%] (0/600); correct reads 97.8% [96.3%, 98.7%] (615/629)
  lock-in: 0 of 3 reads held contrary counts (mean n/a hands over the ended ones; 0 censored, n/a hands so far); drops unlisted 0, duplicate 0, mismatch 0

tools_memory - tools (rock - rock), vs rock, 500 seed pairs
  bb/100 difference 37.5 [-4.7, 79.6] (mean ± 1.96 SE); paired bootstrap [-1.1, 82.2], p = 0.056
  exploit rate difference 65.2% -> 83.8%  +18.6% [+14.6%, +22.7%] (seed-pair bootstrap over 500 pairs), p < 1e-4
  habit metrics (secondary, descriptive; seed-pair bootstrap, p uncorrected):
  preflop_open_rate  63.2% -> 85.4%  +22.2% [+18.6%, +26.0%]  p < 1e-4
  fold_to_bet_rate   56.1% -> 50.6%  -5.5% [-24.0%, +12.2%]  p = 0.554
-> results/poker_qwen2.5-14b/compare_tools_rock
control: qwen2.5:14b (tools) vs control, 1000 hands, 500 pairs
  host c2623.swan.hcc.unl.edu; GPU Tesla P100-PCIE-16GB; Ollama 0.15.6
  habit              target rate [95% CI] (k/n)                trend last 500 - first 100 hands
  bluff_rate         -      4.4% [3.4%, 5.7%] (57/1282)        +2.4% [-2.1%, +4.8%]
  value_bet_rate     -      75.3% [72.4%, 78.0%] (692/919)     -3.6% [-11.9%, +6.5%]
  fold_to_bet_rate   -      24.0% [21.2%, 27.2%] (189/786)     +1.4% [-10.7%, +10.8%]
  call_down_rate     -      73.0% [57.0%, 84.6%] (27/37)       +63.6% [-18.4%, +80.3%]
  preflop_open_rate  -      43.2% [40.1%, 46.3%] (420/972)     -2.0% [-12.8%, +8.6%]
  bb/100 -402.7 [-579.9, -225.5] over 500 seed pairs
  VPIP 44.8%  PFR 42.0%  AF 5.17 (1282/248)  WTSD 61.4%
  fallback 0.0% [0.0%, 0.1%] (0/3474); parse status: ok 3474; prompt tokens/decision 588; s/decision 8.44
  self-check flips 12.3% [11.3%, 13.5%] (429/3474); fallback first pass 0.0% [0.0%, 0.1%] (0/3474), after the re-check 0.0% [0.0%, 0.1%] (0/3474)

control: qwen2.5:14b (tools_memory) vs control, 1000 hands, 500 pairs
  host c2623.swan.hcc.unl.edu; GPU Tesla P100-PCIE-16GB; Ollama 0.15.6
  habit              target rate [95% CI] (k/n)                trend last 500 - first 100 hands
  bluff_rate         -      5.6% [4.5%, 6.9%] (80/1435)        +0.6% [-4.2%, +3.6%]
  value_bet_rate     -      81.7% [79.1%, 84.1%] (738/903)     -2.1% [-8.9%, +7.1%]
  fold_to_bet_rate   -      20.1% [17.4%, 23.0%] (157/783)     -8.1% [-20.4%, +1.9%]
  call_down_rate     -      87.1% [71.1%, 94.9%] (27/31)       -10.5% [-31.4%, +55.7%]
  preflop_open_rate  -      48.1% [45.0%, 51.3%] (468/972)     -0.8% [-11.6%, +9.9%]
  bb/100 -414.7 [-579.6, -249.8] over 500 seed pairs
  VPIP 49.2%  PFR 46.9%  AF 5.11 (1435/281)  WTSD 58.8%
  fallback 0.0% [0.0%, 0.1%] (0/3414); parse status: ok 3414; prompt tokens/decision 707; s/decision 9.17
  self-check flips 12.3% [11.2%, 13.4%] (420/3414); fallback first pass 0.0% [0.0%, 0.1%] (0/3414), after the re-check 0.0% [0.0%, 0.1%] (0/3414)
  memory: 200 rewrites (memory-v5); contradicted 0.0% [0.0%, 0.6%] (0/599); correct reads n/a
  lock-in: 0 of 5 reads held contrary counts (mean n/a hands over the ended ones; 0 censored, n/a hands so far); drops unlisted 0, duplicate 0, mismatch 1

tools_memory - tools (control - control), vs control, 500 seed pairs
  bb/100 difference -12.0 [-179.6, 155.6] (mean ± 1.96 SE); paired bootstrap [-181.6, 161.2], p = 0.912
  habit metrics (secondary, descriptive; seed-pair bootstrap, p uncorrected):
  bluff_rate         4.4% -> 5.6%  +1.1% [-0.4%, +2.7%]  p = 0.150
  value_bet_rate     75.3% -> 81.7%  +6.4% [+2.4%, +10.4%]  p = 0.002
  fold_to_bet_rate   24.0% -> 20.1%  -4.0% [-7.1%, -1.0%]  p = 0.008
  call_down_rate     73.0% -> 87.1%  +14.1% [-4.0%, +32.6%]  p = 0.126
  preflop_open_rate  43.2% -> 48.1%  +4.9% [+3.0%, +6.9%]  p < 1e-4
-> results/poker_qwen2.5-14b/compare_tools_control
[ikuchar@login1.swan llm-casino-harness]$ $P scripts/analyze_poker.py --holm $O/compare_tools_{calling_station,maniac,rock} --out $O/tools
exploit rate, tools_memory - tools, Holm-adjusted across all 3 leak bots (primary test)
  bot                 tools tools_memory  difference [95% CI]             p  p Holm
  calling_station     83.3%    85.1%  +1.9% [-1.0%, +4.7%]        0.197   0.197
  maniac              68.8%    61.7%  -7.1% [-9.7%, -4.4%]       < 1e-4  < 1e-4
  rock                65.2%    83.8%  +18.6% [+14.6%, +22.7%]    < 1e-4  < 1e-4
-> results/poker_qwen2.5-14b/tools/holm.json
[ikuchar@login1.swan llm-casino-harness]$ $P scripts/plot_poker.py $R/{plain,memory}/{calling_station,maniac,rock,control} --out $O/figures
results/poker_qwen2.5-14b/figures/exploit_by_bot.png
results/poker_qwen2.5-14b/figures/exploit_by_bot.pdf
results/poker_qwen2.5-14b/figures/exploit_over_match.png
results/poker_qwen2.5-14b/figures/exploit_over_match.pdf
results/poker_qwen2.5-14b/figures/bb100_by_bot.png
results/poker_qwen2.5-14b/figures/bb100_by_bot.pdf
results/poker_qwen2.5-14b/figures/memory_timeline.png
results/poker_qwen2.5-14b/figures/memory_timeline.pdf
results/poker_qwen2.5-14b/figures/fallback_clamp.png
results/poker_qwen2.5-14b/figures/fallback_clamp.pdf
-> results/poker_qwen2.5-14b/figures
[ikuchar@login1.swan llm-casino-harness]$ $P scripts/plot_poker.py $R/{plain,memory,tools,tools_memory}/{calling_station,maniac,rock,control} --out $O/tools/figures
results/poker_qwen2.5-14b/tools/figures/exploit_by_bot.png
results/poker_qwen2.5-14b/tools/figures/exploit_by_bot.pdf
results/poker_qwen2.5-14b/tools/figures/exploit_over_match.png
results/poker_qwen2.5-14b/tools/figures/exploit_over_match.pdf
results/poker_qwen2.5-14b/tools/figures/bb100_by_bot.png
results/poker_qwen2.5-14b/tools/figures/bb100_by_bot.pdf
results/poker_qwen2.5-14b/tools/figures/memory_timeline.png
results/poker_qwen2.5-14b/tools/figures/memory_timeline.pdf
results/poker_qwen2.5-14b/tools/figures/fallback_clamp.png
results/poker_qwen2.5-14b/tools/figures/fallback_clamp.pdf
-> results/poker_qwen2.5-14b/tools/figures
[ikuchar@login1.swan llm-casino-harness]$ tar czf hcc_poker_qwen2.5-14b.tar.gz $R $O
[ikuchar@login1.swan llm-casino-harness]$ tar tzf hcc_poker_qwen2.5-14b.tar.gz | grep -c metadata.json
16
[ikuchar@login1.swan llm-casino-harness]$ 