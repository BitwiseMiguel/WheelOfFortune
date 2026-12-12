"""The arithmetic of drawing and animating the wheel, without any window: testable alone.

Angles follow Tk's convention: degrees, 0 at three o'clock, growing counterclockwise. The
pointer is at the top (90 degrees). The wheel is drawn turned by `rotation` degrees: a point
at angle `a` on the wheel appears on screen at `a + rotation`.

The winner is decided by the library before any of this runs: these functions only find a
rotation that puts that sector under the pointer.
"""

from __future__ import annotations

from ..core import Wheel

POINTER_ANGLE = 90.0  # the top of the wheel
FULL_TURNS = 5  # whole turns before the wheel stops, for the show
EDGE_MARGIN = 0.15  # never stop within 15% of a sector's edge: no doubt who won
GOLDEN_RATIO_PART = 0.6180339887498949


def sector_spans(wheel: Wheel) -> list[tuple[float, float]]:
    """(start, extent) of each sector in degrees, from the exact integer weights."""
    total = sum(s.weight for s in wheel.sectors)
    spans, before = [], 0
    for sector in wheel.sectors:
        spans.append((before * 360 / total, sector.weight * 360 / total))
        before += sector.weight
    return spans


def landing_fraction(round_number: int) -> float:
    """Where in the winning sector the pointer stops, from 0 (start) to 1 (end).

    Purely visual, and deliberately not random: every random number of the game comes from
    the library. The golden ratio spreads the values evenly, so the stops look varied.
    """
    spread = (round_number * GOLDEN_RATIO_PART) % 1.0
    return EDGE_MARGIN + (1 - 2 * EDGE_MARGIN) * spread


def target_rotation(current: float, wheel: Wheel, sector: int, fraction: float) -> float:
    """The rotation at which the wheel stops: more than FULL_TURNS turns after `current`
    (always forwards), with the point at `fraction` of `sector` under the pointer."""
    start, extent = sector_spans(wheel)[sector]
    landing = start + fraction * extent
    remaining = (POINTER_ANGLE - landing - current) % 360
    return current + FULL_TURNS * 360 + remaining


def sector_at_pointer(wheel: Wheel, rotation: float) -> int:
    """The sector under the pointer when the wheel is turned by `rotation`."""
    angle = (POINTER_ANGLE - rotation) % 360
    for index, (start, extent) in enumerate(sector_spans(wheel)):
        if start <= angle < start + extent:
            return index
    return len(wheel.sectors) - 1  # angle == 360 after rounding


def ease_out(t: float) -> float:
    """From 0 to 1, fast at first and slowing down to a stop (cubic ease-out)."""
    t = min(max(t, 0.0), 1.0)
    return 1 - (1 - t) ** 3
