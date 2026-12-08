"""The booth's Next gate ignores the second tap of a double tap that hurried the reveal.

A visitor taps to hurry a hand's reveal, often twice, where the chip bar sits; the Next button
appears in that same spot as the reveal ends. On the last hand that second tap pressed
"See the score" and the hand's result was never seen. The guard must sit in waitAdvance's
go(), which the Next button, a canvas tap and Space/Enter/-> all call, not only in the canvas
tap handler. Checked in the page source (the browser checks are tests/js/*_e2e.js).
"""
import re
from pathlib import Path

import pytest

DEMO = Path(__file__).resolve().parents[1] / "demo"

# page -> the condition go() must check before it advances
GRACE = {"app.js": "Date.now() - ffAt < FF_GRACE_MS", "poker.js": "Date.now() - skip.at < SKIP_GRACE_MS"}


def _go_gate(src: str) -> str:
    """The first line of go() inside waitAdvance."""
    start = src.index("function waitAdvance(")
    m = re.search(r"function go\(\) \{\n(.*)\n", src[start:])
    assert m, "waitAdvance has no go()"
    return m.group(1)


@pytest.mark.parametrize("page", sorted(GRACE))
def test_next_ignores_every_input_just_after_a_hurried_reveal(page):
    src = (DEMO / page).read_text()
    assert GRACE[page] in _go_gate(src)


def test_blackjack_fast_forward_starts_the_grace():
    src = (DEMO / "app.js").read_text()
    body = src[src.index("function fastForward()"):]
    body = body[:body.index("\n  }\n")]
    assert "ffAt = Date.now()" in body


@pytest.mark.parametrize("page", sorted(GRACE))
def test_a_held_key_does_not_advance(page):
    src = (DEMO / page).read_text()
    assert "if (!e.repeat) advanceHook();" in src
