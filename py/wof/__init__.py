"""The Wheel of Fortune game, from Python.

    from wof import open_library

    library = open_library()               # the library built by make, or WOF_LIBRARY
    with library.new_game() as game:       # unpredictable random numbers
        wheel = game.new_wheel(4)
        winner = game.spin()
        won = game.payout(500, wheel.sectors[winner].multiplier_x100)  # cents

Every result comes from the C++ library: this package only calls it.
"""

from __future__ import annotations

import os

from .core import (
    SUPPORTED_PROTOCOL,
    GameInfo,
    ProtocolError,
    Sector,
    Wheel,
    WofError,
)
from .mock import MockLibrary
from .native import LibraryNotFoundError, NativeLibrary, find_library

__all__ = [
    "SUPPORTED_PROTOCOL",
    "GameInfo",
    "LibraryNotFoundError",
    "MockLibrary",
    "NativeLibrary",
    "ProtocolError",
    "Sector",
    "Wheel",
    "WofError",
    "find_library",
    "open_library",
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
