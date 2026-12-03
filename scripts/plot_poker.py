"""Draw the poker figures for a set of run directories, one run per setup and bot.

Usage (from the repo root):
    .venv/bin/python scripts/plot_poker.py runs/<match> [runs/<match2> ...] [--out results/poker/figures]

Writes exploit_by_bot, exploit_over_match, bb100_by_bot, memory_timeline and fallback_clamp
as PNG and PDF to --out (a figure with nothing to draw is skipped). Exits 2 if two runs
share a setup and a bot. Figure definitions: analysis/poker_figures.py.
"""

import argparse
import sys
from pathlib import Path
from typing import Optional

# Let `python scripts/plot_poker.py` import the project packages from the repo root.
REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT))

from analysis import poker_figures as pf  # noqa: E402

DEFAULT_OUT = REPO_ROOT / "results" / "poker" / "figures"


def main(argv: Optional[list[str]] = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("runs", nargs="+", type=Path, help="poker run directories")
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT, help="output directory (default results/poker/figures)")
    args = parser.parse_args(argv)

    runs = [pf.load_poker_run(run_dir) for run_dir in dict.fromkeys(args.runs)]
    try:
        paths = pf.plot_all(runs, args.out)
    except ValueError as error:
        print(f"error: {error}", file=sys.stderr)
        return 2
    for path in paths:
        print(path)
    print(f"-> {args.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
