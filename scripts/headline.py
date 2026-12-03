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
    --poker-summary-dir, --poker-holm-dir   the 7b plain/memory summary.json and holm.json, when
                                          they are not in --poker-dir (e.g. the Mac pilot's
                                          results/poker_pilot_mac/pilot2/v3/analysis/ and holm/)

Every poker comparison.json and holm.json must record metrics_version == METRICS_VERSION
(analysis/poker_metrics.py, now poker-metrics-v3). One from another version, or with none
recorded, stops it with exit 1 and names the file: re-run analyze_poker.py --compare or --holm.

Writes to --out (default results/headline/):
    headline.md      the tables
    headline.json    the same numbers, machine-readable
    blackjack_ev_loss.png/.pdf, poker_exploit_diff.png/.pdf   16:9 slide charts

A missing report, family or file is skipped with a printed note; with no blackjack report and no
poker family at all it exits 2.
"""

import argparse
import json
import sys
from pathlib import Path
from typing import Any, Optional

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT))

from analysis.ablation_report import config_label, model_label  # noqa: E402
from analysis.poker_metrics import METRICS_VERSION  # noqa: E402


class StaleMetrics(Exception):
    """A poker comparison.json or holm.json scored under another metrics version than METRICS_VERSION."""


def _check_metrics_version(path: Path, data: dict[str, Any], rerun: str) -> None:
    version = data.get("metrics_version")
    if version != METRICS_VERSION:
        raise StaleMetrics(f"{path} is from {version or 'no recorded metrics version'}, not {METRICS_VERSION}; "
                           f"re-run analyze_poker.py {rerun}")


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
    # The report drops a config it could not compare (e.g. a stack differing from its baseline's)
    # and says why only in its notes: carry them, and its missing runs, into ours.
    notes += [f"blackjack report: {note}" for note in report.get("notes", [])]
    notes += [f"blackjack report: missing run {e['model']} {e['config']} {e['kind']} "
              f"(expected {e['expected_folder']})" for e in report.get("missing", [])]
    return {"source": str(source), "label": report.get("label"), "rows": rows, "notes": report.get("notes", [])}


def blackjack_markdown(bj: dict[str, Any]) -> list[str]:
    lines = ["## Blackjack: EV loss vs baseline", "",
             "| Model | Config | Kind | EV loss | Baseline EV loss | ΔEV loss [95% CI] | Δ acc pp [95% CI] | p Holm (acc) |",
             "|---|---|---|---|---|---|---|---|"]
    for r in bj["rows"]:
        lines.append(
            f"| {model_label(r['model'])} | {config_label(r['config'])} | {r['kind']} | "
            f"{_units(r['config_ev_loss'])} | {_units(r['baseline_ev_loss'])} | "
            f"{_ci(r['ev_loss_change'], r['ev_loss_change_ci'], lambda v: _units(v, signed=True))} | "
            f"{_ci(r['accuracy_difference'], r['accuracy_difference_ci'], _pp)} | {_p(r['p_holm'])} |")
    lines += ["", f"Source: `{bj['source']}` (EV loss in units per 1-unit bet, per paired first decision; "
                  "ΔEV loss = config minus baseline, lower is better; p Holm (acc) is the first-decision "
                  "accuracy test's, Holm-adjusted, not a test of the EV change).", ""]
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
            _check_metrics_version(path, comparison, "--compare")
            compares[bot] = (path, comparison)
    if not any(bot in compares for bot in LEAK_BOTS):
        notes.append(f"poker {name}: no {family['root'] / (family['prefix'] + '<bot>')}/comparison.json, skipped")
        return None

    holm_path = family["holm_dir"] / "holm.json"
    holm = _read_json(holm_path)
    if holm is not None:
        _check_metrics_version(holm_path, holm, "--holm")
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
        p_holm = holm_rows.get(bot, {}).get("p_holm")
        if bot in holm_rows and holm_rows[bot].get("difference") != exploit["difference"]:
            # holm.json was made from another compare than this one: its p is not this diff's
            p_holm = None
            notes.append(f"poker {name}: {holm_path} has a different {bot} exploit difference than {path}, "
                         f"so no p Holm for {bot}; re-run analyze_poker.py --holm on the current compares")
        rows.append({
            "bot": bot, "a_rate": exploit["before"], "b_rate": exploit["after"],
            "difference": exploit["difference"], "low": exploit["low"], "high": exploit["high"],
            "p": exploit["p"], "pairs": exploit["pairs"], "p_holm": p_holm,
            "source": str(path),
        })
    control = None
    if CONTROL in compares:
        path, comparison = compares[CONTROL]
        control = {
            "bb_per_100_difference": comparison["bb_per_100_difference"],
            "bootstrap_low": comparison.get("bootstrap_low"), "bootstrap_high": comparison.get("bootstrap_high"),
            "bootstrap_p": comparison.get("bootstrap_p"), "pairs": comparison["pairs"],
            "habits": {habit: {key: diff[key] for key in ("difference", "low", "high", "p", "pairs")}
                       for habit, diff in comparison.get("habits", {}).items() if diff.get("difference") is not None},
            "habits_correction": comparison.get("habits_correction"), "source": str(path),
        }
    else:
        notes.append(f"poker {name}: no compare for the control, no control line")
    return {
        "name": name, "model": family["model"], "setups": family["setups"], "rows": rows, "control": control,
        "holm": {"source": str(holm_path), "partial": holm.get("partial", False), "m": holm.get("m"),
                 "bots": [row["bot"] for row in holm["rows"]]} if holm else None,
    }


def _and(words: list[str]) -> str:
    return words[0] if len(words) == 1 else f"{', '.join(words[:-1])} and {words[-1]}"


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
        holm_bots = fam["holm"]["bots"]
        left_out = [r["bot"] for r in fam["rows"] if r["bot"] not in holm_bots]
        sentence = (f"Holm is partial (m = {fam['holm']['m']}): corrected over "
                    f"{_and([BOT_LABELS.get(bot, bot) for bot in holm_bots])} only")
        if left_out:
            sentence += (f"; {_and([BOT_LABELS.get(bot, bot) for bot in left_out])} "
                         f"{'was' if len(left_out) == 1 else 'were'} not in the Holm set, so "
                         f"{'it has' if len(left_out) == 1 else 'they have'} no p Holm")
        lines.append(sentence + ".")
    control = fam["control"]
    if control:
        bb = control["bb_per_100_difference"]
        habits = "; ".join(f"{habit} {_ci(d['difference'], [d['low'], d['high']], _pp)} pp (p {_p(d['p'])})"
                           for habit, d in control["habits"].items())
        low, high = control["bootstrap_low"], control["bootstrap_high"]
        interval = (f"[{low:+.1f}, {high:+.1f}] (paired bootstrap 95% CI, " if low is not None and high is not None
                    else f"[{bb['low']:+.1f}, {bb['high']:+.1f}] (±1.96 SE, ")
        lines += ["", f"Control (no habit to exploit), {b} minus {a} over {control['pairs']} seed pairs: "
                      f"bb/100 {bb['mean']:+.1f} {interval}"
                      f"bootstrap p {_p(control['bootstrap_p'])}); habits, {control['habits_correction']}: "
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


# --- charts ------------------------------------------------------------------------

SLIDE_SIZE_IN = (13.333, 7.5)  # 16:9
SLIDE_DPI = 150
MODEL_COLORS = {"qwen2.5:7b": "#2a78d6", "qwen2.5:14b": "#eb6834"}  # analysis/ablation_charts.py's first two hues


def _slide_style():
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    from analysis.ablation_charts import AXIS, INK, INK_2, STYLE

    plt.rcParams.update({**STYLE, "font.size": 18, "axes.titlesize": 20, "axes.labelsize": 18,
                         "xtick.labelsize": 16, "ytick.labelsize": 17, "legend.fontsize": 16,
                         "axes.edgecolor": AXIS, "axes.labelcolor": INK, "xtick.color": INK_2,
                         "ytick.color": INK_2})
    return plt


def _save_slide(plt, fig, out: Path, stem: str) -> list[str]:
    files = [f"{stem}.png", f"{stem}.pdf"]
    for name in files:
        fig.savefig(out / name, dpi=SLIDE_DPI)  # no bbox_inches="tight": keep the exact 16:9 canvas
    plt.close(fig)
    return files


def blackjack_chart(bj: dict[str, Any], out: Path) -> dict[str, Any]:
    """ΔEV loss vs baseline with its 95% CI, one panel per kind, a row per config, a color per model."""
    plt = _slide_style()
    from analysis.ablation_charts import GRID, INK, INK_2

    kinds = [kind for kind in ("natural", "scenario") if any(r["kind"] == kind for r in bj["rows"])]
    models = [m for m in MODEL_COLORS if any(r["model"] == m for r in bj["rows"])]
    models += sorted({r["model"] for r in bj["rows"]} - set(models))
    configs = [c for c in dict.fromkeys(r["config"] for r in bj["rows"])]
    fig, axes = plt.subplots(1, len(kinds), figsize=SLIDE_SIZE_IN, sharey=True, squeeze=False,
                             layout="constrained")
    offsets = {m: (i - (len(models) - 1) / 2) * 0.28 for i, m in enumerate(models)}
    for ax, kind in zip(axes[0], kinds):
        ax.axvline(0, color=INK_2, linewidth=1.2)
        for r in bj["rows"]:
            if r["kind"] != kind:
                continue
            y = configs.index(r["config"]) + offsets[r["model"]]
            low, high = r["ev_loss_change_ci"]
            color = MODEL_COLORS.get(r["model"], INK_2)
            if low is not None:
                ax.plot([low, high], [y, y], color=color, linewidth=3, solid_capstyle="round")
            ax.plot(r["ev_loss_change"], y, "o", color=color, markersize=13, markeredgecolor="white",
                    markeredgewidth=2)
            ax.annotate(f"{r['ev_loss_change']:+.3f}", (high if high is not None else r["ev_loss_change"], y),
                        xytext=(10, 0), textcoords="offset points", va="center", fontsize=15, color=INK)
        ax.set_title(f"{kind.capitalize()} hands", loc="left", color=INK)
        ax.set_xlabel("ΔEV loss vs baseline (units per bet; < 0 is better)")
        ax.grid(axis="x", color=GRID, linewidth=1)
        ax.set_axisbelow(True)
        ax.margins(x=0.25)
    axes[0][0].set_yticks(range(len(configs)), [config_label(c) for c in configs])
    axes[0][0].set_ylim(len(configs) - 0.5, -0.5)
    if len(models) > 1:
        from matplotlib.lines import Line2D

        fig.legend(handles=[Line2D([], [], color=MODEL_COLORS.get(m, INK_2), marker="o", markersize=12,
                                   linewidth=3, label=model_label(m)) for m in models],
                   loc="outside upper right", ncol=len(models), frameon=False)
    fig.suptitle("Blackjack: change in EV loss per configuration, 95% CI", x=0.01, ha="left",
                 fontweight="bold", fontsize=22, color=INK)
    return {"files": _save_slide(plt, fig, out, "blackjack_ev_loss"), "panels": kinds}


def poker_chart(families: list[dict[str, Any]], out: Path) -> dict[str, Any]:
    """Exploit-rate difference (memory minus no memory) per leak bot with its 95% CI and Holm p,
    one panel per family."""
    plt = _slide_style()
    from analysis.ablation_charts import GRID, INK, INK_2
    from analysis.poker_figures import SETUP_COLORS

    fig, axes = plt.subplots(1, len(families), figsize=SLIDE_SIZE_IN, sharey=True, squeeze=False,
                             layout="constrained")
    for ax, fam in zip(axes[0], families):
        color = SETUP_COLORS.get(fam["setups"][1], INK_2)
        ax.axhline(0, color=INK_2, linewidth=1.2)
        bots = [r["bot"] for r in fam["rows"]]
        for x, r in enumerate(fam["rows"]):
            if r["low"] is not None:
                ax.plot([x, x], [100 * r["low"], 100 * r["high"]], color=color, linewidth=3,
                        solid_capstyle="round")
            if r["difference"] is None:
                continue
            ax.plot(x, 100 * r["difference"], "o", color=color, markersize=14, markeredgecolor="white",
                    markeredgewidth=2)
            top = 100 * (r["high"] if r["high"] is not None else r["difference"])
            ax.annotate(f"{100 * r['difference']:+.1f} pp\nHolm p {_p(r['p_holm'])}", (x, top),
                        xytext=(0, 10), textcoords="offset points", ha="center", va="bottom", fontsize=15,
                        color=INK)
        ax.set_xticks(range(len(bots)), [BOT_LABELS.get(b, b).replace(" ", "\n") for b in bots])
        ax.set_xlim(-0.6, len(bots) - 0.4)
        a, b = (SETUP_LABELS.get(s, s) for s in fam["setups"])
        ax.set_title(f"{model_label(fam['model'])}\n{a.lower()} → {b.lower()}", loc="left", color=INK,
                     fontsize=17)
        ax.grid(axis="y", color=GRID, linewidth=1)
        ax.set_axisbelow(True)
        ax.margins(y=0.3)
    axes[0][0].set_ylabel("Exploit-rate difference (pp)")
    fig.suptitle("Poker: does memory raise the exploit rate? 95% CI, Holm-adjusted p", x=0.01, ha="left",
                 fontweight="bold", fontsize=22, color=INK)
    return {"files": _save_slide(plt, fig, out, "poker_exploit_diff"), "panels": [f["name"] for f in families]}


# --- main --------------------------------------------------------------------------


def main(argv: Optional[list[str]] = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--blackjack-dir", type=Path, default=Path("results/blackjack"),
                        help="the ablation report's folder, with report.json (default: %(default)s)")
    parser.add_argument("--poker-dir", type=Path, default=Path("results/poker"),
                        help="7b poker analysis root (default: %(default)s)")
    parser.add_argument("--poker-14b-dir", type=Path, default=Path("results/poker_qwen2.5-14b"),
                        help="14b poker analysis root (default: %(default)s)")
    parser.add_argument("--poker-summary-dir", type=Path, default=None,
                        help="where the 7b plain/memory summary.json is, if not in --poker-dir")
    parser.add_argument("--poker-holm-dir", type=Path, default=None,
                        help="where the 7b plain/memory holm.json is, if not in --poker-dir")
    parser.add_argument("--out", type=Path, default=Path("results/headline"),
                        help="output folder (default: %(default)s)")
    args = parser.parse_args(argv)

    notes: list[str] = []
    bj = blackjack_numbers(args.blackjack_dir, notes)
    families, memory = [], []
    for spec in poker_families(args.poker_dir, args.poker_14b_dir, args.poker_summary_dir, args.poker_holm_dir):
        try:
            fam = family_numbers(spec, notes)
        except StaleMetrics as error:
            print(f"refusing to report: {error}", file=sys.stderr)
            return 1
        if fam:
            families.append(fam)
        memory += memory_numbers(spec, fam is not None, notes)

    for note in notes:
        print(f"note: {note}")
    if bj is None and not families:
        print(f"nothing to report: no blackjack report in {args.blackjack_dir} and no poker compares in "
              f"{args.poker_dir} or {args.poker_14b_dir}", file=sys.stderr)
        return 2

    args.out.mkdir(parents=True, exist_ok=True)
    charts: dict[str, Any] = {}
    lines = ["# Headline numbers", ""]
    if bj:
        lines += blackjack_markdown(bj)
        if bj["rows"]:
            charts["blackjack_ev_loss"] = blackjack_chart(bj, args.out)
            lines += ["![Blackjack ΔEV loss by config](blackjack_ev_loss.png)", ""]
    for fam in families:
        lines += family_markdown(fam)
    if families:
        charts["poker_exploit_diff"] = poker_chart(families, args.out)
        lines += ["![Poker exploit-rate difference per bot](poker_exploit_diff.png)", ""]
    if memory:
        lines += memory_markdown(memory)
    if notes:
        lines += ["## Notes", "", "Left out or incomplete, and why:", "", *(f"- {note}" for note in notes), ""]
    (args.out / "headline.md").write_text("\n".join(lines), encoding="utf-8")
    data = {"blackjack": bj, "poker": {"families": families} if families else None, "memory": memory,
            "charts": charts, "notes": notes}
    (args.out / "headline.json").write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
    print(f"wrote {args.out / 'headline.md'}, headline.json and {sum(len(c['files']) for c in charts.values())} "
          f"chart files to {args.out}/")
    return 0


if __name__ == "__main__":
    sys.exit(main())
