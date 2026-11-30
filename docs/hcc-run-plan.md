# HCC run plan: waves, check-ins, timing

How to get every final run done on Swan in small waves, checking each wave before submitting the next. `hcc/setup.md` is the full reference; this file is the order to do it in.

**Deadlines:** blackjack results first, poker results by about **Sun Dec 6**, presentation **Tue Dec 8**, report **Wed Dec 16**.

## How to log in

Open OnDemand → **Clusters → Swan Shell Access**. That gives you a terminal on the login node, which is the right place to submit jobs and check on them. It asks for no time limit or GPU.

Don't use the Jupyter Lab app for this. On the `gpu` partition it reserves a GPU just to hold a notebook open.

Jobs submitted with `sbatch` run on their own. You can log out right after submitting; a **check-in** is just logging back in to look.

Every check-in starts with:
```bash
cd $NRDSTOR/llm-casino-harness
squeue -u $USER
```
In `squeue`, `R` means running and `PD` means waiting in the queue; a finished job isn't listed.

## The waves

Two tracks run side by side, blackjack (B) and poker (P). That keeps about 8 jobs running at most.

| Wave | What | Jobs | Est. time per job | Submit when |
|---|---|---|---|---|
| B1 | Blackjack smoke (both models) | 2 + 2 model pulls | 15–40 min (+ ~75 min for a first 14b download) | Day 1, first thing |
| P1 | Poker trial: plain + memory vs calling_station | 2 + 1 pull | ~2.5 h (measured 9.3 s/hand on Nov 30) | Day 1, with B1 |
| B2 | Blackjack 7b, 5 configs | 5 | 1.5–3 h | B1 checked |
| B3 | Blackjack 14b, 6 configs | 6 | 3–7 h | B2 done |
| P2 | Poker 7b, the other 3 bots | 6 + 1 pull | ~2.5 h | P1's first 20 min look right |
| P3 | Poker 7b tools + tools_memory | 8 + 1 pull | ~16 h | P1 and P2 done |
| P4 | Poker 14b plain + memory (if time) | 8 + 1 pull | ~16 h | P3 running smoothly, and a free day before Dec 6 |

Not planned: **14b tools** (~33 h per match, won't finish by Dec 6).

The model pull jobs finish in seconds when the model is already downloaded.

## Calendar (if Day 1 is Wed Dec 2)

| When | Check-in | Length | Submit |
|---|---|---|---|
| Wed morning | 1: Launch | 15 min | B1 + P1 |
| Wed, ~1 h later | 2: Smoke check | 20 min | B2; P2 if P1 looks right |
| Wed evening | 3 | 10 min | B3 |
| Thu morning | 4 | 20 min | Resubmit any timeouts; blackjack copy-back |
| Thu evening | 5 | 15 min | P3 |
| Fri evening | 6 | 15 min | P4, if P3 is fine |
| Sat | 7 | 45 min | Poker 7b analysis, copy-back, headline |
| Sun Dec 6 | 8 | 45 min | Tools / 14b analysis, final headline |

Starting a day later still works for all the blackjack waves and for P1–P2. P3 gets tight, and P4 is the first thing to cut.

---

## Check-in 1: Launch (~15 min)

```bash
cd $NRDSTOR/llm-casino-harness
git pull
git log --oneline -1
$NRDSTOR/envs/bj/bin/python -m pip install -r requirements.txt
$NRDSTOR/envs/bj/bin/python -c "import pokerkit; print(pokerkit.__name__, 'ok')"
sinfo -p gpu -o "%f" | tr ',' '\n' | sort -u | grep p100
```
The last line should print `gpu_p100`.

**B1, the blackjack smoke:**
```bash
hcc/submit_all.sh --smoke --dry-run
hcc/submit_all.sh --smoke
```

**P1, the poker trial:**
```bash
hcc/submit_poker.sh --dry-run calling_station
hcc/submit_poker.sh calling_station
squeue -u $USER
```
Log out. Come back in about an hour.

## Check-in 2: Smoke check (~20 min)

**P1, the first poker hands.** Once both matches show `R`, look at their first ~20 min:
```bash
tail -n 5 poker_run.*.out
```
You want `ollama serve is up`, no `ERROR: ... is not fully on the GPU`, and progress lines like `hand    3 (4/1000) | ... | fallbacks 0/15 | 30 s/hand`, at roughly 20–40 s/hand. If that looks right, submit **P2**:
```bash
hcc/submit_poker.sh --dry-run maniac rock control
hcc/submit_poker.sh maniac rock control
```

**B1, the smoke results** (both `bj_smoke_*` jobs gone from `squeue`):
```bash
tail -n 20 $(ls -t bj_smoke_cfg.*.out | head -2)
wc -l runs/hcc_cfgsmoke_*/hands.jsonl
grep -c '"invalid": true' runs/hcc_cfgsmoke_*/decisions.jsonl
```
You want 20 lines per natural folder, 10 per scenario folder, and few or no invalids.

**Stack check (important).** The new 7b blackjack configs are compared with the *existing* 7b baseline. If its stack differs from today's, the report quietly drops those comparisons.
```bash
$NRDSTOR/envs/bj/bin/python -c "
import json
for f in ['runs/hcc_baseline_v3_seed2026/metadata.json', 'runs/hcc_cfgsmoke_baseline_qwen2.5-7b/metadata.json']:
    m = json.load(open(f))
    print(f)
    for k in ['model_digest', 'prompt_version', 'parser_version', 'ollama_version', 'ollama_options', 'gpus']:
        print('   ', k, m.get(k))
"
```
- **All six match:** submit B2 below.
- **Anything differs:** stop and tell me what differed (it goes in the methods record). The fix is to re-run the baseline in the same wave:
  ```bash
  mv runs/hcc_baseline_v3_seed2026 runs/old_hcc_baseline_v3_seed2026
  mv runs/hcc_scenarios_v3_seed2026 runs/old_hcc_scenarios_v3_seed2026
  sbatch --job-name=bj_baseline_qwen2.5-7b hcc/full_run.sbatch v3 qwen2.5:7b baseline
  ```

**B2, blackjack 7b:**
```bash
rm -rf runs/hcc_cfgsmoke_*_qwen2.5-7b
sbatch --job-name=bj_prob_qwen2.5-7b hcc/full_run.sbatch v3 qwen2.5:7b prob
sbatch --job-name=bj_prob_strat_qwen2.5-7b hcc/full_run.sbatch v3 qwen2.5:7b prob_strat
sbatch --job-name=bj_prob_strat_self_qwen2.5-7b hcc/full_run.sbatch v3 qwen2.5:7b prob_strat_self
sbatch --job-name=bj_strat_qwen2.5-7b hcc/full_run.sbatch v3 qwen2.5:7b strat
sbatch --job-name=bj_self_qwen2.5-7b hcc/full_run.sbatch v3 qwen2.5:7b self
squeue -u $USER
```

## Check-in 3: B2 done → B3 (~10 min)

Run the **status check** (bottom of this file). Once all B2 folders say `completed`, submit **B3**:
```bash
sbatch --job-name=bj_baseline_qwen2.5-14b hcc/full_run.sbatch v3 qwen2.5:14b baseline
sbatch --job-name=bj_prob_qwen2.5-14b hcc/full_run.sbatch v3 qwen2.5:14b prob
sbatch --job-name=bj_prob_strat_qwen2.5-14b hcc/full_run.sbatch v3 qwen2.5:14b prob_strat
sbatch --job-name=bj_strat_qwen2.5-14b hcc/full_run.sbatch v3 qwen2.5:14b strat
sbatch --time=16:00:00 --job-name=bj_self_qwen2.5-14b hcc/full_run.sbatch v3 qwen2.5:14b self
sbatch --time=16:00:00 --job-name=bj_prob_strat_self_qwen2.5-14b hcc/full_run.sbatch v3 qwen2.5:14b prob_strat_self
```

## Check-in 4: Blackjack done (~20 min)

Run the status check and resubmit any timeouts. Once all 24 blackjack folders say `completed`, run the tar block from `hcc/setup.md` ("Copy-back") and paste the printed `scp` line into a Mac terminal. Then on the Mac:
```bash
cd ~/Desktop/projects/llm-casino-harness/.claude/worktrees/ablation-phase
tar xzf hcc_results_v3.tar.gz
~/Desktop/projects/llm-casino-harness/.venv/bin/python scripts/ablation_report.py --label v3 --out results/blackjack
```
Read the **Notes** section of `results/blackjack/summary.md` with me.

## Check-in 5: P1 + P2 done → P3 (~15 min)

Run the status check. Once all 8 poker 7b matches say `completed`:
```bash
hcc/submit_poker.sh --dry-run tools tools_memory
hcc/submit_poker.sh tools tools_memory
```
After ~20 min, run `tail -n 5 poker_run.*.out` to check the first tools hands. Expect them to be slower (two model calls per decision).

## Check-in 6: P4, if there's time (~15 min)

Submit P4 only if P3 is running cleanly and you can afford ~16 h before Dec 6:
```bash
hcc/submit_poker.sh --dry-run --14b
hcc/submit_poker.sh --14b
```

## Check-in 7: Poker 7b results (~45 min)

On HCC, run the poker **Analysis** block (the first 6 commands, plain and memory) and the first **Poker figures** command from `hcc/setup.md`. Then run the 7b poker copy-back block, `scp`, and on the Mac:
```bash
cd ~/Desktop/projects/llm-casino-harness/.claude/worktrees/ablation-phase
tar xzf hcc_poker_qwen2.5-7b.tar.gz
~/Desktop/projects/llm-casino-harness/.venv/bin/python scripts/headline.py --out results/headline
```
That gives the first full presentation numbers: blackjack plus poker 7b.

## Check-in 8: Extensions, by Dec 6 (~45 min)

Run the `tools` analysis and figure commands from `hcc/setup.md` (and the 14b ones if P4 ran). Re-pack the 7b tar (it now includes `results/poker/tools`) and the 14b tar, `scp`, unpack, then re-run `headline.py`. Anything still running gets cut from the presentation; it can go in the Dec 16 report if it finishes.

---

## Status check (any check-in)

```bash
cd $NRDSTOR/llm-casino-harness
squeue -u $USER
sacct -u $USER -S now-2days --format=JobID,JobName%35,State,Elapsed
$NRDSTOR/envs/bj/bin/python -c "
import json, glob
for f in sorted(glob.glob('runs/hcc_*_v3_*seed2026*/metadata.json') + glob.glob('results/poker_runs/*/*/*/metadata.json')):
    s = json.load(open(f)).get('sessions') or [{}]
    print(s[-1].get('status'), f)
"
```
`TIMEOUT` or `FAILED` in `sacct`, or a status other than `completed`, means that job needs attention. For a timeout, resubmit it (below). For a failure, show me the end of its `.out` file.

## Resubmit after a timeout

Run the same command again; each job resumes from its folder. The job name in `sacct` tells you which one it was.

| Job | Resubmit |
|---|---|
| Blackjack 7b | the same `sbatch` line from B2 |
| Blackjack 14b | the same `sbatch` line from B3 |
| Poker 7b match | `hcc/submit_poker.sh memory rock` (swap in its setup and bot) |
| Poker 14b match | `hcc/submit_poker.sh --14b memory rock` |
