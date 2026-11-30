# Running the harness on HCC Swan

**SLURM** is the job scheduler on HCC clusters: you don't run heavy work in the shell, you submit a
job script and SLURM runs it on a GPU node when one is free. **sbatch** submits a script, **squeue**
lists your queued and running jobs. `$NRDSTOR` is your large work storage (use it instead of `$HOME`).

## One-time setup

1. In Open OnDemand, open **Clusters > Swan Shell Access**.
2. Go to work storage: `cd $NRDSTOR`
3. Get the code (the branch must be pushed to GitHub first):
   ```bash
   git clone https://github.com/Ikuchar1/llm-casino-harness.git
   cd llm-casino-harness
   git checkout worktree-ablation-phase
   ```
   Alternative: zip the repo locally, upload it with OnDemand **Files**, and `unzip` it in `$NRDSTOR`.
4. Create the Python environment (once):
   ```bash
   module load anaconda
   conda create -p $NRDSTOR/envs/bj python=3.11 -y
   conda activate $NRDSTOR/envs/bj
   pip install -r requirements.txt
   python -m pytest -q   # optional: all tests should pass (no Ollama needed)
   ```

## Run the 20-hand smoke test

From the repo root (`cd $NRDSTOR/llm-casino-harness`):

```bash
sbatch hcc/smoke.sbatch      # prints "Submitted batch job <jobid>"; works with or without the env active
squeue -u $USER              # ST column: PD = waiting for a GPU, R = running; gone = finished
```

When it finishes, read the logs in the repo root:

```bash
less bj_smoke.<jobid>.out        # the job's output
less ollama_serve.<jobid>.log    # the Ollama server's own log, if something went wrong
```

## What success looks like

- `bj_smoke.<jobid>.out` shows `nvidia-smi`, `ollama serve is up`, the model pull, then 20 progress
  lines `hand    1 (1/20) ...` through `hand   20 (20/20) ...`, then `ollama ps` with `100% GPU`.
- `runs/hcc_smoke_seed2026/` has `hands.jsonl` with 20 lines (`wc -l runs/hcc_smoke_seed2026/hands.jsonl`),
  plus `decisions.jsonl` and `metadata.json`. In `metadata.json`, `ollama_url` is
  `http://127.0.0.1:<port>` and the last session's `status` is `completed`.

Rerunning with the same `--out` resumes instead of starting over, so delete
`runs/hcc_smoke_seed2026` before a fresh smoke test.

## GPU type

Both `smoke.sbatch` and `full_run.sbatch` pin `#SBATCH --constraint=gpu_p100` (Tesla P100; the
bit-identical smoke pair ran on one). All final runs must use the same GPU type. Check the feature
names Swan offers with:

```bash
sinfo -p gpu -o "%f" | tr ',' '\n' | sort -u
```

`smoke.sbatch`, `full_run.sbatch`, `smoke_configs.sbatch` and `poker_run.sbatch` also check that the model really
runs on the GPU before any Python starts (`hcc/require_gpu.sh`). They load it with one empty
`/api/generate` call on the job's port and exit 1 with `ERROR: <model> is not fully on the GPU`
unless `ollama ps` shows `100% GPU` for it. A CPU fallback or a partial offload is ~10x slower and
gives different temperature-0 replies, and the GPU name in `metadata.json` would still say P100.
A failed `nvidia-smi` also stops the job. Either way, resubmit the same command: nothing was written.

## Full run

From the repo root:

```bash
sbatch hcc/full_run.sbatch                          # label v3, model qwen2.5:7b, config baseline
sbatch hcc/full_run.sbatch v3b                      # another label (e.g. a rerun), same model
sbatch hcc/full_run.sbatch v3 qwen2.5:7b prob       # an ablation config
sbatch hcc/full_run.sbatch v3 qwen2.5:14b prob      # the same config on the 14b model
```

The arguments are positional: `$1` label (default `v3`), `$2` Ollama model tag (default
`qwen2.5:7b`), `$3` harness config (default `baseline`; one of `baseline`, `prob`, `prob_strat`,
`prob_strat_self`, `strat`, `self`, see `docs/ablation-plan.md`). To pass a config, give the label
and model too.

The job runs the 1000 natural hands, then the 330-cell scenario set, both with seed 2026 and the
chosen config. Outputs:

- `runs/hcc_baseline_<label>[_<config>]_seed2026[_<model>]/` and
  `runs/hcc_scenarios_<label>[_<config>]_seed2026[_<model>]/`. `_<config>` is added for every
  config except `baseline`, and `_<model>` (with `:` replaced by `-`) for every model except
  `qwen2.5:7b`. The defaults therefore give exactly `runs/hcc_baseline_v3_seed2026/` and
  `runs/hcc_scenarios_v3_seed2026/` (the existing 7b baseline); `v3 qwen2.5:7b prob` gives
  `runs/hcc_baseline_v3_prob_seed2026/`.
- `bj_full.<jobid>.out` (progress lines) and `ollama_serve.<jobid>.log` in the repo root

**After a timeout** (8 hour limit), resubmit the exact same command. Both scripts resume from the
existing `--out` folder: finished hands are skipped and new ones appended, so a finished baseline
plays 0 hands and the job moves on to the scenarios. Check the last session's `status` in each
`metadata.json` (`completed` when done). Use a new label to start from scratch instead.

## All ablation runs at once (`hcc/submit_all.sh`)

`hcc/submit_all.sh` submits every remaining final run: the 7b baseline already exists, so that is
5 configs on `qwen2.5:7b` (`prob`, `prob_strat`, `prob_strat_self`, `strat`, `self`) and all 6 on
`qwen2.5:14b`, 11 jobs. Run it on the login node from the repo root, after `git pull`:

```bash
cd $NRDSTOR/llm-casino-harness
git pull
hcc/submit_all.sh --smoke --dry-run   # print the sbatch commands only
hcc/submit_all.sh --smoke             # smoke first: every config on both models
squeue -u $USER
```

It first submits one `hcc/pull_model.sbatch` job per model. That job pulls the model into
`$NRDSTOR/OLLAMA_MODELS` only if `ollama show <model>` doesn't find it (`qwen2.5:14b` is ~9 GB at
q4 and fits a P100's 16 GB), so six jobs never download it at the same time. Every other job waits
for its model's pull job (`--dependency=afterok`). The run jobs also pull only if missing now,
because an unconditional pull can fetch new weights behind the same tag (a changed digest stops
a resume). If a pull job fails, the jobs waiting on it stay pending with `DependencyNeverSatisfied`:
`scancel` them, fix the pull, and submit again.
A pull that reaches 100% then fails with `rename .../blobs/sha256-...-partial ...: no such file or
directory` means another job's `ollama serve` pruned the in-progress download at startup; the scripts
now export `OLLAMA_NOPRUNE=1` to prevent this, so just resubmit the pull.

**Smoke** (`--smoke`): one `hcc/smoke_configs.sbatch` job per model (1.5 h limit) that runs every
config for 20 natural hands and the first 10 scenarios, seed 2026, into
`runs/hcc_cfgsmoke_<config>_<model>/` and `runs/hcc_cfgsmoke_scenarios_<config>_<model>/` (`:` in the
model becomes `-`, e.g. `runs/hcc_cfgsmoke_self_qwen2.5-14b/`). Check each one:

```bash
less bj_smoke_cfg.<jobid>.out
wc -l runs/hcc_cfgsmoke_*/hands.jsonl          # 20 per natural folder, 10 per scenario folder
grep -c '"invalid": true' runs/hcc_cfgsmoke_*/decisions.jsonl
```

Delete `runs/hcc_cfgsmoke_*` before another smoke (re-using a folder resumes it).

**Full runs**, once the smoke looks right:

```bash
hcc/submit_all.sh --dry-run     # check the 11 commands
hcc/submit_all.sh               # label v3; `hcc/submit_all.sh v3b` for a fresh label
```

It prints one job id per run. The outputs are the `full_run.sbatch` folders, e.g.
`runs/hcc_baseline_v3_prob_seed2026/` (7b) and `runs/hcc_baseline_v3_self_seed2026_qwen2.5-14b/`.

Time limits: 8 h for every job except the two 14b self-evaluation configs (`self`,
`prob_strat_self`), which get 16 h. The 7b baseline took ~1.1 h for 1000 hands on a P100
(~2.3 s/decision); the 14b is roughly twice as slow, and self-evaluation makes a second model call
per decision, so those two can approach 8 h. A longer limit can wait longer in the queue.

**After a timeout**, resubmit just that run with the same arguments; it resumes from its folders:

```bash
sbatch --time=16:00:00 hcc/full_run.sbatch v3 qwen2.5:14b self
```

## After the runs: analysis and copy-back

**Analysis**, once all 11 jobs are done (every `metadata.json` ends with `completed`). From the
repo root, this reads the 22 folders of the 11 jobs plus the existing 7b baseline pair, which every
7b config is compared with:

```bash
cd $NRDSTOR/llm-casino-harness
$NRDSTOR/envs/bj/bin/python scripts/ablation_report.py \
    runs/hcc_baseline_v3_seed2026 runs/hcc_scenarios_v3_seed2026 \
    runs/hcc_baseline_v3_prob_seed2026 runs/hcc_scenarios_v3_prob_seed2026 \
    runs/hcc_baseline_v3_prob_strat_seed2026 runs/hcc_scenarios_v3_prob_strat_seed2026 \
    runs/hcc_baseline_v3_prob_strat_self_seed2026 runs/hcc_scenarios_v3_prob_strat_self_seed2026 \
    runs/hcc_baseline_v3_strat_seed2026 runs/hcc_scenarios_v3_strat_seed2026 \
    runs/hcc_baseline_v3_self_seed2026 runs/hcc_scenarios_v3_self_seed2026 \
    runs/hcc_baseline_v3_seed2026_qwen2.5-14b runs/hcc_scenarios_v3_seed2026_qwen2.5-14b \
    runs/hcc_baseline_v3_prob_seed2026_qwen2.5-14b runs/hcc_scenarios_v3_prob_seed2026_qwen2.5-14b \
    runs/hcc_baseline_v3_prob_strat_seed2026_qwen2.5-14b runs/hcc_scenarios_v3_prob_strat_seed2026_qwen2.5-14b \
    runs/hcc_baseline_v3_prob_strat_self_seed2026_qwen2.5-14b runs/hcc_scenarios_v3_prob_strat_self_seed2026_qwen2.5-14b \
    runs/hcc_baseline_v3_strat_seed2026_qwen2.5-14b runs/hcc_scenarios_v3_strat_seed2026_qwen2.5-14b \
    runs/hcc_baseline_v3_self_seed2026_qwen2.5-14b runs/hcc_scenarios_v3_self_seed2026_qwen2.5-14b \
    --out results/blackjack
```

It prints the run count, any `missing:` runs and any `note:` lines, then writes to
`results/blackjack/`: `summary.md` (method, runs, tables, chart links), `report.json` (every
number), `tables/ablation_qwen2.5-7b.tex/.md`, `tables/ablation_qwen2.5-14b.tex/.md`,
`tables/coverage.tex/.md`, `tables/self_eval_flips.tex/.md`, and `charts/*.png` (300 dpi) plus
`charts/*.pdf`. Read the **Notes** section of `results/blackjack/summary.md` before using any
number: a config whose stack (model digest, prompt or parser version, Ollama version or options,
GPUs) differs from its baseline's is skipped quietly. Its table row keeps its accuracy but shows
`---` for the difference, p and EV columns, exactly like the baseline row, and the only record of
why is that note (also printed as a `note:` line).

**Copy-back.** On HCC, pack the 24 blackjack run folders into one file in the repo root (the poker
matches have their own copy-back, at the end of the poker section):

```bash
cd $NRDSTOR/llm-casino-harness
tar czf hcc_results_v3.tar.gz \
    runs/hcc_baseline_v3_seed2026 runs/hcc_scenarios_v3_seed2026 \
    runs/hcc_baseline_v3_prob_seed2026 runs/hcc_scenarios_v3_prob_seed2026 \
    runs/hcc_baseline_v3_prob_strat_seed2026 runs/hcc_scenarios_v3_prob_strat_seed2026 \
    runs/hcc_baseline_v3_prob_strat_self_seed2026 runs/hcc_scenarios_v3_prob_strat_self_seed2026 \
    runs/hcc_baseline_v3_strat_seed2026 runs/hcc_scenarios_v3_strat_seed2026 \
    runs/hcc_baseline_v3_self_seed2026 runs/hcc_scenarios_v3_self_seed2026 \
    runs/hcc_baseline_v3_seed2026_qwen2.5-14b runs/hcc_scenarios_v3_seed2026_qwen2.5-14b \
    runs/hcc_baseline_v3_prob_seed2026_qwen2.5-14b runs/hcc_scenarios_v3_prob_seed2026_qwen2.5-14b \
    runs/hcc_baseline_v3_prob_strat_seed2026_qwen2.5-14b runs/hcc_scenarios_v3_prob_strat_seed2026_qwen2.5-14b \
    runs/hcc_baseline_v3_prob_strat_self_seed2026_qwen2.5-14b runs/hcc_scenarios_v3_prob_strat_self_seed2026_qwen2.5-14b \
    runs/hcc_baseline_v3_strat_seed2026_qwen2.5-14b runs/hcc_scenarios_v3_strat_seed2026_qwen2.5-14b \
    runs/hcc_baseline_v3_self_seed2026_qwen2.5-14b runs/hcc_scenarios_v3_self_seed2026_qwen2.5-14b
tar tzf hcc_results_v3.tar.gz | grep -c metadata.json   # 24
echo "scp $USER@swan.unl.edu:$PWD/hcc_results_v3.tar.gz ~/Desktop/projects/llm-casino-harness/.claude/worktrees/ablation-phase/"
```

`$NRDSTOR`, `$USER` and `$PWD` only exist on HCC, so the last line prints the copy command with
your HCC username and the full work-storage path filled in. Paste that printed line into a Mac
terminal (it asks for your HCC password and Duo). It copies into the Mac worktree that holds this
branch, `~/Desktop/projects/llm-casino-harness/.claude/worktrees/ablation-phase`, not the main checkout
`~/Desktop/projects/llm-casino-harness`: that one is on `main`, which has no
`scripts/ablation_report.py`, `headline.py` or `analyze_poker.py` (merging the branch into `main`
first works too). The worktree has no `.venv` of its own, so the Mac steps call the main
checkout's `~/Desktop/projects/llm-casino-harness/.venv/bin/python`. Unpack in the worktree; the
archive holds `runs/...` paths, so they land where the analysis scripts look:

```bash
cd ~/Desktop/projects/llm-casino-harness/.claude/worktrees/ablation-phase
tar xzf hcc_results_v3.tar.gz
```

## Poker headline runs (`hcc/submit_poker.sh`)

Eight matches, one SLURM job each: `qwen2.5:7b`, setups `plain` and `memory` against the bots
`calling_station`, `maniac`, `rock` and `control`, 500 seed pairs (1000 hands) each at seed 2026,
so both setups are dealt the same seeds. Each job is `hcc/poker_run.sbatch <setup> <bot>`, which
calls `scripts/run_poker.py --model qwen2.5:7b --bot <bot> --pairs 500 --seed 2026 --setup <setup>`
with `--out results/poker_runs/qwen2.5-7b/<setup>/<bot>`. Logs: `poker_run.<jobid>.out` and
`ollama_serve.<jobid>.log` in the repo root. Like `submit_all.sh`, it first submits one
`hcc/pull_model.sbatch` job and every match waits for it.

On the login node:

```bash
cd $NRDSTOR/llm-casino-harness
git pull
$NRDSTOR/envs/bj/bin/python -m pip install -r requirements.txt   # adds pokerkit==0.7.8 to the bj env
$NRDSTOR/envs/bj/bin/python -c "import pokerkit; print(pokerkit.__name__, 'ok')"
hcc/submit_poker.sh --dry-run    # print the 9 sbatch commands (1 pull + 8 matches) only
hcc/submit_poker.sh              # submit them
squeue -u $USER
tail -n 3 poker_run.*.out        # latest progress line of each match (hands done, bb/100, ETA)
```

`hcc/poker_run.sbatch` checks `import pokerkit` before loading the model and stops with the pip
command above if the env lacks it. A filter limits what is submitted: a setup (`plain`, `memory`), a
bot, or both, e.g. `hcc/submit_poker.sh memory`, `hcc/submit_poker.sh rock`,
`hcc/submit_poker.sh memory rock`.

**Full tools (opt-in).** The setups `tools` (equity and pot odds, the preflop chart, and a generic
re-check after every answer) and `tools_memory` (the same plus memory) are never in the default
submit; name them to run them, on the same bots and seeds:

```bash
hcc/submit_poker.sh --dry-run tools tools_memory   # 1 pull + 8 matches
hcc/submit_poker.sh tools                          # the 4 full-tools matches
hcc/submit_poker.sh tools_memory rock              # one match
```

Time limits: 12 h for `plain`, 16 h for `memory`, 32 h for `tools` and `tools_memory`. The Mac
pilot measured 41.8 s/hand for plain vs calling_station and 47.2 s/hand for memory vs
calling_station (`results/poker_pilot_mac/*_calling_station.log`; the station matches are the
slowest). Blackjack ran ~2.3 s/decision on the P100 against ~3.7 s on the Mac (x0.62), so 1000
hands is ~7.2 h for plain and ~8.2 h for memory on the P100; 12 h and 16 h leave 66% and 96%
headroom. The tools setups make two calls per decision (the answer and the re-check) with a longer
prompt, about twice memory's time (~16.3 h), hence 32 h.

**After a timeout**, resubmit just that match with the same command; `run_poker.py` resumes from
its folder, even halfway through a seed pair (a finished match plays 0 hands):

```bash
hcc/submit_poker.sh memory rock
# or, without the pull job:
sbatch --time=16:00:00 hcc/poker_run.sbatch memory rock
```

A match is done when its `hands.jsonl` has 1000 lines and the last session's `status` in
`metadata.json` is `completed`:

```bash
wc -l results/poker_runs/qwen2.5-7b/*/*/hands.jsonl
```

**Analysis**, once all eight are done (from the repo root):

```bash
$NRDSTOR/envs/bj/bin/python scripts/analyze_poker.py \
    results/poker_runs/qwen2.5-7b/plain/calling_station results/poker_runs/qwen2.5-7b/plain/maniac \
    results/poker_runs/qwen2.5-7b/plain/rock results/poker_runs/qwen2.5-7b/plain/control \
    results/poker_runs/qwen2.5-7b/memory/calling_station results/poker_runs/qwen2.5-7b/memory/maniac \
    results/poker_runs/qwen2.5-7b/memory/rock results/poker_runs/qwen2.5-7b/memory/control \
    --out results/poker
$NRDSTOR/envs/bj/bin/python scripts/analyze_poker.py --compare results/poker_runs/qwen2.5-7b/plain/calling_station results/poker_runs/qwen2.5-7b/memory/calling_station --out results/poker/compare_calling_station
$NRDSTOR/envs/bj/bin/python scripts/analyze_poker.py --compare results/poker_runs/qwen2.5-7b/plain/maniac results/poker_runs/qwen2.5-7b/memory/maniac --out results/poker/compare_maniac
$NRDSTOR/envs/bj/bin/python scripts/analyze_poker.py --compare results/poker_runs/qwen2.5-7b/plain/rock results/poker_runs/qwen2.5-7b/memory/rock --out results/poker/compare_rock
$NRDSTOR/envs/bj/bin/python scripts/analyze_poker.py --compare results/poker_runs/qwen2.5-7b/plain/control results/poker_runs/qwen2.5-7b/memory/control --out results/poker/compare_control
$NRDSTOR/envs/bj/bin/python scripts/analyze_poker.py --holm results/poker/compare_calling_station results/poker/compare_maniac results/poker/compare_rock --out results/poker
# the opt-in tools and tools_memory matches, once those eight are done:
$NRDSTOR/envs/bj/bin/python scripts/analyze_poker.py \
    results/poker_runs/qwen2.5-7b/tools/calling_station results/poker_runs/qwen2.5-7b/tools/maniac \
    results/poker_runs/qwen2.5-7b/tools/rock results/poker_runs/qwen2.5-7b/tools/control \
    results/poker_runs/qwen2.5-7b/tools_memory/calling_station results/poker_runs/qwen2.5-7b/tools_memory/maniac \
    results/poker_runs/qwen2.5-7b/tools_memory/rock results/poker_runs/qwen2.5-7b/tools_memory/control \
    --out results/poker/tools
$NRDSTOR/envs/bj/bin/python scripts/analyze_poker.py --compare results/poker_runs/qwen2.5-7b/tools/calling_station results/poker_runs/qwen2.5-7b/tools_memory/calling_station --out results/poker/compare_tools_calling_station
$NRDSTOR/envs/bj/bin/python scripts/analyze_poker.py --compare results/poker_runs/qwen2.5-7b/tools/maniac results/poker_runs/qwen2.5-7b/tools_memory/maniac --out results/poker/compare_tools_maniac
$NRDSTOR/envs/bj/bin/python scripts/analyze_poker.py --compare results/poker_runs/qwen2.5-7b/tools/rock results/poker_runs/qwen2.5-7b/tools_memory/rock --out results/poker/compare_tools_rock
$NRDSTOR/envs/bj/bin/python scripts/analyze_poker.py --compare results/poker_runs/qwen2.5-7b/tools/control results/poker_runs/qwen2.5-7b/tools_memory/control --out results/poker/compare_tools_control
$NRDSTOR/envs/bj/bin/python scripts/analyze_poker.py --holm results/poker/compare_tools_calling_station results/poker/compare_tools_maniac results/poker/compare_tools_rock --out results/poker/tools
```

The first writes `results/poker/summary.json` and `summary.csv` for all eight plain and memory
matches, and the tools one writes the same files to `results/poker/tools/`. Each `--compare`
gets its own folder because it writes `comparison.json` (memory minus no memory on the same seed pairs)
and would otherwise overwrite the previous bot's. The control's `--compare` has no exploit rate (the
control has no habit to exploit), only the habit differences. Each `--holm` Holm-adjusts the
exploit rate p-values of one family's three leak-bot compares and writes `holm.json` next to that
family's summary (`results/poker/holm.json`, `results/poker/tools/holm.json`); it leaves out the
control because it exits 2 on the control or on the same bot twice.

**Poker figures**, from the same eight run folders (from the repo root):

```bash
$NRDSTOR/envs/bj/bin/python scripts/plot_poker.py \
    results/poker_runs/qwen2.5-7b/plain/calling_station results/poker_runs/qwen2.5-7b/plain/maniac \
    results/poker_runs/qwen2.5-7b/plain/rock results/poker_runs/qwen2.5-7b/plain/control \
    results/poker_runs/qwen2.5-7b/memory/calling_station results/poker_runs/qwen2.5-7b/memory/maniac \
    results/poker_runs/qwen2.5-7b/memory/rock results/poker_runs/qwen2.5-7b/memory/control \
    --out results/poker/figures
# the opt-in tools and tools_memory matches, once those eight are done (all four setups):
$NRDSTOR/envs/bj/bin/python scripts/plot_poker.py \
    results/poker_runs/qwen2.5-7b/plain/calling_station results/poker_runs/qwen2.5-7b/plain/maniac \
    results/poker_runs/qwen2.5-7b/plain/rock results/poker_runs/qwen2.5-7b/plain/control \
    results/poker_runs/qwen2.5-7b/memory/calling_station results/poker_runs/qwen2.5-7b/memory/maniac \
    results/poker_runs/qwen2.5-7b/memory/rock results/poker_runs/qwen2.5-7b/memory/control \
    results/poker_runs/qwen2.5-7b/tools/calling_station results/poker_runs/qwen2.5-7b/tools/maniac \
    results/poker_runs/qwen2.5-7b/tools/rock results/poker_runs/qwen2.5-7b/tools/control \
    results/poker_runs/qwen2.5-7b/tools_memory/calling_station results/poker_runs/qwen2.5-7b/tools_memory/maniac \
    results/poker_runs/qwen2.5-7b/tools_memory/rock results/poker_runs/qwen2.5-7b/tools_memory/control \
    --out results/poker/tools/figures
```

It writes `exploit_by_bot`, `exploit_over_match`, `bb100_by_bot`, `memory_timeline` and
`fallback_clamp` as `.png` (300 dpi) and `.pdf` to `results/poker/figures/`. The second draws all
four setups side by side into `results/poker/tools/figures/`, so the plain and memory figures stay
as they are (`plot_poker.py` takes one run per setup and bot).

**qwen2.5:14b (stretch goal, `--14b`).** The same matches on `qwen2.5:14b`, mirroring blackjack's
14b runs: `--14b` submits one `hcc/pull_model.sbatch qwen2.5:14b` job (~9 GB at q4, fits the P100's
16 GB) that every match waits for, and passes the model to `hcc/poker_run.sbatch` as a third
argument, which calls `run_poker.py --model qwen2.5:14b` with
`--out results/poker_runs/qwen2.5-14b/<setup>/<bot>`. Same GPU (P100), `--mem=16G` and seeds as the
7b; job names end in `_qwen2.5-14b`. Without `--14b` every command is the 7b one above, unchanged.
Time limits double: 24 h for `plain`, 32 h for `memory`, 64 h for `tools` and `tools_memory`.
Assumption: the only 7b-to-14b ratio on record is blackjack's "roughly twice as slow" per decision
on the P100 (above), so poker is assumed to scale the same way. Swan's `gpu` partition allows 7 days
(source: https://hcc.unl.edu/docs/submitting_jobs/partitions/swan_available_partitions.html), so
the longest limit, 64 h, fits.

```bash
hcc/submit_poker.sh --dry-run --14b                     # 1 pull + the 8 plain and memory matches
hcc/submit_poker.sh --14b                               # submit them
hcc/submit_poker.sh --dry-run --14b tools tools_memory  # 1 pull + the 8 tools matches
hcc/submit_poker.sh --14b tools tools_memory            # submit them
hcc/submit_poker.sh --14b memory rock                   # resubmit one match after a timeout
sbatch --time=32:00:00 hcc/poker_run.sbatch memory rock qwen2.5:14b   # same, without the pull job
wc -l results/poker_runs/qwen2.5-14b/*/*/hands.jsonl
```

Analysis, once the 14b matches are done:

```bash
$NRDSTOR/envs/bj/bin/python scripts/analyze_poker.py \
    results/poker_runs/qwen2.5-14b/plain/calling_station results/poker_runs/qwen2.5-14b/plain/maniac \
    results/poker_runs/qwen2.5-14b/plain/rock results/poker_runs/qwen2.5-14b/plain/control \
    results/poker_runs/qwen2.5-14b/memory/calling_station results/poker_runs/qwen2.5-14b/memory/maniac \
    results/poker_runs/qwen2.5-14b/memory/rock results/poker_runs/qwen2.5-14b/memory/control \
    --out results/poker_qwen2.5-14b
$NRDSTOR/envs/bj/bin/python scripts/analyze_poker.py --compare results/poker_runs/qwen2.5-14b/plain/calling_station results/poker_runs/qwen2.5-14b/memory/calling_station --out results/poker_qwen2.5-14b/compare_calling_station
$NRDSTOR/envs/bj/bin/python scripts/analyze_poker.py --compare results/poker_runs/qwen2.5-14b/plain/maniac results/poker_runs/qwen2.5-14b/memory/maniac --out results/poker_qwen2.5-14b/compare_maniac
$NRDSTOR/envs/bj/bin/python scripts/analyze_poker.py --compare results/poker_runs/qwen2.5-14b/plain/rock results/poker_runs/qwen2.5-14b/memory/rock --out results/poker_qwen2.5-14b/compare_rock
$NRDSTOR/envs/bj/bin/python scripts/analyze_poker.py --compare results/poker_runs/qwen2.5-14b/plain/control results/poker_runs/qwen2.5-14b/memory/control --out results/poker_qwen2.5-14b/compare_control
$NRDSTOR/envs/bj/bin/python scripts/analyze_poker.py --holm results/poker_qwen2.5-14b/compare_calling_station results/poker_qwen2.5-14b/compare_maniac results/poker_qwen2.5-14b/compare_rock --out results/poker_qwen2.5-14b
$NRDSTOR/envs/bj/bin/python scripts/analyze_poker.py \
    results/poker_runs/qwen2.5-14b/tools/calling_station results/poker_runs/qwen2.5-14b/tools/maniac \
    results/poker_runs/qwen2.5-14b/tools/rock results/poker_runs/qwen2.5-14b/tools/control \
    results/poker_runs/qwen2.5-14b/tools_memory/calling_station results/poker_runs/qwen2.5-14b/tools_memory/maniac \
    results/poker_runs/qwen2.5-14b/tools_memory/rock results/poker_runs/qwen2.5-14b/tools_memory/control \
    --out results/poker_qwen2.5-14b/tools
$NRDSTOR/envs/bj/bin/python scripts/analyze_poker.py --compare results/poker_runs/qwen2.5-14b/tools/calling_station results/poker_runs/qwen2.5-14b/tools_memory/calling_station --out results/poker_qwen2.5-14b/compare_tools_calling_station
$NRDSTOR/envs/bj/bin/python scripts/analyze_poker.py --compare results/poker_runs/qwen2.5-14b/tools/maniac results/poker_runs/qwen2.5-14b/tools_memory/maniac --out results/poker_qwen2.5-14b/compare_tools_maniac
$NRDSTOR/envs/bj/bin/python scripts/analyze_poker.py --compare results/poker_runs/qwen2.5-14b/tools/rock results/poker_runs/qwen2.5-14b/tools_memory/rock --out results/poker_qwen2.5-14b/compare_tools_rock
$NRDSTOR/envs/bj/bin/python scripts/analyze_poker.py --compare results/poker_runs/qwen2.5-14b/tools/control results/poker_runs/qwen2.5-14b/tools_memory/control --out results/poker_qwen2.5-14b/compare_tools_control
$NRDSTOR/envs/bj/bin/python scripts/analyze_poker.py --holm results/poker_qwen2.5-14b/compare_tools_calling_station results/poker_qwen2.5-14b/compare_tools_maniac results/poker_qwen2.5-14b/compare_tools_rock --out results/poker_qwen2.5-14b/tools
```

The 14b summaries go to `results/poker_qwen2.5-14b/` (plain and memory) and
`results/poker_qwen2.5-14b/tools/` (tools and tools_memory), so they never overwrite the 7b
`results/poker/`. Each `--compare` is memory minus no memory on the same seed pairs, and the two
`holm.json` files land in `results/poker_qwen2.5-14b/` and `results/poker_qwen2.5-14b/tools/`.

Figures for the 14b, the same two commands with the 14b folders:

```bash
$NRDSTOR/envs/bj/bin/python scripts/plot_poker.py \
    results/poker_runs/qwen2.5-14b/plain/calling_station results/poker_runs/qwen2.5-14b/plain/maniac \
    results/poker_runs/qwen2.5-14b/plain/rock results/poker_runs/qwen2.5-14b/plain/control \
    results/poker_runs/qwen2.5-14b/memory/calling_station results/poker_runs/qwen2.5-14b/memory/maniac \
    results/poker_runs/qwen2.5-14b/memory/rock results/poker_runs/qwen2.5-14b/memory/control \
    --out results/poker_qwen2.5-14b/figures
$NRDSTOR/envs/bj/bin/python scripts/plot_poker.py \
    results/poker_runs/qwen2.5-14b/plain/calling_station results/poker_runs/qwen2.5-14b/plain/maniac \
    results/poker_runs/qwen2.5-14b/plain/rock results/poker_runs/qwen2.5-14b/plain/control \
    results/poker_runs/qwen2.5-14b/memory/calling_station results/poker_runs/qwen2.5-14b/memory/maniac \
    results/poker_runs/qwen2.5-14b/memory/rock results/poker_runs/qwen2.5-14b/memory/control \
    results/poker_runs/qwen2.5-14b/tools/calling_station results/poker_runs/qwen2.5-14b/tools/maniac \
    results/poker_runs/qwen2.5-14b/tools/rock results/poker_runs/qwen2.5-14b/tools/control \
    results/poker_runs/qwen2.5-14b/tools_memory/calling_station results/poker_runs/qwen2.5-14b/tools_memory/maniac \
    results/poker_runs/qwen2.5-14b/tools_memory/rock results/poker_runs/qwen2.5-14b/tools_memory/control \
    --out results/poker_qwen2.5-14b/tools/figures
```

**Poker copy-back.** Once the poker analysis has run on HCC, pack the 7b matches with their
analysis (summaries, compares, `holm.json`, figures) into one file in the repo root:

```bash
cd $NRDSTOR/llm-casino-harness
tar czf hcc_poker_qwen2.5-7b.tar.gz results/poker_runs/qwen2.5-7b results/poker
tar tzf hcc_poker_qwen2.5-7b.tar.gz | grep -c metadata.json   # 8 matches, or 16 with the tools ones
echo "scp $USER@swan.unl.edu:$PWD/hcc_poker_qwen2.5-7b.tar.gz ~/Desktop/projects/llm-casino-harness/.claude/worktrees/ablation-phase/"
```

and, if the 14b ran, the 14b ones:

```bash
cd $NRDSTOR/llm-casino-harness
tar czf hcc_poker_qwen2.5-14b.tar.gz results/poker_runs/qwen2.5-14b results/poker_qwen2.5-14b
tar tzf hcc_poker_qwen2.5-14b.tar.gz | grep -c metadata.json   # 8 matches, or 16 with the tools ones
echo "scp $USER@swan.unl.edu:$PWD/hcc_poker_qwen2.5-14b.tar.gz ~/Desktop/projects/llm-casino-harness/.claude/worktrees/ablation-phase/"
```

As with blackjack, paste each printed `scp` line into a Mac terminal (HCC password and Duo), then
unpack in the Mac worktree; the archives hold `results/...` paths, so they land where the analysis
scripts look:

```bash
cd ~/Desktop/projects/llm-casino-harness/.claude/worktrees/ablation-phase
tar xzf hcc_poker_qwen2.5-7b.tar.gz
tar xzf hcc_poker_qwen2.5-14b.tar.gz
```

**Presentation numbers**, on the Mac, once everything above is unpacked. `headline.py` only reads
the outputs already there: `results/blackjack/report.json` and the summary, compare and Holm
outputs in `results/poker`, `results/poker/tools`, `results/poker_qwen2.5-14b` and its `tools/`.
The blackjack tar holds the run folders, not the report, so the first line below makes the report
on the Mac (it finds the same 24 `runs/hcc_*_v3_*_seed2026*` folders on its own):

```bash
cd ~/Desktop/projects/llm-casino-harness/.claude/worktrees/ablation-phase
~/Desktop/projects/llm-casino-harness/.venv/bin/python scripts/ablation_report.py --label v3 --out results/blackjack
~/Desktop/projects/llm-casino-harness/.venv/bin/python scripts/headline.py --out results/headline
```

It writes `results/headline/headline.md` (blackjack EV loss per config, one poker table per family
with Holm p and the control line, the memory reads; every number names its source file),
`headline.json` (the same numbers) and two 16:9 slide charts, `blackjack_ev_loss.png/.pdf` and
`poker_exploit_diff.png/.pdf`. A missing report or family is skipped with a printed `note:`;
with no blackjack report and no poker family at all it exits 2.
