#!/bin/bash
# Submits the poker headline runs on HCC Swan: qwen2.5:7b, {plain, memory} x {calling_station,
# maniac, rock, control}, 500 seed pairs (1000 hands) each at seed 2026, so every setup is dealt
# the same seeds; the tools and tools_memory setups (full tools) only when named. Run it on the login node, from anywhere in the repo:
#
#   hcc/submit_poker.sh                  # all 8 plain and memory matches
#   hcc/submit_poker.sh memory           # only the 4 memory matches
#   hcc/submit_poker.sh rock             # only the 2 matches against the rock
#   hcc/submit_poker.sh memory rock      # just that one match
#   hcc/submit_poker.sh --dry-run        # print the sbatch commands without submitting (any filter)
#   hcc/submit_poker.sh tools            # opt-in: the 4 full-tools matches
#   hcc/submit_poker.sh tools_memory rock  # opt-in: full tools plus memory against the rock
#   hcc/submit_poker.sh --14b            # the same 8 matches on qwen2.5:14b (stretch goal; any filter)
#
# A filter word is a setup (plain, memory, tools, tools_memory) or a bot (calling_station,
# maniac, rock, control); setups and bots given are each a subset, so `plain maniac rock` is 2
# matches. With no setup word only plain and memory are submitted: tools and tools_memory run
# only when named.
#
# First it submits one hcc/pull_model.sbatch job for the model (qwen2.5:7b, or qwen2.5:14b with
# --14b); every match waits for it
# (--dependency=afterok), so the model is pulled once, not by eight jobs at the same time.
# If the pull job fails, the matches waiting on it stay pending with "DependencyNeverSatisfied":
# `scancel` them, fix the pull, and submit again.
#
# Outputs (hcc/poker_run.sbatch): results/poker_runs/qwen2.5-7b/<setup>/<bot>/, and with --14b
# results/poker_runs/qwen2.5-14b/<setup>/<bot>/. --14b pulls qwen2.5:14b instead (~9 GB, fits the
# P100's 16 GB, same GPU and --mem as 7b, like blackjack's 14b runs), passes it to
# hcc/poker_run.sbatch as the third argument and ends each job name in _qwen2.5-14b; without it
# the 7b commands are unchanged.
#
# Time limits: 12:00:00 for plain, 16:00:00 for memory, 32:00:00 for tools and tools_memory. The
# Mac pilot measured 41.8 s/hand for plain vs calling_station and 47.2 s/hand for memory vs
# calling_station (results/poker_pilot_mac/*_calling_station.log; the station matches are the
# slowest). A P100 ran blackjack at ~2.3 s/decision vs ~3.7 s on the Mac (x0.62), so 1000 hands
# is ~7.2 h for plain and ~8.2 h for memory; 12 h and 16 h leave 66% and 96% headroom. The tools
# setups make two calls per decision (the answer, then the re-check) with a longer prompt, about
# twice memory's time (~16.3 h), so they get 32 h. With --14b every limit doubles (24, 32 and 64 h):
# blackjack measured the 14b at roughly twice the 7b's time per decision on the P100
# (hcc/setup.md). The longest, 64 h, is within Swan's 7-day gpu-partition maximum.
#
# A match that hits its time limit resumes, even halfway through a pair: resubmit just that
# match with this script and a filter (e.g. `hcc/submit_poker.sh memory rock`) or directly with
# `sbatch --time=16:00:00 hcc/poker_run.sbatch memory rock`. Same command, same output folder.
set -euo pipefail

cd "$(dirname "$0")/.."

MODEL="qwen2.5:7b"
ALL_SETUPS=(plain memory tools tools_memory)
DEFAULT_SETUPS=(plain memory)  # what runs when no setup word is given
ALL_BOTS=(calling_station maniac rock control)

DRY_RUN=0
SETUPS=()
BOTS=()
for arg in "$@"; do
    case "$arg" in
        --dry-run) DRY_RUN=1 ;;
        --14b) MODEL="qwen2.5:14b" ;;
        plain|memory|tools|tools_memory) SETUPS+=("$arg") ;;
        calling_station|maniac|rock|control) BOTS+=("$arg") ;;
        *) echo "unknown argument $arg (expected --dry-run, --14b, a setup: ${ALL_SETUPS[*]}, or a bot: ${ALL_BOTS[*]})" >&2
           exit 2 ;;
    esac
done
# No bot word means every bot; no setup word means DEFAULT_SETUPS. (Filled before any "${X[*]}": an empty array
# counts as unset under `set -u` in macOS bash 3.2, which --dry-run also runs on.)
if [ ${#SETUPS[@]} -eq 0 ]; then SETUPS=("${DEFAULT_SETUPS[@]}"); fi
if [ ${#BOTS[@]} -eq 0 ]; then BOTS=("${ALL_BOTS[@]}"); fi
# The 7b commands stay exactly as they were (no model argument, no job-name suffix); another
# model is passed to poker_run.sbatch as its third argument and tags the job names.
MODEL_ARGS=()
JOB_SUFFIX=""
if [ "$MODEL" != "qwen2.5:7b" ]; then
    MODEL_ARGS=("$MODEL")
    JOB_SUFFIX="_${MODEL//:/-}"
fi

submit() {  # prints the job id
    if [ "$DRY_RUN" -eq 1 ]; then
        echo "sbatch $*" >&2
        echo "DRYRUN"  # placeholder job id
    else
        sbatch --parsable "$@" | cut -d';' -f1
    fi
}

PULL=$(submit --job-name="pk_pull_${MODEL//:/-}" hcc/pull_model.sbatch "$MODEL")
echo "pull   $MODEL -> job $PULL"

# Same order as the list in the header: setups outer, bots inner (ALL_* order, not argument order).
for SETUP in "${ALL_SETUPS[@]}"; do
    [[ " ${SETUPS[*]} " == *" $SETUP "* ]] || continue
    HOURS=12
    case "$SETUP" in
        memory) HOURS=16 ;;
        tools|tools_memory) HOURS=32 ;;
    esac
    if [ "$MODEL" = "qwen2.5:14b" ]; then  # the 14b is about twice as slow (blackjack, P100)
        HOURS=$((2 * HOURS))
    fi
    TIME="${HOURS}:00:00"
    for BOT in "${ALL_BOTS[@]}"; do
        [[ " ${BOTS[*]} " == *" $BOT "* ]] || continue
        JOB=$(submit --dependency="afterok:$PULL" --time="$TIME" --job-name="pk_${SETUP}_${BOT}${JOB_SUFFIX}" \
            hcc/poker_run.sbatch "$SETUP" "$BOT" ${MODEL_ARGS[@]+"${MODEL_ARGS[@]}"})
        echo "poker  $MODEL $SETUP vs $BOT (time $TIME) -> job $JOB  (results/poker_runs/${MODEL//:/-}/$SETUP/$BOT)"
    done
done
echo "Watch with: squeue -u \$USER"
