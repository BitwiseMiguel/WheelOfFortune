"""A stand-in for the game library, in pure Python, to work on the interface without a C++
compiler.

It is used ONLY when asked for explicitly (open_library(mock=True), or --mock on the command
line): a missing library is an error, never a reason to switch to the mock in silence.

It follows the rules of MysticWheel with the same integer arithmetic as the library, but its
random numbers come from Python's random module, which is predictable. It is for development
and tests, never for real play; its name ends in "(mock)" so that it cannot be mistaken for
the real game.
"""

from __future__ import annotations

import random

from .core import (
    ERR_INVALID_ARGUMENT,
    ERR_NO_WHEEL,
    SUPPORTED_PROTOCOL,
    UINT32_MAX,
    UINT64_MAX,
    GameInfo,
    Sector,
    Wheel,
    WofError,
    check_int,
)

# The rules of MysticWheel (cpp/games/MysticWheel.cpp)
MOCK_INFO = GameInfo(
    name="MysticWheel_v1.0 (mock)",
    protocol=SUPPORTED_PROTOCOL,
    min_sectors=2,
    max_sectors=4,
    total_weight=360_000_000,
    rtp_basis_points=9500,
    min_multiplier_x100=101,
    max_multiplier_x100=5000,
)


class MockLibrary:
    """The same interface as NativeLibrary."""

    def __init__(self) -> None:
        self.path = None
        self.info = MOCK_INFO

    def new_game(self, seed: int | None = None) -> MockGame:
        return MockGame(seed)

    def payout(self, bet_cents: int, multiplier_x100: int) -> int:
        check_int(bet_cents, "bet_cents", 0, UINT64_MAX)
        check_int(multiplier_x100, "multiplier_x100", 0, UINT32_MAX)
        # Like the library: the product bet * multiplier must fit in 64 bits
        if bet_cents * multiplier_x100 > UINT64_MAX:
            raise WofError(ERR_INVALID_ARGUMENT, "invalid argument")
        return bet_cents * multiplier_x100 // 100


class MockGame:
    """The same interface as NativeGame, and the same rules as cpp/src/game.cpp."""

    def __init__(self, seed: int | None = None) -> None:
        if seed is not None:
            check_int(seed, "seed", 0, UINT64_MAX)
        self._random = random.Random(seed)
        self._library = MockLibrary()
        self._wheel: Wheel | None = None
        self._closed = False
        info = MOCK_INFO
        # The same integers as GameDefinition (cpp/include/wof/game.hpp)
        self._numerator = info.rtp_basis_points * info.total_weight * 100 // 10_000
        self._min_weight = self._numerator // (info.max_multiplier_x100 + 1) + 1
        self._max_weight = min(self._numerator // info.min_multiplier_x100, info.total_weight)

    @property
    def info(self) -> GameInfo:
        return MOCK_INFO

    def new_wheel(self, sectors: int) -> Wheel:
        self._check_open()
        check_int(sectors, "sectors", 0, UINT32_MAX)
        if not MOCK_INFO.min_sectors <= sectors <= MOCK_INFO.max_sectors:
            raise WofError(ERR_INVALID_ARGUMENT, "invalid argument")

        weights = []
        remaining = MOCK_INFO.total_weight
        for i in range(sectors):
            left_after = sectors - i - 1
            lo = max(self._min_weight, remaining - left_after * self._max_weight)
            hi = min(self._max_weight, remaining - left_after * self._min_weight)
            weight = self._random.randint(lo, hi)
            if left_after > 0:
                grown = self._numerator // (self._numerator // weight)
                if grown <= hi:
                    weight = grown
            weights.append(weight)
            remaining -= weight
        self._random.shuffle(weights)

        self._wheel = Wheel(tuple(Sector(w, self._numerator // w) for w in weights))
        return self._wheel

    def wheel(self) -> Wheel:
        self._check_open()
        if self._wheel is None:
            raise WofError(ERR_NO_WHEEL, "there is no wheel yet: call wof_new_wheel first")
        return self._wheel

    def spin(self) -> int:
        # An integer in [0, total_weight), then the sector that owns it: exact, no floats
        r = self._random.randrange(MOCK_INFO.total_weight)
        for index, sector in enumerate(self.wheel().sectors):
            if r < sector.weight:
                return index
            r -= sector.weight
        raise AssertionError("unreachable: the weights add up to total_weight")

    def payout(self, bet_cents: int, multiplier_x100: int) -> int:
        return self._library.payout(bet_cents, multiplier_x100)

    def close(self) -> None:
        self._closed = True

    def __enter__(self) -> MockGame:
        return self

    def __exit__(self, *exc_info: object) -> None:
        self.close()

    def _check_open(self) -> None:
        if self._closed:
            raise ValueError("this game is closed")
