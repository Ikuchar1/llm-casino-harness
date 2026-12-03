# Developer guide

How to install, test, run the experiments, analyze them and work on the demo. The [README](../README.md) explains what the project is and how the UI behaves; this file is the command reference.

## Reproducing the results

All final runs (blackjack ablation and poker) run on UNL HCC Swan. The Mac is for development and smoke tests only: the same hands gave different actions on the Mac and on HCC, while two HCC runs on the P100 matched exactly ([docs/adr/0002](adr/0002-final-runs-on-one-pinned-hcc-gpu.md)).

### Pinned versions

| What | Value | Source |
| --- | --- | --- |
| GPU type | Tesla P100 (`#SBATCH --constraint=gpu_p100`) | `hcc/*.sbatch`, ADR 0002 |
| Ollama (final runs) | module `ollama-gpu/0.15`, server 0.15.6 | `hcc/full_run.sbatch`, ADR 0002 |
| Ollama (Mac smoke, not in final results) | 0.35.0 | `hcc/reference/mac_smoke_seed2026_v2/metadata.json` |
| Models | `qwen2.5:7b`, `qwen2.5:14b` | `hcc/submit_all.sh`, `hcc/submit_poker.sh` |
| `qwen2.5:7b` digest | `845dbda0ea48ed749caafd9e6037047aa19acfcfd82e704d7ca97d631a0b697e` (same on Mac and HCC) | `hcc/reference/mac_smoke_seed2026_v2/metadata.json`, `MILESTONE3_NOTES.md` |
| `qwen2.5:14b` digest | not committed; every run records `model_digest` in its `metadata.json`, and a resume stops if it changed | `scripts/run_baseline.py`, `poker/runner.py` |
| Decoding | temperature 0, Ollama seed 42, num_predict 400 | `agent/ollama_client.py` (`DEFAULT_OPTIONS`) |
| Python packages | `requests==2.34.2`, `matplotlib==3.11.2`, `pytest==9.2.0`, `pokerkit==0.7.8` | `requirements.txt` |
| Python (HCC env) | 3.11 | `hcc/setup.md` |
| Blackjack seed | 2026 (1000 natural hands + 330 scenarios) | `hcc/full_run.sbatch` |
| Poker seed | 2026, 500 seed pairs (1000 hands) per match | `hcc/poker_run.sbatch` |
| Blackjack prompt / parser | `baseline-v3` / `parser-v2` | `agent/prompt.py`, `agent/parser.py` |
| Poker prompt / parser | `poker-v5` / `poker-parser-v4` | `poker/prompt.py`, `poker/parser.py` |
| Poker memory / equity | `memory-v5` / `equity-v1` | `poker/memory.py`, `poker/equity_info.py` |

Changing the GPU type, the Ollama version or the model digest partway through means rerunning every configuration for that model (ADR 0002).

### Install (Mac)

```
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
ollama pull qwen2.5:7b
ollama pull qwen2.5:14b     # only for 14b runs
```

The scripts talk to Ollama at `http://localhost:11434`.

### Tests

No Ollama needed:

```
.venv/bin/python -m pytest -q
```

### Mac smoke runs

Blackjack, 20 natural hands and the first 10 scenarios:

```
.venv/bin/python scripts/run_baseline.py --hands 20 --seed 2026 --model qwen2.5:7b --out runs/mac_smoke_seed2026
.venv/bin/python scripts/run_scenarios.py --seed 2026 --model qwen2.5:7b --limit 10 --out runs/mac_smoke_scenarios_seed2026
```

Both take `--config {baseline,prob,prob_strat,prob_strat_self,strat,self}` (see [docs/ablation-plan.md](ablation-plan.md)).

Poker, 5 seed pairs (10 hands) against one bot (`calling_station`, `maniac`, `rock` or `control`):

```
.venv/bin/python scripts/run_poker.py --bot rock --pairs 5 --seed 2026 --setup plain --out runs/mac_poker_smoke
```

`--setup` is one of `plain`, `memory`, `tools`, `tools_memory`. `--player random` (or `station`) swaps the model for a scripted player, to check the pipeline without Ollama. Re-using an `--out` folder resumes the run, so delete it for a fresh one.

### HCC runs

Follow [hcc/setup.md](../hcc/setup.md) for the one-time setup (clone, conda env, `pip install -r requirements.txt`), the smoke job, timeouts and resuming. On the login node, from the repo root:

Blackjack ablation (11 jobs: 5 configs on 7b, all 6 on 14b; the 7b baseline already exists):

```
hcc/submit_all.sh --smoke --dry-run   # print the sbatch commands only
hcc/submit_all.sh --smoke             # every config on both models, 20 hands + 10 scenarios
hcc/submit_all.sh --dry-run
hcc/submit_all.sh                     # label v3
```

Poker (8 matches: `plain` and `memory` against the 4 bots):

```
hcc/submit_poker.sh --dry-run
hcc/submit_poker.sh                   # qwen2.5:7b
hcc/submit_poker.sh tools tools_memory   # opt-in full-tools setups
hcc/submit_poker.sh --14b             # the same matches on qwen2.5:14b
```

A setup or bot word filters what is submitted, e.g. `hcc/submit_poker.sh memory rock`.

### Analysis

These run from a checkout that has this branch and a `.venv`. Until the branch is merged into `main`, run them in the worktree `~/Desktop/projects/llm-casino-harness/.claude/worktrees/ablation-phase` with `~/Desktop/projects/llm-casino-harness/.venv/bin/python` in place of `.venv/bin/python` (the worktree has no `.venv`; see the Mac steps in [hcc/setup.md](../hcc/setup.md)).

Blackjack (finds `runs/hcc_*_v3_*_seed2026*` on its own):

```
.venv/bin/python scripts/ablation_report.py --label v3 --out results/
```

Poker, a summary of several matches, then one paired comparison per bot (memory minus plain on the same seed pairs):

```
.venv/bin/python scripts/analyze_poker.py results/poker_runs/qwen2.5-7b/plain/rock results/poker_runs/qwen2.5-7b/memory/rock --out results/poker
.venv/bin/python scripts/analyze_poker.py --compare results/poker_runs/qwen2.5-7b/plain/rock results/poker_runs/qwen2.5-7b/memory/rock --out results/poker/compare_rock
```

The full list of analysis commands for all eight matches, and for 14b, is in [hcc/setup.md](../hcc/setup.md) ("Poker headline runs").

Headline numbers and charts, read from the blackjack report and the poker outputs above (no statistics recomputed):

```
.venv/bin/python scripts/headline.py --blackjack-dir results --out results/headline   # report.json from the command above
```

### Where outputs land

| Output | Folder |
| --- | --- |
| Blackjack full runs | `runs/hcc_baseline_<label>[_<config>]_seed2026[_<model>]/`, `runs/hcc_scenarios_<label>[_<config>]_seed2026[_<model>]/` |
| Blackjack config smoke | `runs/hcc_cfgsmoke_<config>_<model>/`, `runs/hcc_cfgsmoke_scenarios_<config>_<model>/` |
| Poker matches | `results/poker_runs/<model>/<setup>/<bot>/` (e.g. `qwen2.5-7b`) |
| Run files | `hands.jsonl`, `decisions.jsonl`, `metadata.json` (plus `memory.jsonl` in memory setups) |
| Blackjack report | `results/`: `summary.md`, `report.json`, `tables/`, `charts/` |
| Poker analysis | `results/poker/` (7b), `results/poker_qwen2.5-14b/` (14b): `summary.json`, `summary.csv`, `comparison.json` per `--compare` |
| Headline numbers | `results/headline/`: `headline.md`, `headline.json`, `blackjack_ev_loss.png/.pdf`, `poker_exploit_diff.png/.pdf` |
| SLURM logs | repo root: `bj_full.<jobid>.out`, `bj_smoke_cfg.<jobid>.out`, `poker_run.<jobid>.out`, `ollama_serve.<jobid>.log` |

`runs/` is git-ignored. In `results/`, the four report folders (`blackjack/`, `headline/`, `poker/`, `poker_qwen2.5-14b/`) are committed; everything else there, including `poker_runs/`, is git-ignored. Without `--out`, run scripts write to `runs/<run_id>` (poker: `runs/poker_<...>`).

## Demo internals

### Exporting the demo data

The demo never calls a model. It replays answers recorded earlier:

| File | Made by | From |
| --- | --- | --- |
| `demo/demo_data.json` (blackjack, 330 deals) | `.venv/bin/python scripts/export_demo_data.py` | the Mac runs `runs/mac_demo_scenarios_baseline` and `runs/mac_demo_scenarios_prob_strat_self` (qwen2.5:7b, prompt `baseline-v3`) |
| `demo/poker_data.json` (poker, 100 spots per leak bot plus the 15 presenter spots) | `.venv/bin/python scripts/export_poker_demo_data.py` | the HCC 7b runs in `results/poker_runs/qwen2.5-7b/` (`plain` and `tools_memory`) |

Both files are committed. **Only re-run an export if you regenerate the runs.** The source runs are git-ignored, so on a fresh clone the blackjack export finds 0 ready deals and refuses to write (`--force` overrides).

### Server

`python3 scripts/demo_server.py` uses the standard library only. Options: `--port` (default 8000), `--host` (default `127.0.0.1`; `0.0.0.0` for a second device), `--data`, `--results`, `--poker-data`, `--poker-results`. The full endpoint list is in the docstring at the top of `scripts/demo_server.py`.

Blackjack endpoints: `POST /api/results` (one visitor's 3 first decisions, re-graded on the server and appended to `demo/visitor_results.jsonl`), `GET /api/board`, `POST /api/reset` (renames the results file to `visitor_results.<YYYYmmdd-HHMMSS>.jsonl`; nothing is deleted).

Poker spot quiz (same server; data from `.venv/bin/python scripts/export_poker_demo_data.py` → `demo/poker_data.json`, which holds the answers and is never served as a file). The page uses these endpoints; spot ids are opaque hashes so the page cannot tell the bot before the reveal:

- `GET /api/poker/deal`: 3 spots, one per leak bot, random order, view-only (`id`, `view`, `stat`, `buttons`). `?presenter=1` gives the 15 presenter spots instead, in pick order, each with `pick` (its number in [`docs/poker-presenter-picks.md`](poker-presenter-picks.md)).
- `POST /api/poker/reveal` `{"spot_id", "button"}`: the verdict, reason, both seats, runout and bot name for one spot. Not recorded.
- `POST /api/poker/results` `{"answers": [{"spot_id", "button"} x3]}`: re-graded on the server and appended to the git-ignored `demo/poker_visitor_results.jsonl`.
- `GET /api/poker/board`, `POST /api/poker/reset` (archives like the blackjack reset).

If `poker_data.json` is missing the server still starts and the poker endpoints answer 503. If `demo_data.json` is missing the server will not start.

All POSTs must be `Content-Type: application/json` (else 415). A POST whose `Origin` names another site gets 403, so a stray web page in the booth browser cannot reset or pad the board. Requests with no `Origin` (curl, the tests) are allowed.

### Browser end-to-end checks

Visitor results go to `demo/visitor_results.jsonl`; it and the reset archives are git-ignored and never served. A browser check of the whole flow (needs Playwright and Chrome):

```
NODE_PATH=<node_modules with playwright> node tests/js/demo_e2e.js --out /tmp/demo-shots
NODE_PATH=<node_modules with playwright> node tests/js/poker_e2e.js --out /tmp/poker-shots
NODE_PATH=<node_modules with playwright> node tests/js/home_e2e.js --out /tmp/home-shots
```

To regenerate the README screenshots (`docs/images/ui-*.png`, fresh empty results files, so no visitor data): `NODE_PATH=<node_modules with playwright> node scripts/capture_ui_screenshots.js`.
