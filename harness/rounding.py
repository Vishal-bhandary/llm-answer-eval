"""
Half-mark rounding that matches JavaScript.

Python's built-in round() uses banker's rounding (round-half-to-EVEN), so
round(8.5) is 8. JavaScript's Math.round() rounds half UP, so Math.round(8.5)
is 9. The product's scorer is TypeScript; this repository's port is Python.

That one-line difference silently changed 12 of 145 criterion scores in the
port — every criterion where the 85% content ceiling lands on exactly 4.25
marks. It was caught by harness/tests/test_parity.py and by nothing else.

Every half-mark rounding in this repository goes through half_up().
"""

import math


def half_up(x: float) -> float:
    """Round to the nearest half mark, ties away from zero toward +inf (JS rule)."""
    return math.floor(x * 2 + 0.5) / 2
