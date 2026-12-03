#!/bin/bash
# usage: run_one.sh <setup> <bot>  (runs or resumes the match)
cd /Users/ikuchar/Desktop/projects/llm-casino-harness/.claude/worktrees/ablation-phase
PY=/Users/ikuchar/Desktop/projects/llm-casino-harness/.venv/bin/python
B=/Users/ikuchar/.claude/jobs/b736dea0/tmp/poker_pilot2
echo "$1_$2 start HEAD $(git rev-parse HEAD) dirty: $(git status --short | tr '\n' ' ') ollama: $(ollama --version)" >> $B/commit.txt
s=$(date +%s)
$PY scripts/run_poker.py --bot $2 --pairs 50 --model qwen2.5:7b --seed 2026 --setup $1 --out $B/$1_$2 >> $B/$1_$2.log 2>&1
rc=$?
echo "$1_$2 rc=$rc wall=$(( $(date +%s) - s ))s" >> $B/timing.txt
exit $rc
