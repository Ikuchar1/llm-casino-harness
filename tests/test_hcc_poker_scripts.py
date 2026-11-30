"""Tests for the HCC poker submission scripts (hcc/submit_poker.sh, hcc/poker_run.sbatch), run with bash."""

import re
import subprocess
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
SUBMIT = REPO_ROOT / "hcc" / "submit_poker.sh"
RUN = REPO_ROOT / "hcc" / "poker_run.sbatch"

BOTS = ("calling_station", "maniac", "rock", "control")


def dry_run(*args):
    result = subprocess.run(["bash", str(SUBMIT), "--dry-run", *args], capture_output=True, text=True, cwd=REPO_ROOT)
    sbatch_lines = [line for line in result.stderr.splitlines() if line.startswith("sbatch ")]
    return result, sbatch_lines


def run_jobs(sbatch_lines):
    """(setup, bot) for each poker_run.sbatch command, in order."""
    jobs = []
    for line in sbatch_lines:
        words = line.split()
        if "hcc/poker_run.sbatch" in words:
            at = words.index("hcc/poker_run.sbatch")
            jobs.append((words[at + 1], words[at + 2]))
    return jobs


def test_a_dry_run_lists_all_eight_matches_after_one_model_pull():
    result, lines = dry_run()

    assert result.returncode == 0, result.stderr
    assert lines[0].split()[-2:] == ["hcc/pull_model.sbatch", "qwen2.5:7b"]
    assert run_jobs(lines) == [(setup, bot) for setup in ("plain", "memory") for bot in BOTS]
    for line in lines[1:]:
        assert "--dependency=afterok:DRYRUN" in line
        assert "--job-name=pk_" in line


def test_the_default_7b_dry_run_prints_exactly_the_commands_it_always_has():
    expected_sbatch = ["sbatch --job-name=pk_pull_qwen2.5-7b hcc/pull_model.sbatch qwen2.5:7b"]
    expected_stdout = ["pull   qwen2.5:7b -> job DRYRUN"]
    for setup, time in (("plain", "08:00:00"), ("memory", "12:00:00")):
        for bot in BOTS:
            expected_sbatch.append(f"sbatch --dependency=afterok:DRYRUN --time={time} --job-name=pk_{setup}_{bot} "
                                   f"hcc/poker_run.sbatch {setup} {bot}")
            expected_stdout.append(f"poker  qwen2.5:7b {setup} vs {bot} (time {time}) -> job DRYRUN  "
                                   f"(results/poker_runs/qwen2.5-7b/{setup}/{bot})")
    expected_stdout.append("Watch with: squeue -u $USER")

    result, lines = dry_run()

    assert result.returncode == 0, result.stderr
    assert result.stderr.splitlines() == expected_sbatch
    assert result.stdout.splitlines() == expected_stdout


def test_the_14b_flag_pulls_qwen2_5_14b_and_passes_it_to_every_match_with_twice_the_7b_time_limits():
    result, lines = dry_run("--14b", "plain", "memory", "tools", "tools_memory")

    assert result.returncode == 0, result.stderr
    assert lines[0] == "sbatch --job-name=pk_pull_qwen2.5-14b hcc/pull_model.sbatch qwen2.5:14b"
    times = {"plain": "16:00:00", "memory": "24:00:00", "tools": "48:00:00", "tools_memory": "48:00:00"}
    assert lines[1:] == [
        f"sbatch --dependency=afterok:DRYRUN --time={times[setup]} --job-name=pk_{setup}_{bot}_qwen2.5-14b "
        f"hcc/poker_run.sbatch {setup} {bot} qwen2.5:14b"
        for setup in ("plain", "memory", "tools", "tools_memory") for bot in BOTS
    ]
    assert "poker  qwen2.5:14b memory vs rock (time 24:00:00) -> job DRYRUN  " \
           "(results/poker_runs/qwen2.5-14b/memory/rock)" in result.stdout.splitlines()


def test_the_14b_flag_keeps_the_default_setups_and_the_filters():
    assert run_jobs(dry_run("--14b")[1]) == [(setup, bot) for setup in ("plain", "memory") for bot in BOTS]
    assert run_jobs(dry_run("rock", "--14b", "memory")[1]) == [("memory", "rock")]


def test_memory_matches_get_a_longer_time_limit_than_plain_ones():
    _, lines = dry_run()

    run_lines = [line for line in lines if "hcc/poker_run.sbatch" in line]
    assert all("--time=08:00:00" in line for line in run_lines if "poker_run.sbatch plain" in line)
    assert all("--time=12:00:00" in line for line in run_lines if "poker_run.sbatch memory" in line)


def test_a_filter_submits_only_the_matching_setups_and_bots():
    assert run_jobs(dry_run("memory")[1]) == [("memory", bot) for bot in BOTS]
    assert run_jobs(dry_run("rock")[1]) == [("plain", "rock"), ("memory", "rock")]
    assert run_jobs(dry_run("rock", "memory")[1]) == [("memory", "rock")]


def test_the_tools_setups_are_opt_in_with_a_24_hour_limit_and_never_in_the_default_submit():
    assert all(setup in ("plain", "memory") for setup, _ in run_jobs(dry_run()[1]))
    _, lines = dry_run("tools", "tools_memory")

    assert run_jobs(lines) == [(setup, bot) for setup in ("tools", "tools_memory") for bot in BOTS]
    assert all("--time=24:00:00" in line for line in lines if "hcc/poker_run.sbatch" in line)
    assert run_jobs(dry_run("tools", "rock")[1]) == [("tools", "rock")]


def test_a_match_job_accepts_the_tools_setups(tmp_path):
    env, calls = fake_cluster(tmp_path)

    result = run_sbatch_script("tools_memory", "maniac", env=env)

    assert result.returncode == 0, result.stderr
    assert "--setup tools_memory --out results/poker_runs/qwen2.5-7b/tools_memory/maniac" in calls.read_text()


def test_an_unknown_filter_word_submits_nothing():
    result, lines = dry_run("rocks")

    assert result.returncode == 2
    assert lines == []
    assert "unknown argument rocks" in result.stderr


def run_sbatch_script(*args, env=None):
    """Runs hcc/poker_run.sbatch outside SLURM; only its argument checks can finish there."""
    return subprocess.run(["bash", str(RUN), *args], capture_output=True, text=True, cwd=REPO_ROOT,
                          env={"PATH": "/usr/bin:/bin", **(env or {})})


def test_a_match_job_without_a_known_setup_and_bot_stops_before_starting_ollama():
    for args, env in [((), None), (("plain",), None), (("solo", "rock"), None), (("plain", "shark"), None),
                      ((), {"SETUP": "memory"})]:
        result = run_sbatch_script(*args, env=env)

        assert result.returncode == 2, (args, env, result.stderr)
        assert "usage: sbatch hcc/poker_run.sbatch" in result.stderr
        assert "ollama" not in result.stdout


def fake_cluster(tmp_path, pokerkit_installed=True):
    """A submit dir, stub cluster commands and a stub env python that logs its run_poker.py call."""
    submit_dir = tmp_path / "repo"
    submit_dir.mkdir()
    (submit_dir / "hcc").symlink_to(REPO_ROOT / "hcc")
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    stubs = {
        "module": "exit 0",
        "nvidia-smi": "exit 0",
        "curl": "exit 0",
        "ollama": 'if [ "$1" = serve ]; then exec sleep 30; fi; exit 0',
    }
    py_dir = tmp_path / "nrdstor" / "envs" / "bj" / "bin"
    py_dir.mkdir(parents=True)
    calls = tmp_path / "python_calls.txt"
    pokerkit = "exit 0" if pokerkit_installed else "exit 1"
    stubs_at = {bin_dir / name: body for name, body in stubs.items()}
    stubs_at[py_dir / "python"] = (
        f'if [ "$1" = --version ]; then echo Python 3.11; exit 0; fi\n'
        f'if [ "$1" = -c ]; then case "$2" in *"import pokerkit"*) {pokerkit} ;; esac; exit 0; fi\n'
        f'echo "$*" >> {calls}'
    )
    for path, body in stubs_at.items():
        path.write_text(f"#!/bin/bash\n{body}\n")
        path.chmod(0o755)
    env = {"PATH": f"{bin_dir}:/usr/bin:/bin", "SLURM_SUBMIT_DIR": str(submit_dir), "SLURM_JOB_ID": "4242",
           "NRDSTOR": str(tmp_path / "nrdstor")}
    return env, calls


def test_a_match_job_runs_the_model_for_500_pairs_at_seed_2026_into_its_setup_and_bot_folder(tmp_path):
    env, calls = fake_cluster(tmp_path)

    result = run_sbatch_script("memory", "rock", env=env)

    assert result.returncode == 0, result.stderr
    assert calls.read_text().split() == [
        "scripts/run_poker.py", "--model", "qwen2.5:7b", "--bot", "rock", "--pairs", "500", "--seed", "2026",
        "--setup", "memory", "--out", "results/poker_runs/qwen2.5-7b/memory/rock",
    ]


def test_a_14b_match_job_runs_qwen2_5_14b_into_its_own_model_folder(tmp_path):
    env, calls = fake_cluster(tmp_path)

    result = run_sbatch_script("tools", "maniac", "qwen2.5:14b", env=env)

    assert result.returncode == 0, result.stderr
    assert calls.read_text().split() == [
        "scripts/run_poker.py", "--model", "qwen2.5:14b", "--bot", "maniac", "--pairs", "500", "--seed", "2026",
        "--setup", "tools", "--out", "results/poker_runs/qwen2.5-14b/tools/maniac",
    ]


def test_a_match_job_takes_setup_and_bot_from_the_environment_too(tmp_path):
    env, calls = fake_cluster(tmp_path)

    result = run_sbatch_script(env={**env, "SETUP": "plain", "BOT": "calling_station"})

    assert result.returncode == 0, result.stderr
    assert "--out results/poker_runs/qwen2.5-7b/plain/calling_station" in calls.read_text()


def test_a_match_job_takes_the_model_from_the_environment_too(tmp_path):
    env, calls = fake_cluster(tmp_path)

    result = run_sbatch_script(env={**env, "SETUP": "memory", "BOT": "rock", "MODEL": "qwen2.5:14b"})

    assert result.returncode == 0, result.stderr
    assert calls.read_text().split() == [
        "scripts/run_poker.py", "--model", "qwen2.5:14b", "--bot", "rock", "--pairs", "500", "--seed", "2026",
        "--setup", "memory", "--out", "results/poker_runs/qwen2.5-14b/memory/rock",
    ]


def test_a_match_job_stops_with_the_pip_command_when_pokerkit_is_missing(tmp_path):
    env, calls = fake_cluster(tmp_path, pokerkit_installed=False)

    result = run_sbatch_script("plain", "maniac", env=env)

    assert result.returncode == 1
    assert "pokerkit is not installed" in result.stderr
    assert f"{tmp_path}/nrdstor/envs/bj/bin/python -m pip install -r requirements.txt" in result.stderr
    assert not calls.exists()


SETUP_MD = REPO_ROOT / "hcc" / "setup.md"
RUN_DIR = re.compile(r"results/poker_runs/qwen2\.5-\d+b/[a-z_]+/[a-z_]+")


def poker_commands():
    """The shell commands in setup.md's poker section, one per entry, backslash continuations joined."""
    section = SETUP_MD.read_text().split("## Poker headline runs", 1)[1]
    blocks = re.findall(r"```bash\n(.*?)```", section, re.S)
    return [line.split("#", 1)[0].split() for block in blocks for line in block.replace("\\\n", " ").splitlines()
            if line.strip() and not line.lstrip().startswith("#")]


def submitted_run_dirs():
    """Every run folder submit_poker.sh writes, for every setup, on the 7b and with --14b."""
    dirs = set()
    for extra in ((), ("--14b",)):
        result, _ = dry_run(*extra, "plain", "memory", "tools", "tools_memory")
        dirs |= set(RUN_DIR.findall(result.stdout))
    return dirs


def test_the_run_folders_setup_md_analyzes_are_exactly_the_ones_submit_poker_writes():
    named = {word for command in poker_commands() if "scripts/analyze_poker.py" in command
             for word in command if RUN_DIR.fullmatch(word)}

    assert len(submitted_run_dirs()) == 32
    assert named == submitted_run_dirs()


def flag_args(command, flag):
    """The words after flag up to the next --option."""
    at = command.index(flag) + 1
    end = next((i for i in range(at, len(command)) if command[i].startswith("--")), len(command))
    return command[at:end]


def test_each_setup_family_gets_one_holm_over_its_three_leak_bot_compares_and_never_the_control():
    compares = {flag_args(c, "--out")[0]: tuple(flag_args(c, "--compare")) for c in poker_commands()
                if "--compare" in c}
    holms = [[compares[out] for out in flag_args(c, "--holm")] for c in poker_commands() if "--holm" in c]

    expected = [sorted((f"results/poker_runs/{model}/{a}/{bot}", f"results/poker_runs/{model}/{b}/{bot}")
                       for bot in ("calling_station", "maniac", "rock"))
                for model in ("qwen2.5-7b", "qwen2.5-14b") for a, b in (("plain", "memory"), ("tools", "tools_memory"))]
    assert sorted(sorted(pairs) for pairs in holms) == sorted(expected)


def test_every_run_folder_submit_poker_writes_is_drawn_by_a_figures_command_with_its_own_out_folder():
    plots = [c for c in poker_commands() if "scripts/plot_poker.py" in c]
    drawn = {word for command in plots for word in command if RUN_DIR.fullmatch(word)}
    outs = [flag_args(command, "--out")[0] for command in plots]

    assert drawn == submitted_run_dirs()
    assert len(set(outs)) == len(outs)


def test_the_poker_copy_back_packs_every_run_folder_and_analysis_output_and_prints_its_scp_line():
    commands = poker_commands()
    tars = [c for c in commands if c[:2] == ["tar", "czf"]]
    packed = [path for tar in tars for path in tar[3:]]
    outs = {flag_args(c, "--out")[0] for c in commands
            if "scripts/analyze_poker.py" in c or "scripts/plot_poker.py" in c}

    def is_packed(path):
        return any(path == root or path.startswith(root + "/") for root in packed)

    assert tars
    assert all(is_packed(path) for path in submitted_run_dirs() | outs)
    scp_lines = [" ".join(c) for c in commands if c[:2] == ["echo", '"scp']]
    for tar in tars:
        assert any(f"$PWD/{tar[2]} ~/Desktop/projects/llm-casino-harness/" in line for line in scp_lines), tar[2]


def test_the_poker_commands_in_setup_md_have_no_placeholders_to_fill_in():
    assert [c for c in poker_commands() if re.search(r"<[a-z_]+>", " ".join(c))] == []
