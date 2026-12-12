"""The game library (.dll / .so / .dylib), through ctypes.

Nothing outside this file touches ctypes: the rest of the program uses NativeLibrary and
NativeGame, which speak Python (ints, dataclasses, exceptions).
"""

from __future__ import annotations

import ctypes
import os
import re
import sys
from pathlib import Path

from .core import (
    SUPPORTED_PROTOCOL,
    UINT32_MAX,
    UINT64_MAX,
    GameInfo,
    ProtocolError,
    Sector,
    Wheel,
    WofError,
    check_int,
)

# The extension of a shared library on this operating system
if sys.platform == "win32":
    LIBRARY_SUFFIX = ".dll"
elif sys.platform == "darwin":
    LIBRARY_SUFFIX = ".dylib"
else:
    LIBRARY_SUFFIX = ".so"

# The repository: py/wof/native.py -> py/wof -> py -> repository
REPOSITORY = Path(__file__).resolve().parents[2]

# Where "make" puts the library, in the order they are searched
BUILD_FOLDERS = ("build/release", "build/debug")


class LibraryNotFoundError(Exception):
    """The game library could not be found, or more than one candidate was found."""


def from_msys_path(path: str, platform: str = sys.platform) -> str:
    """On Windows, turns an MSYS2 path such as /c/Users/me/x.dll into C:/Users/me/x.dll.

    The MSYS2 shell, where make runs on Windows, writes paths that way; the Windows build of
    Python does not understand them. Any other path, and any path elsewhere, is unchanged.
    """
    match = re.fullmatch(r"/([a-zA-Z])(/.*)?", path)
    if platform != "win32" or match is None:
        return path
    return f"{match.group(1).upper()}:{match.group(2) or '/'}"


def find_library(path: str | os.PathLike | None = None) -> Path:
    """Returns the path of the game library.

    In order: the path given, the WOF_LIBRARY environment variable, then the library built
    by make in build/release/ or build/debug/. Raises LibraryNotFoundError, with a message
    that says what to do, if there is none or if a build folder holds more than one.
    """
    if path is None:
        path = os.environ.get("WOF_LIBRARY") or None
    if path is not None:
        found = Path(from_msys_path(os.fspath(path)))
        if not found.is_file():
            raise LibraryNotFoundError(f"The game library {found} does not exist.")
        return found

    for folder in BUILD_FOLDERS:
        candidates = sorted((REPOSITORY / folder).glob(f"*{LIBRARY_SUFFIX}"))
        if len(candidates) == 1:
            return candidates[0]
        if len(candidates) > 1:
            names = ", ".join(c.name for c in candidates)
            raise LibraryNotFoundError(
                f"{folder}/ holds more than one game library ({names}). "
                "Choose one with --library or the WOF_LIBRARY environment variable."
            )
    folders = " or ".join(f"{folder}/" for folder in BUILD_FOLDERS)
    raise LibraryNotFoundError(
        f"No game library found in {folders}. Build it with \"make\", "
        "or give its path with --library or the WOF_LIBRARY environment variable."
    )


class _WofInfo(ctypes.Structure):
    """wof_info, field by field, as in wof.h."""

    _fields_ = [
        ("protocol", ctypes.c_uint32),
        ("min_sectors", ctypes.c_uint32),
        ("max_sectors", ctypes.c_uint32),
        ("total_weight", ctypes.c_uint32),
        ("rtp_basis_points", ctypes.c_uint32),
        ("min_multiplier_x100", ctypes.c_uint32),
        ("max_multiplier_x100", ctypes.c_uint32),
    ]


def _declare(lib: ctypes.CDLL) -> None:
    """Declares the type of every argument and result. Without this, ctypes guesses: it
    would pass a 64-bit seed as a 32-bit int, and read a pointer result as an int."""
    u32, u64, i32 = ctypes.c_uint32, ctypes.c_uint64, ctypes.c_int
    p_u32, game = ctypes.POINTER(ctypes.c_uint32), ctypes.c_void_p
    signatures = {
        "wof_status_string": ([i32], ctypes.c_char_p),
        "wof_game_name": ([], ctypes.c_char_p),
        "wof_get_info": ([ctypes.POINTER(_WofInfo)], i32),
        "wof_create": ([ctypes.POINTER(game)], i32),
        "wof_create_seeded": ([u64, ctypes.POINTER(game)], i32),
        "wof_destroy": ([game], None),
        "wof_new_wheel": ([game, u32], i32),
        "wof_get_wheel": ([game, p_u32, p_u32, u32, p_u32], i32),
        "wof_spin": ([game, p_u32], i32),
        "wof_payout": ([u64, u32, ctypes.POINTER(u64)], i32),
    }
    for name, (argtypes, restype) in signatures.items():
        function = getattr(lib, name)
        function.argtypes = argtypes
        function.restype = restype


class NativeLibrary:
    """The loaded game library: the rules of its game, and a factory of games."""

    def __init__(self, path: str | os.PathLike | None = None) -> None:
        """Loads the library (see find_library for where it is looked for).

        Raises LibraryNotFoundError if it cannot be found, OSError if it cannot be loaded
        (for example a library built for another system), and ProtocolError if it speaks
        another protocol than this code.
        """
        self.path = find_library(path)
        self._lib = ctypes.CDLL(str(self.path))
        _declare(self._lib)

        raw = _WofInfo()
        self._check(self._lib.wof_get_info(ctypes.byref(raw)))
        self.info = GameInfo(
            name=self._lib.wof_game_name().decode(),
            protocol=raw.protocol,
            min_sectors=raw.min_sectors,
            max_sectors=raw.max_sectors,
            total_weight=raw.total_weight,
            rtp_basis_points=raw.rtp_basis_points,
            min_multiplier_x100=raw.min_multiplier_x100,
            max_multiplier_x100=raw.max_multiplier_x100,
        )
        if self.info.protocol != SUPPORTED_PROTOCOL:
            raise ProtocolError(
                f"{self.path.name} uses protocol {self.info.protocol}, "
                f"but this program understands protocol {SUPPORTED_PROTOCOL}"
            )

    def new_game(self, seed: int | None = None) -> NativeGame:
        """A new game. Without a seed its numbers are unpredictable (for real play); with a
        seed they are reproducible (for tests only)."""
        return NativeGame(self, seed)

    def payout(self, bet_cents: int, multiplier_x100: int) -> int:
        """What a bet pays when its sector wins, in cents, rounded down (the bet included)."""
        check_int(bet_cents, "bet_cents", 0, UINT64_MAX)
        check_int(multiplier_x100, "multiplier_x100", 0, UINT32_MAX)
        won = ctypes.c_uint64()
        self._check(self._lib.wof_payout(bet_cents, multiplier_x100, ctypes.byref(won)))
        return won.value

    def _check(self, status: int) -> None:
        """Raises WofError if a library call did not return WOF_OK."""
        if status != 0:
            raise WofError(status, self._lib.wof_status_string(status).decode())


class NativeGame:
    """One game of the library: a wheel and its own random number generator.

    Close it when done, or use it in a with block. Not for use by two threads at once.
    """

    def __init__(self, library: NativeLibrary, seed: int | None = None) -> None:
        self._library = library
        self._lib = library._lib
        self._handle: ctypes.c_void_p | None = None
        handle = ctypes.c_void_p()
        if seed is None:
            library._check(self._lib.wof_create(ctypes.byref(handle)))
        else:
            check_int(seed, "seed", 0, UINT64_MAX)
            library._check(self._lib.wof_create_seeded(seed, ctypes.byref(handle)))
        self._handle = handle

    @property
    def info(self) -> GameInfo:
        return self._library.info

    def new_wheel(self, sectors: int) -> Wheel:
        """Builds a new random wheel and returns it. Raises WofError(ERR_INVALID_ARGUMENT) if
        sectors is outside [min_sectors, max_sectors]."""
        check_int(sectors, "sectors", 0, UINT32_MAX)
        self._library._check(self._lib.wof_new_wheel(self._open_handle(), sectors))
        return self.wheel()

    def wheel(self) -> Wheel:
        """The current wheel. Raises WofError(ERR_NO_WHEEL) before the first new_wheel."""
        capacity = self.info.max_sectors
        weights = (ctypes.c_uint32 * capacity)()
        multipliers = (ctypes.c_uint32 * capacity)()
        count = ctypes.c_uint32()
        self._library._check(
            self._lib.wof_get_wheel(
                self._open_handle(), weights, multipliers, capacity, ctypes.byref(count)
            )
        )
        return Wheel(tuple(Sector(weights[i], multipliers[i]) for i in range(count.value)))

    def spin(self) -> int:
        """Spins the current wheel: the index of the winning sector. The library decides it;
        an animation only shows it. Raises WofError(ERR_NO_WHEEL) before the first wheel."""
        sector = ctypes.c_uint32()
        self._library._check(self._lib.wof_spin(self._open_handle(), ctypes.byref(sector)))
        return sector.value

    def payout(self, bet_cents: int, multiplier_x100: int) -> int:
        """What a bet pays when its sector wins, in cents (see NativeLibrary.payout)."""
        return self._library.payout(bet_cents, multiplier_x100)

    def close(self) -> None:
        """Frees the game. Closing twice does nothing."""
        if self._handle is not None:
            self._lib.wof_destroy(self._handle)
            self._handle = None

    def __enter__(self) -> NativeGame:
        return self

    def __exit__(self, *exc_info: object) -> None:
        self.close()

    def __del__(self) -> None:
        # A safety net only: close() or a with block is the right way. getattr, because
        # __init__ may have failed before _handle existed.
        if getattr(self, "_handle", None) is not None:
            self.close()

    def _open_handle(self) -> ctypes.c_void_p:
        if self._handle is None:
            raise ValueError("this game is closed")
        return self._handle
