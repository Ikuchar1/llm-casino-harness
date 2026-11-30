# HCC run plan: sessions, order, timing

How to get every final run done on Swan before the deadlines. `hcc/setup.md` is the full reference; this file is the order to do it in.

**Deadlines:** blackjack results first, poker results by about **Sun Dec 6**, presentation **Tue Dec 8**, report **Wed Dec 16**.

**Session** = time you spend logged into Swan. Jobs keep running after you log out, so sessions are short and the GPU time happens in between.

## The jobs

| # | Batch | Jobs | Est. time per job on P100 | Limit | Total GPU-h |
|---|---|---|---|---|---|
| A | Blackjack smoke | 2 (7b, 14b) + 2 pulls | ~15–40 min | 1.5 h | ~1 |
| B | Blackjack full | 11 (5 × 7b, 6 × 14b) | 7b ~1.5–3 h, 14b ~3–7 h | 8 h (14b self: 16 h) | ~40 |
| C | Poker 7b plain + memory | 8 | ~7–8 h | 12 h / 16 h | ~62 |
| D | Poker 7b tools + tools_memory | 8 | ~16 h | 32 h | ~130 |
| E | Poker 14b plain + memory | 8 | ~15–16 h | 24 h / 32 h | ~125 |
| F | Poker 14b tools + tools_memory | 8 | ~33 h | 64 h | ~260 |

Estimates come from the 7b blackjack baseline (~1.1 h for 1000 hands) and the Mac poker pilot × 0.62 for the P100. Wall-clock time depends on how many P100s your jobs get at once, which we only learn by watching `squeue`.

**Priority:** B > C > D > E > F. A and B are needed for blackjack, C is the poker headline, D and E are extensions, and F is a stretch goal. F probably can't finish by Dec 6 (about 33 h per job), so plan to **skip F** unless the queue is nearly empty at Session 2.

C doesn't depend on blackjack, and it's the long pole for Dec 6, so it gets submitted in Session 1 alongside the blackjack smoke.

---

## Session 1: Launch (~1.5–2 h, mostly waiting; start early in the day)

Goal: blackjack smoke checked, all 11 blackjack jobs and the 8 poker headline matches submitted.

1. **Update the code and env** (5 min)
   ```bash
   cd $NRDSTOR/llm-casino-harness
   git pull
   git log --oneline -1
   $NRDSTOR/envs/bj/bin/python -m pip install -r requirements.txt
   $NRDSTOR/envs/bj/bin/python -c "import pokerkit; print(pokerkit.__name__, 'ok')"
   sinfo -p gpu -o "%f" | tr ',' '\n' | sort -u | grep p100
   ```
   The last line should print `gpu_p100`.

2. **Submit the blackjack smoke** (batch A)
   ```bash
   hcc/submit_all.sh --smoke --dry-run
   hcc/submit_all.sh --smoke
   ```

3. **Submit the 8 poker headline matches** (batch C), while the smoke runs
   ```bash
   hcc/submit_poker.sh --dry-run
   hcc/submit_poker.sh
   squeue -u $USER
   ```

4. **Watch the first poker hands** (about 5 min after a match shows `R`). The point is to catch a crash now rather than tomorrow.
   ```bash
   tail -n 3 poker_run.*.out
   ```
   You want `ollama serve is up`, no `ERROR: ... is not fully on the GPU`, and `hand 0 (1/1000)`-style progress lines.

5. **Check the smoke** once both `bj_smoke_cfg` jobs are gone from `squeue`
   ```bash
   tail -n 20 $(ls -t bj_smoke_cfg.*.out | head -2)
   wc -l runs/hcc_cfgsmoke_*/hands.jsonl
   grep -c '"invalid": true' runs/hcc_cfgsmoke_*/decisions.jsonl
   ```
   You want 20 lines per natural folder, 10 per scenario folder, and few or no invalids.

6. **Stack check (important).** The 5 new 7b blackjack configs are compared with the *existing* 7b baseline. If its Ollama version, digest, options or GPU differ from today's, the report quietly drops all five 7b comparisons.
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
   - **All six match:** go to step 7.
   - **Anything differs:** the baseline has to be re-run on today's stack. Move the old one aside and add it as a 12th job:
     ```bash
     mv runs/hcc_baseline_v3_seed2026 runs/old_hcc_baseline_v3_seed2026
     mv runs/hcc_scenarios_v3_seed2026 runs/old_hcc_scenarios_v3_seed2026
     sbatch hcc/full_run.sbatch
     ```
     That rebuilds both folders at the same paths (~2 h). Tell me what differed; it goes in the methods record.

7. **Submit the 11 full blackjack runs** (batch B)
   ```bash
   rm -rf runs/hcc_cfgsmoke_*
   hcc/submit_all.sh --dry-run
   hcc/submit_all.sh
   squeue -u $USER
   ```
   Log out. Everything is running or queued.

---

## Session 2: Check-in, the next morning (~20–30 min)

Goal: catch timeouts, submit the next poker batch, and copy blackjack back if it's done.

1. **What finished, what failed**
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
   `TIMEOUT` in sacct, or a status other than `completed`, means the job needs a resubmit (table below). It resumes where it stopped.

2. **Submit the next poker batch.** Decide by how busy the queue looked:
   ```bash
   hcc/submit_poker.sh --dry-run tools tools_memory
   hcc/submit_poker.sh tools tools_memory   # batch D (7b tools), ~16 h each
   hcc/submit_poker.sh --dry-run --14b
   hcc/submit_poker.sh --14b                # batch E (14b plain + memory), ~16 h each
   ```
   - Queue moving well (most of yesterday's jobs ran in parallel): submit both D and E.
   - Queue slow (jobs sat `PD` for hours): submit D only. E is the first thing we cut.
   - F (`--14b tools tools_memory`): skip unless the queue is nearly empty.

3. **Blackjack copy-back**, if all 24 blackjack folders say `completed`. Run the tar block from `hcc/setup.md` ("Copy-back"), then paste the printed `scp` line into a Mac terminal. On the Mac:
   ```bash
   cd ~/Desktop/projects/llm-casino-harness/.claude/worktrees/ablation-phase
   tar xzf hcc_results_v3.tar.gz
   ~/Desktop/projects/llm-casino-harness/.venv/bin/python scripts/ablation_report.py --label v3 --out results/blackjack
   ```
   Then read the **Notes** section of `results/blackjack/summary.md` with me.

---

## Session 3: Poker headline results (~45 min, about day 2–3)

Goal: batch C analyzed and on the Mac, and a first headline.

1. Same status check as Session 2, step 1. Resubmit any timeouts.
2. Once all 8 batch C matches are `completed`, run the poker **Analysis** block (the first 6 commands, plain and memory only) and the first **Poker figures** command from `hcc/setup.md`.
3. Poker copy-back (7b tar block in `hcc/setup.md`), `scp`, then on the Mac:
   ```bash
   cd ~/Desktop/projects/llm-casino-harness/.claude/worktrees/ablation-phase
   tar xzf hcc_poker_qwen2.5-7b.tar.gz
   ~/Desktop/projects/llm-casino-harness/.venv/bin/python scripts/headline.py --out results/headline
   ```
   That gives the first full presentation numbers: blackjack plus poker 7b.

## Session 4: Extensions, by Dec 6 (~45 min)

Goal: D (and E if it ran) analyzed and copied back, headline re-run.

1. Status check, then the `tools` analysis and figure commands (and the 14b ones if E ran) from `hcc/setup.md`.
2. Re-pack the 7b tar (it now includes `results/poker/tools`) and the 14b tar, `scp`, unpack, re-run `headline.py`.
3. Anything still running on Dec 6 gets cut from the presentation. It can still go in the Dec 16 report if it finishes.

---

## Resubmit after a timeout

Same command as the original; each job resumes from its folder.

| Job | Resubmit |
|---|---|
| Blackjack 7b `<config>` | `sbatch hcc/full_run.sbatch v3 qwen2.5:7b prob` (swap in `prob_strat`, `prob_strat_self`, `strat`, `self`) |
| Blackjack 14b, non-self | `sbatch hcc/full_run.sbatch v3 qwen2.5:14b prob` (swap in `baseline`, `prob_strat`, `strat`) |
| Blackjack 14b self | `sbatch --time=16:00:00 hcc/full_run.sbatch v3 qwen2.5:14b self` (or `prob_strat_self`) |
| Poker 7b match | `hcc/submit_poker.sh memory rock` (swap in the setup and bot) |
| Poker 14b match | `hcc/submit_poker.sh --14b memory rock` |

The job name in `sacct` tells you which setup and bot (or config and model) it was.

## Calendar (if Session 1 is Wed Dec 2)

| Day | Session | Expected state after |
|---|---|---|
| Wed Dec 2 | 1: Launch | A done; B and C running |
| Thu Dec 3 | 2: Check-in | B done and copied back; C done or close; D (and E) submitted |
| Fri Dec 4 | 3: Poker headline | C analyzed, first headline on the Mac |
| Sat–Sun Dec 5–6 | 4: Extensions | D (and E) analyzed, final headline |
| Mon–Tue Dec 7–8 | — | Slides, then presenting |

Starting a day later still works for B and C. D and E get tight, and E is the first cut.
