"""The player's balance, kept in a file between sessions.

- Amounts are integer cents.
- The file lives in the user's data folder, not in the repository (see default_balance_path).
- Every change is written atomically: a new file is written next to the old one and then
  takes its place in one step, so a crash or a full disk never leaves a half-written file.
- A bet and its winnings are applied together, in one change (settle): closing the game in
  the middle of a round can neither lose the bet nor keep it.
"""

from __future__ import annotations

import json
import os
import sys
import tempfile
from collections.abc import Mapping
from pathlib import Path

from .core import check_int

STARTING_CENTS = 100_000  # €1,000.00, the balance of a new player
TOP_UP_BELOW_CENTS = 100  # below €1.00 the balance goes back to STARTING_CENTS
FILE_FORMAT = 1  # the version of the file's contents
APP_FOLDER = "WheelOfFortune"
FILE_NAME = "balance.json"

MAX_CENTS = 2**63 - 1  # far beyond any real amount; keeps every value a sane integer


class BalanceFileError(Exception):
    """The balance file exists but cannot be read: damaged, or written by another version."""


class InsufficientFundsError(Exception):
    """The bet is larger than the balance."""


def default_balance_path(
    platform: str = sys.platform,
    environ: Mapping[str, str] = os.environ,
    home: Path | None = None,
) -> Path:
    """Where the balance is kept by default, following each system's convention:

    - Windows: %APPDATA%\\WheelOfFortune\\balance.json
    - macOS:   ~/Library/Application Support/WheelOfFortune/balance.json
    - Linux:   $XDG_DATA_HOME/WheelOfFortune/balance.json (~/.local/share by default)
    """
    home = home if home is not None else Path.home()
    if platform == "win32":
        base = Path(environ["APPDATA"]) if environ.get("APPDATA") else home / "AppData/Roaming"
    elif platform == "darwin":
        base = home / "Library/Application Support"
    else:
        xdg = environ.get("XDG_DATA_HOME")
        base = Path(xdg) if xdg else home / ".local/share"
    return base / APP_FOLDER / FILE_NAME


class Balance:
    """The balance of one player, always in step with its file."""

    def __init__(self, path: str | os.PathLike | None = None) -> None:
        """Opens the balance at `path` (default_balance_path() if None).

        A missing file starts a new player with STARTING_CENTS. A balance below
        TOP_UP_BELOW_CENTS is topped up to STARTING_CENTS, as in the original game. Raises
        BalanceFileError if the file exists but cannot be read; nothing is overwritten then.
        """
        self.path = Path(path) if path is not None else default_balance_path()
        self.topped_up = False  # True if this session started with a top-up
        if self.path.exists():
            self._cents = self._load()
        else:
            self._cents = STARTING_CENTS
            self._save(self._cents)
        if self._cents < TOP_UP_BELOW_CENTS:
            self._save(STARTING_CENTS)
            self._cents = STARTING_CENTS
            self.topped_up = True

    @classmethod
    def start_over(cls, path: str | os.PathLike | None = None) -> Balance:
        """A new balance of STARTING_CENTS, for when the file cannot be read.

        The unreadable file is not deleted: it is renamed to balance.json.damaged (replacing
        an older one), so that it can still be looked at.
        """
        target = Path(path) if path is not None else default_balance_path()
        if target.exists():
            os.replace(target, target.with_name(target.name + ".damaged"))
        return cls(target)

    @property
    def cents(self) -> int:
        return self._cents

    def can_afford(self, bet_cents: int) -> bool:
        check_int(bet_cents, "bet_cents", 0, MAX_CENTS)
        return bet_cents <= self._cents

    def settle(self, bet_cents: int, won_cents: int) -> int:
        """Takes the bet and adds the winnings in ONE change, saved before returning.

        Returns the new balance. Raises InsufficientFundsError if the bet is larger than the
        balance; then nothing changes. If saving fails, the balance stays as it was, in
        memory and on disk, and the error is raised.
        """
        check_int(bet_cents, "bet_cents", 0, MAX_CENTS)
        check_int(won_cents, "won_cents", 0, MAX_CENTS)
        if bet_cents > self._cents:
            raise InsufficientFundsError(
                f"the bet ({bet_cents} cents) is larger than the balance ({self._cents} cents)"
            )
        new_cents = self._cents - bet_cents + won_cents
        if new_cents > MAX_CENTS:
            raise ValueError("the balance would be too large")
        self._save(new_cents)  # first the file: if this fails, nothing has changed
        self._cents = new_cents
        return new_cents

    def _load(self) -> int:
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, UnicodeDecodeError, json.JSONDecodeError) as error:
            raise BalanceFileError(f"{self.path} cannot be read: {error}") from error
        if not isinstance(data, dict) or data.get("format") != FILE_FORMAT:
            raise BalanceFileError(f"{self.path} is not a balance file of format {FILE_FORMAT}")
        cents = data.get("balance_cents")
        if not isinstance(cents, int) or isinstance(cents, bool) or not 0 <= cents <= MAX_CENTS:
            raise BalanceFileError(f"{self.path} holds an invalid balance: {cents!r}")
        return cents

    def _save(self, cents: int) -> None:
        """Writes the file atomically: a temporary file in the same folder, flushed to disk,
        then renamed over the old one (os.replace is atomic on Windows, Linux and macOS)."""
        self.path.parent.mkdir(parents=True, exist_ok=True)
        text = json.dumps({"format": FILE_FORMAT, "balance_cents": cents}) + "\n"
        fd, temporary = tempfile.mkstemp(dir=self.path.parent, prefix=".balance-", suffix=".tmp")
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as file:
                file.write(text)
                file.flush()
                os.fsync(file.fileno())
            os.replace(temporary, self.path)
        except BaseException:
            try:
                os.unlink(temporary)
            except OSError:
                pass
            raise
