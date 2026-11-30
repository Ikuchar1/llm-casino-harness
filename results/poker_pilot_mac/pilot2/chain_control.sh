#!/bin/bash
B=/Users/ikuchar/.claude/jobs/b736dea0/tmp/poker_pilot2
until grep -q "^memory_maniac rc=" $B/timing.txt; do sleep 20; done
$B/run_one.sh plain control
$B/run_one.sh memory control
echo CHAIN_DONE >> $B/timing.txt
