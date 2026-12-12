"""The Wheel of Fortune game, from Python.

    from wof import Balance, open_library, play_round

    library = open_library()               # the library built by make, or WOF_LIBRARY
    balance = Balance()                    # the player's balance, kept between sessions
    with library.new_game() as game:       # unpredictable random numbers
        wheel = game.new_wheel(4)
        result = play_round(game, balance, [500, 0, 0, 100])  # cents bet on each sector
        # result.winner, result.won_cents, result.balance_cents: decided and saved

Every result comes from the C++ library: this package only calls it.
"""

from __future__ import annotations

import os

from .balance import Balance, BalanceFileError, InsufficientFundsError
from .core import (
    SUPPORTED_PROTOCOL,
    GameInfo,
    ProtocolError,
    Sector,
    Wheel,
    WofError,
)
from .mock import MockLibrary
from .money import format_cents
from .native import LibraryNotFoundError, NativeLibrary, find_library
from .round import RoundResult, play_round

__all__ = [
    "SUPPORTED_PROTOCOL",
    "Balance",
    "BalanceFileError",
    "GameInfo",
    "InsufficientFundsError",
    "LibraryNotFoundError",
    "MockLibrary",
    "NativeLibrary",
    "ProtocolError",
    "RoundResult",
    "Sector",
    "Wheel",
    "WofError",
    "find_library",
    "format_cents",
    "open_library",
    "play_round",
]


def open_library(
    path: str | os.PathLike | None = None, *, mock: bool = False
) -> NativeLibrary | MockLibrary:
    """The game library: the one at `path`, else WOF_LIBRARY, else the one built by make.

    With mock=True, the pure-Python stand-in instead (for development only). A library that
    cannot be found or loaded raises an error: there is no silent switch to the mock.
    """
    if mock:
        return MockLibrary()
    return NativeLibrary(path)
