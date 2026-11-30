"""The presentation's headline numbers and charts, read from the analysis outputs that already exist.

Usage (on the Mac, from the repo root, after the HCC results are copied back and unpacked):
    python scripts/headline.py                       # results/blackjack, results/poker, ... -> results/headline/

It never recomputes a statistic: every number is copied from a file that scripts/ablation_report.py
or scripts/analyze_poker.py wrote, and headline.md names that file under each table.

Reads:
    --blackjack-dir (results/blackjack)   report.json of scripts/ablation_report.py
    --poker-dir (results/poker)           7b: compare_<bot>/, compare_tools_<bot>/, summary.json and
                                          holm.json (plain vs memory), tools/summary.json and
                                          tools/holm.json (tools vs tools_memory)
    --poker-14b-dir (results/poker_qwen2.5-14b)   the same layout for qwen2.5:14b

Writes to --out (default results/headline/):
    headline.md      the tables
    headline.json    the same numbers, machine-readable
"""

import argparse
import json
import sys
from pathlib import Path
from typing import Any, Optional

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT))

from analysis.ablation_report import config_label, model_label  # noqa: E402


def _read_json(path: Path) -> Optional[dict[str, Any]]:
    if not path.is_file():
        return None
    return json.loads(path.read_text(encoding="utf-8"))


def _units(value: Optional[float], signed: bool = False) -> str:
    if value is None:
        return "n/a"
    return f"{value:+.3f}" if signed else f"{value:.3f}"


def _pp(value: Optional[float]) -> str:
    return "n/a" if value is None else f"{100 * value:+.1f}"


def _p(value: Optional[float]) -> str:
    if value is None:
        return "n/a"
    return "<0.001" if value < 0.001 else f"{value:.3f}"


def _ci(value: Optional[float], ci: Optional[list], fmt) -> str:
    if value is None or not ci or ci[0] is None:
        return fmt(value)
    return f"{fmt(value)} [{fmt(ci[0])}, {fmt(ci[1])}]"


# --- blackjack ---------------------------------------------------------------------


def blackjack_numbers(blackjack_dir: Path, notes: list[str]) -> Optional[dict[str, Any]]:
    source = blackjack_dir / "report.json"
    report = _read_json(source)
    if report is None:
        notes.append(f"blackjack: no {source}, skipped")
        return None
    rows = []
    for model in report["models"]:
        for config in report["configs"]:
            if config == "baseline":
                continue
            for kind in ("natural", "scenario"):
                numbers = report["results"].get(model, {}).get(config, {}).get(kind)
                c = numbers and numbers.get("comparison")
                if not c:
                    continue
                rows.append({
                    "model": model, "config": config, "kind": kind,
                    "config_ev_loss": c["config_ev_loss"], "baseline_ev_loss": c["baseline_ev_loss"],
                    "ev_loss_change": c["ev_loss_change"], "ev_loss_change_ci": c["ev_loss_change_ci"],
                    "accuracy_difference": c["difference"], "accuracy_difference_ci": c["difference_ci"],
                    "p_holm": c["p_holm"], "pairs": c["n"], "source": str(source),
                })
    return {"source": str(source), "label": report.get("label"), "rows": rows, "notes": report.get("notes", [])}


def blackjack_markdown(bj: dict[str, Any]) -> list[str]:
    lines = ["## Blackjack: EV loss vs baseline", "",
             "| Model | Config | Kind | EV loss | Baseline EV loss | ΔEV loss [95% CI] | Δ acc pp [95% CI] | p Holm |",
             "|---|---|---|---|---|---|---|---|"]
    for r in bj["rows"]:
        lines.append(
            f"| {model_label(r['model'])} | {config_label(r['config'])} | {r['kind']} | "
            f"{_units(r['config_ev_loss'])} | {_units(r['baseline_ev_loss'])} | "
            f"{_ci(r['ev_loss_change'], r['ev_loss_change_ci'], lambda v: _units(v, signed=True))} | "
            f"{_ci(r['accuracy_difference'], r['accuracy_difference_ci'], _pp)} | {_p(r['p_holm'])} |")
    lines += ["", f"Source: `{bj['source']}` (EV loss in units per 1-unit bet, per paired first decision; "
                  "ΔEV loss = config minus baseline, lower is better).", ""]
    return lines


# --- poker -------------------------------------------------------------------------

LEAK_BOTS = ("calling_station", "maniac", "rock")
CONTROL = "control"
BOT_LABELS = {"calling_station": "Calling station", "maniac": "Maniac", "rock": "Rock", "control": "Control"}
SETUP_LABELS = {"plain": "Plain", "memory": "Memory", "tools": "Tools", "tools_memory": "Tools + memory"}


def poker_families(poker_dir: Path, poker_14b_dir: Path, summary_dir: Optional[Path] = None,
                   holm_dir: Optional[Path] = None) -> list[dict[str, Any]]:
    """The four families of hcc/setup.md: where each one's compares, summary.json and holm.json live."""
    families = []
    for model, root in (("qwen2.5:7b", poker_dir), ("qwen2.5:14b", poker_14b_dir)):
        families.append({"model": model, "setups": ["plain", "memory"], "root": root, "prefix": "compare_",
                         "summary_dir": root, "holm_dir": root})
        families.append({"model": model, "setups": ["tools", "tools_memory"], "root": root,
                         "prefix": "compare_tools_", "summary_dir": root / "tools", "holm_dir": root / "tools"})
    if summary_dir is not None:
        families[0]["summary_dir"] = summary_dir
    if holm_dir is not None:
        families[0]["holm_dir"] = holm_dir
    return families


def family_name(family: dict[str, Any]) -> str:
    a, b = family["setups"]
    return f"{family['model']}, {a} vs {b}"


def family_numbers(family: dict[str, Any], notes: list[str]) -> Optional[dict[str, Any]]:
    name = family_name(family)
    compares = {}
    for bot in (*LEAK_BOTS, CONTROL):
        path = family["root"] / f"{family['prefix']}{bot}" / "comparison.json"
        comparison = _read_json(path)
        if comparison is not None:
            compares[bot] = (path, comparison)
    if not any(bot in compares for bot in LEAK_BOTS):
        notes.append(f"poker {name}: no {family['root'] / (family['prefix'] + '<bot>')}/comparison.json, skipped")
        return None

    holm_path = family["holm_dir"] / "holm.json"
    holm = _read_json(holm_path)
    holm_rows = {row["bot"]: row for row in holm["rows"]} if holm else {}
    if holm is None:
        notes.append(f"poker {name}: no {holm_path}, so no p Holm")

    rows = []
    for bot in LEAK_BOTS:
        if bot not in compares:
            notes.append(f"poker {name}: no compare for {bot} "
                         f"({family['root'] / (family['prefix'] + bot)}/comparison.json), left out")
            continue
        path, comparison = compares[bot]
        exploit = comparison["exploit"]
        rows.append({
            "bot": bot, "a_rate": exploit["before"], "b_rate": exploit["after"],
            "difference": exploit["difference"], "low": exploit["low"], "high": exploit["high"],
            "p": exploit["p"], "pairs": exploit["pairs"], "p_holm": holm_rows.get(bot, {}).get("p_holm"),
            "source": str(path),
        })
    control = None
    if CONTROL in compares:
        path, comparison = compares[CONTROL]
        control = {
            "bb_per_100_difference": comparison["bb_per_100_difference"],
            "bootstrap_p": comparison.get("bootstrap_p"), "pairs": comparison["pairs"],
            "habits": {habit: {key: diff[key] for key in ("difference", "low", "high", "p", "pairs")}
                       for habit, diff in comparison.get("habits", {}).items() if diff.get("difference") is not None},
            "habits_correction": comparison.get("habits_correction"), "source": str(path),
        }
    else:
        notes.append(f"poker {name}: no compare for the control, no control line")
    return {
        "name": name, "model": family["model"], "setups": family["setups"], "rows": rows, "control": control,
        "holm": {"source": str(holm_path), "partial": holm.get("partial", False), "m": holm.get("m")} if holm else None,
    }


def _rate(rate: Optional[dict[str, Any]]) -> str:
    return "n/a" if not rate or rate.get("rate") is None else f"{100 * rate['rate']:.1f}%"


def family_markdown(fam: dict[str, Any]) -> list[str]:
    a, b = (SETUP_LABELS.get(s, s) for s in fam["setups"])
    lines = [f"## Poker: {fam['name']}", "",
             f"| Bot | {a} exploit rate | {b} exploit rate | Diff pp [95% CI] | p | p Holm |",
             "|---|---|---|---|---|---|"]
    for r in fam["rows"]:
        lines.append(f"| {BOT_LABELS.get(r['bot'], r['bot'])} | {_rate(r['a_rate'])} | {_rate(r['b_rate'])} | "
                     f"{_ci(r['difference'], [r['low'], r['high']], _pp)} | {_p(r['p'])} | {_p(r['p_holm'])} |")
    sources = [f"`{r['source']}`" for r in fam["rows"]]
    if fam["holm"]:
        sources.append(f"`{fam['holm']['source']}` (p Holm)")
    lines += ["", f"Diff = {b} minus {a} on the same seed pairs. Sources: {', '.join(sources)}."]
    if fam["holm"] and fam["holm"]["partial"]:
        lines.append(f"Holm is partial (m = {fam['holm']['m']}): only the bots listed, not all three.")
    control = fam["control"]
    if control:
        bb = control["bb_per_100_difference"]
        habits = "; ".join(f"{habit} {_ci(d['difference'], [d['low'], d['high']], _pp)} pp (p {_p(d['p'])})"
                           for habit, d in control["habits"].items())
        lines += ["", f"Control (no habit to exploit), {b} minus {a} over {control['pairs']} seed pairs: "
                      f"bb/100 {bb['mean']:+.1f} [{bb['low']:+.1f}, {bb['high']:+.1f}] "
                      f"(bootstrap p {_p(control['bootstrap_p'])}); habits, {control['habits_correction']}: "
                      f"{habits or 'none measured'}. Source: `{control['source']}`."]
    lines.append("")
    return lines


LOCK_IN_KEYS = ("contrary_reads", "mean_hands_locked", "censored", "censored_mean_hands_locked")
BOT_ORDER = (*LEAK_BOTS, CONTROL)


def memory_numbers(family: dict[str, Any], present: bool, notes: list[str]) -> list[dict[str, Any]]:
    """The memory metrics of the family's memory setup (memory, tools_memory), one row per bot."""
    path = family["summary_dir"] / "summary.json"
    summary = _read_json(path)
    if summary is None:
        if present:
            notes.append(f"poker {family_name(family)}: no {path}, no memory rows")
        return []
    setup = family["setups"][1]
    runs = [run for run in summary["runs"] if run.get("setup") == setup and run.get("memory")]
    runs.sort(key=lambda run: BOT_ORDER.index(run["bot"]) if run["bot"] in BOT_ORDER else len(BOT_ORDER))
    return [{"model": run["model"], "setup": setup, "bot": run["bot"],
             "correct_read": run["memory"]["correct_read"], "contradiction": run["memory"]["contradiction"],
             "lock_in": {key: run["memory"]["lock_in"].get(key) for key in LOCK_IN_KEYS},
             "rewrites": run["memory"].get("rewrites"), "source": str(path)} for run in runs]


def _count(rate: Optional[dict[str, Any]]) -> str:
    if not rate:
        return "n/a"
    if rate.get("rate") is None:
        return f"n/a ({rate['k']}/{rate['n']})"
    return f"{100 * rate['rate']:.1f}% ({rate['k']}/{rate['n']})"


def _hands(value: Optional[float]) -> str:
    return "n/a" if value is None else f"{value:.1f}"


def memory_markdown(rows: list[dict[str, Any]]) -> list[str]:
    lines = ["## Memory: the notes' reads", "",
             "| Model | Setup | Bot | Correct read | Contradicted | Lock-in: contrary reads | "
             "Mean hands locked | Censored |",
             "|---|---|---|---|---|---|---|---|"]
    for r in rows:
        lock = r["lock_in"]
        lines.append(f"| {r['model']} | {r['setup']} | {BOT_LABELS.get(r['bot'], r['bot'])} | "
                     f"{_count(r['correct_read'])} | {_count(r['contradiction'])} | {lock['contrary_reads']} | "
                     f"{_hands(lock['mean_hands_locked'])} | {lock['censored']} |")
    sources = sorted({r["source"] for r in rows})
    lines += ["", "Correct read: share of the model's decisions whose notes held a CONFIRMED read of the bot's "
                  "true habit (n/a for the control). Contradicted: share of reads whose own text points the other "
                  "way from their evidence. Lock-in: reads held while their evidence pointed the other way; mean "
                  "hands locked over those that ended; censored: still held at the last rewrite. "
                  f"Sources: {', '.join(f'`{s}`' for s in sources)}.", ""]
    return lines


# --- main --------------------------------------------------------------------------


def main(argv: Optional[list[str]] = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--blackjack-dir", type=Path, default=Path("results/blackjack"))
    parser.add_argument("--poker-dir", type=Path, default=Path("results/poker"))
    parser.add_argument("--poker-14b-dir", type=Path, default=Path("results/poker_qwen2.5-14b"))
    parser.add_argument("--out", type=Path, default=Path("results/headline"))
    args = parser.parse_args(argv)

    notes: list[str] = []
    bj = blackjack_numbers(args.blackjack_dir, notes)
    families, memory = [], []
    for spec in poker_families(args.poker_dir, args.poker_14b_dir):
        fam = family_numbers(spec, notes)
        if fam:
            families.append(fam)
        memory += memory_numbers(spec, fam is not None, notes)

    lines = ["# Headline numbers", ""]
    if bj:
        lines += blackjack_markdown(bj)
    for fam in families:
        lines += family_markdown(fam)
    if memory:
        lines += memory_markdown(memory)
    args.out.mkdir(parents=True, exist_ok=True)
    (args.out / "headline.md").write_text("\n".join(lines), encoding="utf-8")
    data = {"blackjack": bj, "poker": {"families": families} if families else None, "memory": memory,
            "notes": notes}
    (args.out / "headline.json").write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
    for note in notes:
        print(f"note: {note}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
