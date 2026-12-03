#!/bin/bash
cd .
PY=.venv/bin/python
B=results/poker_pilot_mac
git rev-parse HEAD > $B/commit.txt
git status --short >> $B/commit.txt
: > $B/timing.txt
for spec in "plain calling_station 50" "memory calling_station 50" "plain rock 50" "memory rock 50"; do
  set -- $spec
  s=$(date +%s)
  $PY scripts/run_poker.py --bot $2 --pairs $3 --model qwen2.5:7b --seed 2026 --setup $1 --out $B/$1_$2 > $B/$1_$2.log 2>&1
  rc=$?
  echo "$1_$2 rc=$rc wall=$(( $(date +%s) - s ))s" >> $B/timing.txt
done
$PY scripts/analyze_poker.py $B/plain_calling_station $B/memory_calling_station $B/plain_rock $B/memory_rock --out $B/analysis > $B/analysis.log 2>&1
echo "analysis rc=$?" >> $B/timing.txt
$PY scripts/analyze_poker.py --compare $B/plain_calling_station $B/memory_calling_station --out $B/compare_station > $B/compare_station.log 2>&1
echo "compare_station rc=$?" >> $B/timing.txt
$PY scripts/analyze_poker.py --compare $B/plain_rock $B/memory_rock --out $B/compare_rock > $B/compare_rock.log 2>&1
echo "compare_rock rc=$?" >> $B/timing.txt
echo DONE >> $B/timing.txt
