"""The arithmetic of the wheel's drawing and animation: no window needed."""

from __future__ import annotations

import pytest

from wof import Sector, Wheel

# geometry.py itself needs no customtkinter, but importing wof.gui loads the whole interface
pytest.importorskip("customtkinter")
from wof.gui import geometry  # noqa: E402


def make_wheel(*weights: int) -> Wheel:
    assert sum(weights) == 360_000_000
    return Wheel(tuple(Sector(w, 34_200_000_000 // w) for w in weights))


WHEELS = [
    make_wheel(180_000_000, 180_000_000),
    make_wheel(180_000_000, 108_227_848, 48_857_142, 22_915_010),
    make_wheel(6_838_633, 6_838_633, 346_322_734),  # two of the smallest possible sectors
]


class TestSpans:
    def test_the_spans_cover_the_wheel_in_order(self):
        for wheel in WHEELS:
            spans = geometry.sector_spans(wheel)
            assert spans[0][0] == 0
            for (start, extent), (next_start, _) in zip(spans, spans[1:]):
                assert start + extent == pytest.approx(next_start)
            assert sum(extent for _, extent in spans) == pytest.approx(360)

    def test_a_half(self):
        assert geometry.sector_spans(WHEELS[0]) == [(0.0, 180.0), (180.0, 180.0)]


class TestStopping:
    @pytest.mark.parametrize("wheel", WHEELS)
    @pytest.mark.parametrize("current", [0.0, 37.5, 359.9, 1234.0])
    def test_the_wheel_stops_on_the_winner(self, wheel, current):
        for sector in range(len(wheel)):
            for round_number in range(1, 40):
                fraction = geometry.landing_fraction(round_number)
                end = geometry.target_rotation(current, wheel, sector, fraction)
                assert geometry.sector_at_pointer(wheel, end) == sector

    def test_always_several_turns_forwards(self):
        wheel = WHEELS[1]
        for current in (0.0, 100.0, 359.0):
            end = geometry.target_rotation(current, wheel, 2, 0.5)
            assert current + 5 * 360 <= end < current + 6 * 360

    def test_never_near_the_edge_of_the_sector(self):
        fractions = [geometry.landing_fraction(n) for n in range(1, 1000)]
        assert min(fractions) >= 0.15
        assert max(fractions) <= 0.85

    def test_the_stops_are_varied(self):
        fractions = [geometry.landing_fraction(n) for n in range(1, 11)]
        assert len({round(f, 3) for f in fractions}) == 10


class TestEasing:
    def test_from_0_to_1_and_never_backwards(self):
        values = [geometry.ease_out(i / 100) for i in range(101)]
        assert values[0] == 0 and values[-1] == 1
        assert values == sorted(values)

    def test_clamped_outside_0_to_1(self):
        assert geometry.ease_out(-1) == 0
        assert geometry.ease_out(2) == 1
