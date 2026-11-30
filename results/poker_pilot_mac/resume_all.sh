#!/bin/bash
cd .
PY=.venv/bin/python
B=results/poker_pilot_mac
echo "resume session HEAD $(git rev-parse HEAD); dirty: $(git status --short | tr '\n' ' ')" >> $B/commit.txt
for spec in "memory calling_station 50" "plain rock 50" "memory rock 50"; do
  set -- $spec
  s=$(date +%s)
  $PY scripts/run_poker.py --bot $2 --pairs $3 --model qwen2.5:7b --seed 2026 --setup $1 --out $B/$1_$2 >> $B/$1_$2.log 2>&1
  rc=$?
  echo "$1_$2 rc=$rc wall=$(( $(date +%s) - s ))s" >> $B/timing.txt
done
echo DONE >> $B/timing.txt
