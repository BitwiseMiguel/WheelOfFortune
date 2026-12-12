"""Types shared by the real game library and the mock: what a wheel, a sector and the rules
of a game are, and the error the game raises.

Every amount is an integer, as in the C library: weights in millionths of a degree,
multipliers in hundredths, money in cents.
"""

from __future__ import annotations

from dataclasses import dataclass

# The version of the rules and of the C API that this code understands (wof_info.protocol)
SUPPORTED_PROTOCOL = 1

# Status codes of the C API (wof.h)
OK = 0
ERR_NULL_POINTER = 1
ERR_INVALID_ARGUMENT = 2
ERR_BUFFER_TOO_SMALL = 3
ERR_NO_WHEEL = 4
ERR_RNG = 5
ERR_OUT_OF_MEMORY = 6
ERR_INTERNAL = 7

UINT32_MAX = 2**32 - 1
UINT64_MAX = 2**64 - 1


class WofError(Exception):
    """An error reported by the game: `status` is one of the status codes above."""

    def __init__(self, status: int, message: str) -> None:
        super().__init__(message)
        self.status = status


class ProtocolError(Exception):
    """The game library speaks another version of the rules than this program."""


@dataclass(frozen=True)
class Sector:
    """One sector of a wheel."""

    weight: int  # size, in millionths of a degree
    multiplier_x100: int  # 201 means the bet is paid x2.01

    @property
    def degrees(self) -> float:
        """The size of the sector in degrees, for drawing it. Never use it for money."""
        return self.weight / 1_000_000


@dataclass(frozen=True)
class Wheel:
    """A complete wheel: the weights of its sectors add up to GameInfo.total_weight."""

    sectors: tuple[Sector, ...]

    def __len__(self) -> int:
        return len(self.sectors)


@dataclass(frozen=True)
class GameInfo:
    """The rules of a game (wof_info in the C API)."""

    name: str  # "MysticWheel_v1.0"
    protocol: int
    min_sectors: int
    max_sectors: int
    total_weight: int
    rtp_basis_points: int  # 9500 means 95.00%
    min_multiplier_x100: int
    max_multiplier_x100: int


def check_int(value: object, name: str, low: int, high: int) -> int:
    """Returns value if it is an int in [low, high], and raises otherwise.

    ctypes would silently wrap a negative number into a huge unsigned one (-1 becomes
    4294967295), so every number is checked here before it reaches the library.
    """
    if not isinstance(value, int) or isinstance(value, bool):
        raise TypeError(f"{name} must be an int, not {type(value).__name__}")
    if not low <= value <= high:
        raise ValueError(f"{name} must be between {low} and {high}, not {value}")
    return value
