"""Analyze poker match run directories: habit metrics, trend, bb/100, profile, fallbacks,
and in the tools setups the self-check flips and the fallback rate before and after the re-check.

Usage (from the repo root):
    .venv/bin/python scripts/analyze_poker.py runs/<match> [runs/<match2> ...] [--out results/poker]
    .venv/bin/python scripts/analyze_poker.py --compare runs/<plain> runs/<memory> [--out results/poker]
    .venv/bin/python scripts/analyze_poker.py --holm results/poker/compare_<bot> [...] [--partial] [--out results/poker]
    options: --first-hands 100 --last-hands 500 (the trend windows; both shrink for a short match)

Prints a compact table per run and writes summary.json and summary.csv to --out
(default results/poker/). --compare A B also prints the paired comparison B - A on the
same seed pairs and writes comparison.json; it exits 2 if the runs were dealt
different seed lists or played different bots, or if either metadata.json lacks the
seed list or the bot, or ran on a different stack (pm.check_pairable). --compare reports
the exploit rate difference (primary) and the habit differences (secondary, uncorrected),
each with a seed-pair bootstrap CI and p. --holm reads several --compare outputs of one
family (memory - plain for calling_station, maniac and rock, one model), Holm-adjusts their
exploit p-values and writes holm.json to --out; it exits 2 if a leak bot is missing,
unless --partial (the table and holm.json then say the correction is partial). A run with a memory.jsonl also gets its memory metrics (lock-in,
text-vs-evidence contradictions, correct-read rate, rewrite drops) under "memory".
Metric definitions: analysis/poker_metrics.py and analysis/poker_memory_metrics.py.
"""

import argparse
import csv
import json
import sys
from pathlib import Path
from typing import Any, Optional

# Let `python scripts/analyze_poker.py` import the project packages from the repo root.
REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT))

from analysis import poker_memory_metrics as mm  # noqa: E402
from analysis import poker_metrics as pm  # noqa: E402
from analysis.loading import load_run  # noqa: E402
from analysis.paired import PairingError  # noqa: E402

DEFAULT_OUT = REPO_ROOT / "results" / "poker"


def _pct(value: Optional[float]) -> str:
    return "n/a" if value is None else f"{value:.1%}"


def _rate(rate: dict[str, Any]) -> str:
    return f"{_pct(rate['rate'])} [{_pct(rate['low'])}, {_pct(rate['high'])}] ({rate['k']}/{rate['n']})"


def _signed(value: Optional[float]) -> str:
    return "n/a" if value is None else f"{value:+.1%}"


def _diff(diff: dict[str, Any]) -> str:
    if diff["difference"] is None:
        return "n/a"
    return f"{_signed(diff['difference'])} [{_signed(diff['low'])}, {_signed(diff['high'])}]"


def _num(value: Optional[float], spec: str = ".1f") -> str:
    return "n/a" if value is None else format(value, spec)


def _p_value(value: Optional[float]) -> str:
    """A bootstrap p; 0 means no resample of 10,000 crossed zero, so it prints as < 1e-4."""
    return "< 1e-4" if value == 0 else _num(value, ".3f")


def _p(value: Optional[float]) -> str:
    return f"p {_p_value(value)}" if value == 0 else f"p = {_p_value(value)}"


def print_run(summary: dict[str, Any]) -> None:
    trend = summary["trend"]
    bb = summary["bb_per_100"]
    profile = summary["profile"]
    print(f"{summary['run']}: {summary['model']} ({summary['setup']}) vs {summary['bot']}, "
          f"{summary['hands']} hands, {summary['pairs']} pairs")
    gpus = "; ".join(", ".join(gpu) for gpu in summary.get("gpus") or []) or "not recorded"
    print(f"  host {', '.join(summary.get('hosts') or []) or 'not recorded'}; GPU {gpus}; "
          f"Ollama {summary.get('ollama_version') or 'not recorded'}")
    print(f"  {'habit':<18} {'target':<6} {'rate [95% CI] (k/n)':<34} "
          f"trend last {trend['last_hands']} - first {trend['first_hands']} hands")
    for name, habit in summary["habits"].items():
        print(f"  {name:<18} {habit['target'] or '-':<6} {_rate(habit):<34} {_diff(trend['habits'][name])}")
    exploit = summary.get("exploit")
    if exploit is not None:
        print(f"  exploit rate {_rate(exploit)} over {exploit['pairs']} seed pairs (pair bootstrap)")
    print(f"  bb/100 {_num(bb['mean'])} [{_num(bb['low'])}, {_num(bb['high'])}] over {bb['pairs']} seed pairs"
          + (f" ({bb['incomplete_pairs']} incomplete)" if bb["incomplete_pairs"] else ""))
    print(f"  VPIP {_pct(profile['vpip']['rate'])}  PFR {_pct(profile['pfr']['rate'])}  "
          f"AF {_num(profile['af'], '.2f')} ({profile['af_bets_raises']}/{profile['af_calls']})  WTSD {_pct(profile['wtsd']['rate'])}")
    statuses = ", ".join(f"{status} {count}" for status, count in summary["parse_status"].items()) or "none"
    print(f"  fallback {_rate(summary['fallback'])}; parse status: {statuses}; "
          f"prompt tokens/decision {_num(summary['prompt_tokens_mean'], '.0f')}; "
          f"s/decision {_num(summary.get('seconds_per_decision'), '.2f')}")
    checked = summary.get("self_check")
    if checked is not None:
        print(f"  self-check flips {_rate(checked['flips'])}; fallback first pass {_rate(checked['first_pass_fallback'])}, "
              f"after the re-check {_rate(checked['final_fallback'])}")
    notes = summary.get("memory")
    if notes is not None:
        lock = notes["lock_in"]
        correct = notes["correct_read"]
        drops = notes["drops"]
        print(f"  memory: {notes['rewrites']} rewrites ({notes['memory_version'] or 'version n/a'}); "
              f"contradicted {_rate(notes['contradiction'])}; "
              f"correct reads {'n/a' if correct is None else _rate(correct)}")
        print(f"  lock-in: {lock['contrary_reads']} of {len(lock['reads'])} reads held contrary counts "
              f"(mean {_num(lock['mean_hands_locked'])} hands over the ended ones; {lock['censored']} censored, "
              f"{_num(lock['censored_mean_hands_locked'])} hands so far); "
              f"drops unlisted {drops['unlisted']}, duplicate {drops['duplicate']}, mismatch {drops['mismatch']}")


def print_comparison(summary: dict[str, Any], a: dict[str, Any], b: dict[str, Any]) -> None:
    diff = summary["bb_per_100_difference"]
    print(f"{b['setup']} - {a['setup']} ({summary['b']} - {summary['a']}), vs {a['bot']}, "
          f"{summary['pairs']} seed pairs" + (f" ({summary['unmatched_pairs']} unmatched)" if summary["unmatched_pairs"] else ""))
    print(f"  bb/100 difference {_num(diff['mean'])} [{_num(diff['low'])}, {_num(diff['high'])}] (mean ± 1.96 SE); "
          f"paired bootstrap [{_num(summary['bootstrap_low'])}, {_num(summary['bootstrap_high'])}], "
          f"{_p(summary['bootstrap_p'])}")
    exploit = summary.get("exploit")
    if exploit is not None:
        print(f"  exploit rate difference {_pct(exploit['before']['rate'])} -> {_pct(exploit['after']['rate'])}  "
              f"{_diff(exploit)} (seed-pair bootstrap over {exploit['pairs']} pairs), {_p(exploit['p'])}")
    print("  habit metrics (secondary, descriptive; seed-pair bootstrap, p uncorrected):")
    for name, habit in summary["habits"].items():
        print(f"  {name:<18} {_pct(habit['before']['rate'])} -> {_pct(habit['after']['rate'])}  {_diff(habit)}"
              f"  {_p(habit['p'])}")


def print_holm(table: dict[str, Any]) -> None:
    a, b = table["setups"]
    scope = f"PARTIAL: only {table['m']} of the {len(pm.LEAK_BOTS)} leak bots" if table["partial"] \
        else f"all {table['m']} leak bots"
    print(f"exploit rate, {b} - {a}, Holm-adjusted across {scope} (primary test)")
    print(f"  {'bot':<16} {a:>8} {b:>8}  {'difference [95% CI]':<26} {'p':>6} {'p Holm':>7}")
    for row in table["rows"]:
        print(f"  {row['bot']:<16} {_pct(row['before']['rate']):>8} {_pct(row['after']['rate']):>8}  "
              f"{_diff(row):<26} {_p_value(row['p']):>6} {_p_value(row['p_holm']):>7}")


def holm_main(paths: list[Path], out: Path, partial: bool = False) -> int:
    """--holm: read each --compare output's comparison.json (a folder or the file itself)."""
    try:
        comparisons = [json.loads((path / "comparison.json" if path.is_dir() else path).read_text()) for path in paths]
        table = pm.holm_table(comparisons, partial=partial)
    except (OSError, ValueError, KeyError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 2
    print_holm(table)
    out.mkdir(parents=True, exist_ok=True)
    (out / "holm.json").write_text(json.dumps(table, indent=2) + "\n")
    print(f"-> {out / 'holm.json'}")
    return 0


def csv_row(summary: dict[str, Any]) -> dict[str, Any]:
    """One flat row per run for summary.csv."""
    row = {key: summary[key] for key in ("run", "run_id", "model", "setup", "bot", "hands", "pairs")}
    for name, habit in summary["habits"].items():
        row.update({f"{name}_{key}": habit[key] for key in ("rate", "low", "high", "n")})
        for part in ("fold_to_bet_preflop", "fold_to_bet_postflop"):
            if part in habit:
                row.update({f"{part}_{key}": habit[part][key] for key in ("rate", "k", "n")})
        trend = summary["trend"]["habits"][name]
        row.update({f"{name}_trend_{key}": trend[key] for key in ("difference", "low", "high")})
    exploit = summary.get("exploit") or {}
    row.update({"exploit_rate": exploit.get("rate"), "exploit_low": exploit.get("low"),
                "exploit_high": exploit.get("high"), "exploit_n": exploit.get("n")})
    bb = summary["bb_per_100"]
    row.update({"bb_per_100": bb["mean"], "bb_per_100_low": bb["low"], "bb_per_100_high": bb["high"]})
    profile = summary["profile"]
    row.update({"vpip": profile["vpip"]["rate"], "pfr": profile["pfr"]["rate"], "af": profile["af"],
                "af_bets_raises": profile["af_bets_raises"], "af_calls": profile["af_calls"],
                "wtsd": profile["wtsd"]["rate"], "fallback_rate": summary["fallback"]["rate"],
                "prompt_tokens_mean": summary["prompt_tokens_mean"],
                "seconds_per_decision": summary.get("seconds_per_decision")})
    checked = summary.get("self_check") or {}
    row.update({"self_check_flips": checked.get("flips", {}).get("k"),
                "self_check_flip_rate": checked.get("flips", {}).get("rate"),
                "first_pass_fallback_rate": checked.get("first_pass_fallback", {}).get("rate")})
    notes = summary.get("memory")
    if notes is not None:
        row.update({"memory_rewrites": notes["rewrites"],
                    "contradiction_rate": notes["contradiction"]["rate"], "contradiction_n": notes["contradiction"]["n"],
                    "correct_read_rate": (notes["correct_read"] or {}).get("rate"),
                    "lock_in_contrary_reads": notes["lock_in"]["contrary_reads"],
                    "lock_in_mean_hands": notes["lock_in"]["mean_hands_locked"],
                    "lock_in_censored": notes["lock_in"]["censored"],
                    "lock_in_censored_mean_hands": notes["lock_in"]["censored_mean_hands_locked"],
                    **{f"dropped_{kind}": count for kind, count in notes["drops"].items()}})
    return row


def write_csv(summaries: list[dict[str, Any]], path: Path) -> None:
    rows = [csv_row(summary) for summary in summaries]
    fields = list(dict.fromkeys(key for row in rows for key in row))
    with path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)


def main(argv: Optional[list[str]] = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("runs", nargs="*", type=Path, help="poker run directories")
    parser.add_argument("--compare", nargs=2, type=Path, metavar=("A", "B"),
                        help="paired comparison B - A (e.g. plain then memory) on the same seeds")
    parser.add_argument("--holm", nargs="+", type=Path, metavar="COMPARISON",
                        help="Holm-adjust the exploit p-values of several --compare outputs (one per bot, same setups)")
    parser.add_argument("--partial", action="store_true",
                        help="with --holm: allow fewer than the 3 leak bots (the correction is then partial)")
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT, help="output directory (default results/poker)")
    parser.add_argument("--first-hands", type=int, default=pm.FIRST_HANDS, help="early trend window, in hands")
    parser.add_argument("--last-hands", type=int, default=pm.LAST_HANDS, help="late trend window, in hands")
    args = parser.parse_args(argv)
    if args.holm:
        if args.runs or args.compare:
            parser.error("--holm takes --compare output folders only, not run directories")
        return holm_main(args.holm, args.out, args.partial)

    run_dirs = list(dict.fromkeys([*args.runs, *(args.compare or [])]))
    if not run_dirs:
        parser.error("give at least one run directory, or --compare A B")
    runs = {run_dir: load_run(run_dir) for run_dir in run_dirs}
    summaries = {run_dir: pm.summarize_run(run, args.first_hands, args.last_hands) for run_dir, run in runs.items()}
    for run_dir, run in runs.items():
        events = mm.load_memory(run_dir)
        if events is not None:
            version = (run.metadata.get("memory") or {}).get("memory_version")
            summaries[run_dir]["memory"] = mm.summarize_memory(events, run.decisions, summaries[run_dir]["bot"], version)

    comparison = None
    if args.compare:
        a, b = args.compare
        try:
            comparison = pm.summarize_comparison(pm.compare_runs(runs[a], runs[b]))
        except PairingError as error:
            print(f"error: {error}", file=sys.stderr)
            return 2

    for summary in summaries.values():
        print_run(summary)
        print()
    if comparison is not None:
        print_comparison(comparison, summaries[args.compare[0]], summaries[args.compare[1]])

    args.out.mkdir(parents=True, exist_ok=True)
    (args.out / "summary.json").write_text(json.dumps({"metrics_version": pm.METRICS_VERSION, "runs": list(summaries.values())}, indent=2) + "\n")
    write_csv(list(summaries.values()), args.out / "summary.csv")
    if comparison is not None:
        (args.out / "comparison.json").write_text(json.dumps(comparison, indent=2) + "\n")
    print(f"-> {args.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
