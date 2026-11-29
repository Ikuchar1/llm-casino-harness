"""Run the 5-handed table showcase demo: the model plus all four leak bots (docs/poker-plan.md,
decision 10). A presentation replay only: no stats are claimed from it.

Usage (from the repo root):
    .venv/bin/python scripts/run_table_demo.py --model qwen2.5:7b --hands 10 --seed 2026 --out runs/table_demo
    .venv/bin/python scripts/run_table_demo.py --hands 20 --seed 2026 --out runs/table_demo_memory --memory

The model sits in Seat 1, then the calling station, maniac, rock and control bots. The
model sees its opponents by seat only, never by bot name. --memory adds per-seat notes
counted by the harness (one opponent tally per seat). Local Ollama only
(http://localhost:11434, OLLAMA_HOST is ignored), with the locked options (temperature 0).

Writes <out>/hands.jsonl (one row per hand, with the model's prompts and replies) and
<out>/transcript.md (each hand's cards, actions, board, the model's reasoning and the
result), both rewritten from the start and flushed after every hand.
"""

import argparse
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT))

from agent.ollama_client import (  # noqa: E402
    DEFAULT_BASE_URL, DEFAULT_MODEL, OllamaClient, OllamaUnavailableError, get_model_digest,
)
from poker.table import MODEL_SEAT, TableHand, TableLLMPlayer, run_table_session  # noqa: E402


def make_client(model: str) -> OllamaClient:
    return OllamaClient(model=model, base_url=DEFAULT_BASE_URL)


def check_ollama(model: str) -> None:
    """Raise RuntimeError when the local Ollama can't serve the model."""
    try:
        digest = get_model_digest(model, DEFAULT_BASE_URL)
    except Exception as error:  # noqa: BLE001 - any failure here means Ollama isn't usable
        raise RuntimeError(f"could not reach Ollama at {DEFAULT_BASE_URL}: {error}") from error
    if digest is None:
        raise RuntimeError(f"model {model!r} is not installed in Ollama (try: ollama pull {model})")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Run the 5-handed table demo: the model vs all four leak bots.")
    parser.add_argument("--model", default=DEFAULT_MODEL, help=f"Ollama model tag (default {DEFAULT_MODEL})")
    parser.add_argument("--hands", type=int, required=True, help="number of hands to play")
    parser.add_argument("--seed", type=int, required=True, help="base seed for the deck seeds")
    parser.add_argument("--out", type=Path, required=True, help="output folder for hands.jsonl and transcript.md")
    parser.add_argument("--memory", action="store_true", help="show the model per-seat notes counted by the harness")
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    try:
        check_ollama(args.model)
    except RuntimeError as error:
        print(f"ERROR: {error}", file=sys.stderr)
        return 1
    model = TableLLMPlayer(make_client(args.model), memory=args.memory)
    total = 0

    def progress(hand: TableHand) -> None:
        nonlocal total
        total += hand.chip_delta[MODEL_SEAT]
        print(f"hand {hand.hand_number + 1}/{args.hands} | model {hand.chip_delta[MODEL_SEAT]:+d} chips "
              f"(total {total:+d})", flush=True)

    print(f"Table demo {args.model} vs the four leak bots, seed {args.seed}, {args.hands} hands, "
          f"memory {'on' if args.memory else 'off'} -> {args.out}", flush=True)
    try:
        run_table_session(args.out, model, args.model, args.hands, args.seed, on_hand=progress)
    except OllamaUnavailableError as error:
        print(f"\nERROR: stopping, Ollama is unavailable: {error}", file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        print("\nInterrupted. The hands played so far are in the output folder.", file=sys.stderr)
        return 130
    print(f"Transcript: {args.out / 'transcript.md'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
