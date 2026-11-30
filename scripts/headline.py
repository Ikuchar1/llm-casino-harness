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

    lines = ["# Headline numbers", ""]
    if bj:
        lines += blackjack_markdown(bj)
    args.out.mkdir(parents=True, exist_ok=True)
    (args.out / "headline.md").write_text("\n".join(lines), encoding="utf-8")
    data = {"blackjack": bj, "notes": notes}
    (args.out / "headline.json").write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
    for note in notes:
        print(f"note: {note}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
