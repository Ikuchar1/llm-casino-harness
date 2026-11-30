"""Figures for the poker runs (scripts/plot_poker.py), PNG and PDF, in the ablation charts' style.

One run per (setup, bot); every figure draws the setups it is given, in SETUP_ORDER, so a
set of plain runs only, memory runs only, or all four setups works.

- exploit_by_bot: the exploit rate (poker_metrics.exploit_rate_ci) per leak bot and setup,
  with its seed-pair bootstrap 95% interval.
- exploit_over_match: the exploit rate per block of hands (poker_metrics.block_size), one
  panel per leak bot, a line and 95% band per setup (block_band), each point labelled with
  its block's spot count.
- bb100_by_bot: bb/100 per bot and setup, mean ± 1.96 SE over seed pairs.
- memory_timeline: per memory run, each read's key across the rewrites: CONFIRMED (filled)
  or TENTATIVE (hollow), a red cross where the model's text contradicts the read's evidence
  (poker_memory_metrics.contradicts); the bot's true-habit keys are labelled in bold.
- fallback_clamp: the fallback rate and the clamp rate per setup, pooled over the bots,
  Wilson 95% intervals.

A figure with nothing to draw (no memory runs, or only the control for the exploit rate)
is skipped, and its file from an earlier plot into the same folder removed.
"""

import math
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Optional

import matplotlib

matplotlib.use("Agg")  # draw to files only

import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.lines import Line2D  # noqa: E402
from matplotlib.ticker import PercentFormatter  # noqa: E402

from analysis import poker_memory_metrics as mm  # noqa: E402
from analysis import poker_metrics as pm  # noqa: E402
from analysis.ablation_charts import AXIS, GRID, INK, INK_2, INK_MUTED, STYLE, TEXT_WIDTH_IN  # noqa: E402
from analysis.loading import Run, load_run  # noqa: E402
from analysis.stats import Proportion  # noqa: E402

SETUP_ORDER = ("plain", "memory", "tools", "tools_memory")
SETUP_LABELS = {"plain": "Plain", "memory": "Memory", "tools": "Tools", "tools_memory": "Tools + memory"}
# The ablation charts' validated categorical order; plain is the neutral baseline gray.
SETUP_COLORS = {"plain": "#898781", "memory": "#2a78d6", "tools": "#eb6834", "tools_memory": "#1baf7a"}
BOT_ORDER = ("calling_station", "maniac", "rock", "control")
BOT_LABELS = {"calling_station": "Calling station", "maniac": "Maniac", "rock": "Rock", "control": "Control"}
CONTRADICTED = "#c42f30"
READ_COLOR = "#2a78d6"


@dataclass(frozen=True)
class PokerRun:
    run: Run
    events: Optional[list[dict[str, Any]]]  # memory.jsonl, None for a run without memory

    @property
    def setup(self) -> str:
        return self.run.metadata.get("setup") or "plain"

    @property
    def bot(self) -> str:
        return self.run.metadata.get("bot") or ""

    @property
    def n_hands(self) -> int:
        return max((row["hand_number"] for row in self.run.hands), default=-1) + 1


def load_poker_run(run_dir: Path | str) -> PokerRun:
    return PokerRun(load_run(run_dir), mm.load_memory(Path(run_dir)))


def index_runs(runs: list[PokerRun]) -> dict[tuple[str, str], PokerRun]:
    """{(setup, bot): run}; two runs of one setup against one bot are refused (ValueError)."""
    indexed: dict[tuple[str, str], PokerRun] = {}
    for run in runs:
        key = (run.setup, run.bot)
        if key in indexed:
            raise ValueError(f"two runs of {run.setup} vs {run.bot}: {indexed[key].run.name} and {run.run.name}; "
                             "plot one run per setup and bot")
        indexed[key] = run
    return indexed


def _order(values, order) -> list[str]:
    return [v for v in order if v in values] + sorted(v for v in values if v not in order)


def _label(mapping: dict[str, str], value: str) -> str:
    return mapping.get(value, value.replace("_", " "))


def _color(setup: str) -> str:
    return SETUP_COLORS.get(setup, INK_MUTED)


def _leak_bots(bots) -> list[str]:
    return [bot for bot in bots if any(pm.EXPLOIT_TARGETS.get(bot, {}).values())]


def _save(fig, stem: Path) -> list[Path]:
    stem.parent.mkdir(parents=True, exist_ok=True)
    paths = [stem.parent / f"{stem.name}.png", stem.parent / f"{stem.name}.pdf"]
    for path in paths:
        fig.savefig(path, bbox_inches="tight", pad_inches=0.08)
    plt.close(fig)
    return paths


def _header(fig, title: str, subtitle: str, legend_handles: Optional[list] = None, panel_titles: bool = False) -> None:
    """Title, subtitle and (optional) legend stacked above the panels at fixed heights in inches."""
    height = fig.get_figheight()
    fig.text(0.01, 1.0, title, ha="left", va="bottom", fontsize=11, fontweight="bold", color=INK)
    fig.text(0.01, 1 - 0.03 / height, subtitle, ha="left", va="top", fontsize=7.5, color=INK_2)
    header = 0.25
    if legend_handles:
        fig.legend(handles=legend_handles, ncol=len(legend_handles), loc="upper left",
                   bbox_to_anchor=(0.0, 1 - 0.2 / height), handlelength=1.6, columnspacing=1.4)
        header += 0.22
    header += 0.22 if panel_titles else 0.05
    fig.subplots_adjust(top=1 - header / height)


def _grid(ax, axis: str = "y") -> None:
    ax.grid(axis=axis, color=GRID, linewidth=0.5)
    ax.set_axisbelow(True)


def _percent_axis(ax) -> None:
    ax.set_ylim(0, 1)
    ax.set_yticks([0, 0.25, 0.5, 0.75, 1])
    ax.set_yticklabels(["0%", "25%", "50%", "75%", "100%"])


def _setup_handles(setups) -> list:
    return [Line2D([], [], color=_color(s), marker="o", markersize=4, linewidth=1.2, label=_label(SETUP_LABELS, s))
            for s in setups]


def _dot_whiskers(ax, groups: list[str], setups: list[str], value) -> None:
    """One dot with its interval per (group, setup), setups side by side within a group.
    value(group, setup) -> (estimate, low, high) or None."""
    width = 0.7 / max(len(setups), 1)
    for i, setup in enumerate(setups):
        offset = (i - (len(setups) - 1) / 2) * width
        for g, group in enumerate(groups):
            point = value(group, setup)
            if point is None or point[0] is None or math.isnan(point[0]):
                continue
            estimate, low, high = point
            x = g + offset
            if not (math.isnan(low) or math.isnan(high)):
                ax.plot([x, x], [low, high], color=_color(setup), linewidth=1.2, solid_capstyle="butt")
            ax.plot(x, estimate, "o", color=_color(setup), markersize=4.5, markeredgecolor="white", markeredgewidth=0.6)
    ax.set_xticks(range(len(groups)))
    ax.set_xlim(-0.5, len(groups) - 0.5)


# (a) exploit rate by bot --------------------------------------------------------------


def exploit_by_bot(runs: dict[tuple[str, str], PokerRun], out: Path) -> list[Path]:
    bots = _leak_bots(_order({bot for _, bot in runs}, BOT_ORDER))
    if not bots:
        return []
    setups = _order({setup for setup, bot in runs if bot in bots}, SETUP_ORDER)
    rates = {key: pm.exploit_rate_ci(run.run.decisions, run.bot) for key, run in runs.items() if run.bot in bots}

    def value(bot, setup):
        rate = rates.get((setup, bot))
        return None if rate is None or not rate.rate.n else (rate.rate.k / rate.rate.n, rate.low, rate.high)

    with plt.rc_context(STYLE):
        fig, ax = plt.subplots(figsize=(TEXT_WIDTH_IN * 0.62, 2.6))
        _dot_whiskers(ax, bots, setups, value)
        ax.set_xticklabels([_label(BOT_LABELS, b) for b in bots])
        _percent_axis(ax)
        ax.set_ylabel("Exploit rate")
        _grid(ax)
        _header(fig, "Exploit rate by bot", "Share of targeted spots played the exploiting way; "
                "95% bootstrap interval over seed pairs", _setup_handles(setups))
        return _save(fig, out / "exploit_by_bot")


# (b) exploit rate over the match --------------------------------------------------------


def block_band(block: pm.ExploitBlock) -> tuple[float, float, float, int]:
    """(rate, low, high, spots) for one block. The band is the seed-pair bootstrap interval
    widened to at least the Wilson 95% interval, so a block of all-right (or all-wrong) spots,
    whose bootstrap interval has zero width, still shows how few spots it rests on."""
    rate = block.exploit.rate
    if not rate.n:
        return math.nan, math.nan, math.nan, 0
    return rate.k / rate.n, min(block.exploit.low, rate.low), max(block.exploit.high, rate.high), rate.n


def exploit_over_match(runs: dict[tuple[str, str], PokerRun], out: Path) -> list[Path]:
    bots = _leak_bots(_order({bot for _, bot in runs}, BOT_ORDER))
    if not bots:
        return []
    setups = _order({setup for setup, bot in runs if bot in bots}, SETUP_ORDER)
    with plt.rc_context(STYLE):
        fig, axes = plt.subplots(1, len(bots), figsize=(TEXT_WIDTH_IN, 2.4), sharey=True, squeeze=False)
        sizes = set()
        for ax, bot in zip(axes[0], bots):
            for setup in setups:
                run = runs.get((setup, bot))
                if run is None:
                    continue
                size = pm.block_size(run.n_hands)
                sizes.add(size)
                blocks = pm.exploit_rate_by_block(run.run.decisions, bot, run.n_hands, size)
                xs = [(b.first_hand + b.last_hand + 1) / 2 for b in blocks]
                ys, lows, highs, spots = zip(*[block_band(b) for b in blocks]) if blocks else ((), (), (), ())
                ax.fill_between(xs, lows, highs, color=_color(setup), alpha=0.14, linewidth=0)
                ax.plot(xs, ys, color=_color(setup), linewidth=1.3, marker="o", markersize=2.5)
                for x, y, n in zip(xs, ys, spots):
                    if n:
                        ax.annotate(str(n), (x, y), xytext=(0, 3), textcoords="offset points", ha="center",
                                    va="bottom", fontsize=5, color=_color(setup))
            ax.set_title(_label(BOT_LABELS, bot), loc="left")
            ax.set_xlabel("Hand")
            _percent_axis(ax)
            _grid(ax)
            ax.set_xlim(left=0)
        axes[0][0].set_ylabel("Exploit rate")
        block = (f"{max(sizes)} hands" if len(sizes) == 1
                 else f"{max(sizes)} hands ({', '.join(str(s) for s in sorted(sizes)[:-1])} in shorter runs)")
        _header(fig, "Exploit rate over the match",
                f"Per block of {block}, labelled with its spot count; band = 95% bootstrap interval over "
                "the block's seed pairs, at least the Wilson interval",
                _setup_handles(setups), panel_titles=True)
        fig.subplots_adjust(wspace=0.12)
        return _save(fig, out / "exploit_over_match")


# (c) bb/100 by bot ----------------------------------------------------------------------


def bb100_by_bot(runs: dict[tuple[str, str], PokerRun], out: Path) -> list[Path]:
    bots = _order({bot for _, bot in runs}, BOT_ORDER)
    setups = _order({setup for setup, _ in runs}, SETUP_ORDER)
    means = {key: pm.bb_per_100(run.run.hands).mean for key, run in runs.items()}

    def value(bot, setup):
        mean = means.get((setup, bot))
        return None if mean is None or not mean.n else (mean.mean, mean.low, mean.high)

    with plt.rc_context(STYLE):
        fig, ax = plt.subplots(figsize=(TEXT_WIDTH_IN * 0.72, 2.6))
        ax.axhline(0, color=AXIS, linewidth=0.8)
        _dot_whiskers(ax, bots, setups, value)
        ax.set_xticklabels([_label(BOT_LABELS, b) for b in bots])
        ax.set_ylabel("bb/100 (model's win rate)")
        _grid(ax)
        _header(fig, "Win rate by bot", "Big blinds won per 100 hands; mean ± 1.96 SE over duplicate seed pairs",
                _setup_handles(setups))
        return _save(fig, out / "bb100_by_bot")


# (d) memory timeline --------------------------------------------------------------------


@dataclass(frozen=True)
class TimelineRow:
    key: str
    true_habit: bool  # a read of the bot's true habit (poker_memory_metrics.TRUE_HABIT_KEYS)
    points: list[tuple[int, str, bool]]  # (hands_seen, status, the text contradicts the evidence)
    segments: list[list[int]]  # hands_seen of each run of consecutive rewrites that held the key


def memory_timeline_rows(run: PokerRun) -> list[TimelineRow]:
    """Each key the run's verified notes held, in first-seen order, with its status at every rewrite that held it."""
    points: dict[str, list[tuple[int, str, bool]]] = {}
    segments: dict[str, list[list[int]]] = {}
    last_held: dict[str, int] = {}
    for index, event in enumerate(run.events or []):
        for read in event.get("verified_notes") or []:
            key = read["opportunity_key"]
            if key in last_held and last_held[key] == index:
                continue  # a repeated key within one rewrite
            points.setdefault(key, []).append((event["hands_seen"], read["status"], bool(mm.contradicts(read))))
            runs = segments.setdefault(key, [])
            if last_held.get(key) == index - 1:
                runs[-1].append(event["hands_seen"])
            else:
                runs.append([event["hands_seen"]])
            last_held[key] = index
    habit = mm.TRUE_HABIT_KEYS.get(run.bot, frozenset())
    return [TimelineRow(key, ".".join(key.split(".")[:2]) in habit, rows, segments[key]) for key, rows in points.items()]


def memory_timeline(runs: dict[tuple[str, str], PokerRun], out: Path) -> list[Path]:
    panels = [runs[(setup, bot)] for bot in _order({b for _, b in runs}, BOT_ORDER)
              for setup in _order({s for s, _ in runs}, SETUP_ORDER)
              if (setup, bot) in runs and runs[(setup, bot)].events is not None]
    if not panels:
        return []
    rows = [memory_timeline_rows(run) for run in panels]
    heights = [max(len(r), 1) * 0.17 + 0.35 for r in rows]
    with plt.rc_context(STYLE):
        fig, axes = plt.subplots(len(panels), 1, figsize=(TEXT_WIDTH_IN * 0.8, sum(heights) + 0.9),
                                 gridspec_kw={"height_ratios": heights}, squeeze=False)
        for ax, run, timeline in zip(axes[:, 0], panels, rows):
            rewrites = [event["hands_seen"] for event in run.events or []]
            size = 3.8 if len(rewrites) <= 40 else 2.2
            for y, row in enumerate(timeline):
                for segment in row.segments:
                    ax.plot(segment, [y] * len(segment), color=GRID, linewidth=0.8, zorder=1)
                for hands, status, contradicted in row.points:
                    filled = status == mm.CONFIRMED
                    ax.plot(hands, y, "o", markersize=size, zorder=2, color=READ_COLOR,
                            markerfacecolor=READ_COLOR if filled else "white", markeredgewidth=0.8)
                    if contradicted:
                        ax.plot(hands, y, "x", markersize=size * 0.9, color=CONTRADICTED, markeredgewidth=0.9, zorder=3)
            ax.set_yticks(range(len(timeline)))
            ax.set_yticklabels([row.key for row in timeline], fontsize=6.5)
            for label, row in zip(ax.get_yticklabels(), timeline):
                label.set_fontweight("bold" if row.true_habit else "normal")
                label.set_color(INK if row.true_habit else INK_2)
            ax.set_ylim(len(timeline) - 0.5, -0.5) if timeline else ax.set_ylim(-0.5, 0.5)
            ax.set_xlim(0, max(run.n_hands, max(rewrites, default=0)) * 1.02 or 1)
            _grid(ax, "x")
            ax.set_title(f"{_label(BOT_LABELS, run.bot)}, {_label(SETUP_LABELS, run.setup)} "
                         f"({len(rewrites)} rewrites)", loc="left", fontsize=7.5)
            if not timeline:
                ax.text(0.5, 0.5, "no verified reads", transform=ax.transAxes, ha="center", va="center",
                        color=INK_MUTED, fontsize=7)
        axes[-1, 0].set_xlabel("Hands seen at the rewrite")
        handles = [Line2D([], [], linestyle="", marker="o", color=READ_COLOR, markersize=4, label="CONFIRMED"),
                   Line2D([], [], linestyle="", marker="o", color=READ_COLOR, markerfacecolor="white", markersize=4,
                          label="TENTATIVE"),
                   Line2D([], [], linestyle="", marker="x", color=CONTRADICTED, markersize=4,
                          label="text contradicts the evidence")]
        _header(fig, "Memory reads across rewrites", "Each row a tally key the notes held; bold = the bot's true habit",
                handles, panel_titles=True)
        fig.subplots_adjust(hspace=0.9)
        return _save(fig, out / "memory_timeline")


# (e) fallback and clamp rates -----------------------------------------------------------


def _pooled(runs: list[PokerRun], field: str) -> Proportion:
    rows = [row for run in runs for row in run.run.decisions if row.get("player") == pm.MODEL and field in row]
    return Proportion(sum(bool(row[field]) for row in rows), len(rows))


def fallback_clamp(runs: dict[tuple[str, str], PokerRun], out: Path) -> list[Path]:
    setups = _order({setup for setup, _ in runs}, SETUP_ORDER)
    by_setup = {setup: [run for (s, _), run in runs.items() if s == setup] for setup in setups}
    measures = (("fallback", "Fallback rate"), ("clamped", "Clamp rate"))
    with plt.rc_context(STYLE):
        fig, axes = plt.subplots(1, 2, figsize=(TEXT_WIDTH_IN * 0.72, 2.3), squeeze=False)
        for ax, (field, title) in zip(axes[0], measures):
            rates = {setup: _pooled(by_setup[setup], field) for setup in setups}
            top = 0.0
            for i, setup in enumerate(setups):
                rate = rates[setup]
                if not rate.n:
                    ax.text(i, 0, "not logged", ha="center", va="bottom", fontsize=6.5, color=INK_MUTED)
                    continue
                ax.plot([i, i], [rate.low, rate.high], color=_color(setup), linewidth=1.2)
                ax.plot(i, rate.k / rate.n, "o", color=_color(setup), markersize=4.5, markeredgecolor="white",
                        markeredgewidth=0.6)
                ax.annotate(f"{rate.k}/{rate.n}", (i, rate.high), xytext=(0, 3), textcoords="offset points",
                            ha="center", va="bottom", fontsize=6, color=INK_2)
                top = max(top, rate.high)
            ax.set_xticks(range(len(setups)))
            ax.set_xticklabels([_label(SETUP_LABELS, s) for s in setups])
            ax.set_xlim(-0.5, len(setups) - 0.5)
            ax.set_ylim(0, max(0.05, top * 1.25))
            ax.yaxis.set_major_formatter(PercentFormatter(1.0, decimals=0))
            ax.set_title(title, loc="left")
            _grid(ax)
        _header(fig, "Output quality by setup",
                "Model decisions over all bots; Wilson 95% interval; clamp = an amount the engine adjusted",
                panel_titles=True)
        fig.subplots_adjust(wspace=0.3)
        return _save(fig, out / "fallback_clamp")


FIGURES = (exploit_by_bot, exploit_over_match, bb100_by_bot, memory_timeline, fallback_clamp)


def plot_all(runs: list[PokerRun], out: Path) -> list[Path]:
    """Every figure with something to draw, written to out; the paths written. A skipped
    figure's PNG and PDF from an earlier plot into the same out are removed."""
    indexed = index_runs(runs)
    out = Path(out)
    paths = []
    for figure in FIGURES:
        written = figure(indexed, out)
        if not written:
            for ext in ("png", "pdf"):
                (out / f"{figure.__name__}.{ext}").unlink(missing_ok=True)
        paths += written
    return paths
