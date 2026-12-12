"""The balance file, and how money is written."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from wof import Balance, BalanceFileError, InsufficientFundsError, format_cents
from wof import balance as balance_module
from wof.balance import STARTING_CENTS, default_balance_path


def read_file(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


@pytest.fixture
def path(tmp_path) -> Path:
    return tmp_path / "data" / "balance.json"


class TestFormatCents:
    @pytest.mark.parametrize(
        "cents, text",
        [(0, "€0.00"), (5, "€0.05"), (100, "€1.00"), (100_000, "€1,000.00"),
         (123_456_789, "€1,234,567.89"), (-50, "-€0.50")],
    )
    def test_amounts(self, cents, text):
        assert format_cents(cents) == text

    def test_only_integers(self):
        with pytest.raises(TypeError):
            format_cents(1.5)


class TestOpening:
    def test_a_new_player_starts_with_1000_euros(self, path):
        balance = Balance(path)
        assert balance.cents == STARTING_CENTS == 100_000
        assert read_file(path) == {"format": 1, "balance_cents": 100_000}

    def test_the_balance_is_kept_between_sessions(self, path):
        Balance(path).settle(500, 0)
        assert Balance(path).cents == 99_500

    def test_below_1_euro_it_is_topped_up_to_1000(self, path):
        path.parent.mkdir(parents=True)
        path.write_text('{"format": 1, "balance_cents": 99}')
        balance = Balance(path)
        assert balance.cents == 100_000
        assert balance.topped_up
        assert read_file(path)["balance_cents"] == 100_000

    def test_1_euro_exactly_is_not_topped_up(self, path):
        path.parent.mkdir(parents=True)
        path.write_text('{"format": 1, "balance_cents": 100}')
        balance = Balance(path)
        assert balance.cents == 100
        assert not balance.topped_up

    @pytest.mark.parametrize(
        "content",
        [
            "not json",
            "[1, 2]",
            '{"balance_cents": 500}',  # no format
            '{"format": 2, "balance_cents": 500}',  # a future format
            '{"format": 1, "balance_cents": -5}',
            '{"format": 1, "balance_cents": 5.5}',
            '{"format": 1, "balance_cents": "500"}',
            '{"format": 1, "balance_cents": true}',
        ],
    )
    def test_an_unreadable_file_is_an_error_and_is_left_alone(self, path, content):
        path.parent.mkdir(parents=True)
        path.write_text(content)
        with pytest.raises(BalanceFileError):
            Balance(path)
        assert path.read_text() == content

    def test_start_over_keeps_the_damaged_file(self, path):
        path.parent.mkdir(parents=True)
        path.write_text("damaged")
        balance = Balance.start_over(path)
        assert balance.cents == 100_000
        assert path.with_name("balance.json.damaged").read_text() == "damaged"


class TestSettle:
    def test_a_lost_bet(self, path):
        balance = Balance(path)
        assert balance.settle(500, 0) == 99_500
        assert balance.cents == 99_500
        assert read_file(path)["balance_cents"] == 99_500

    def test_a_won_bet_takes_the_bet_and_adds_the_payout(self, path):
        # 5.00 EUR at x2.37: the bet goes, 11.85 EUR comes back
        balance = Balance(path)
        assert balance.settle(500, 1185) == 100_685

    def test_the_whole_balance_can_be_bet(self, path):
        balance = Balance(path)
        assert balance.settle(100_000, 0) == 0

    def test_more_than_the_balance_changes_nothing(self, path):
        balance = Balance(path)
        with pytest.raises(InsufficientFundsError):
            balance.settle(100_001, 0)
        assert balance.cents == 100_000
        assert read_file(path)["balance_cents"] == 100_000

    @pytest.mark.parametrize("bet, won", [(-1, 0), (0, -1)])
    def test_negative_amounts(self, path, bet, won):
        with pytest.raises(ValueError):
            Balance(path).settle(bet, won)

    def test_amounts_must_be_integers(self, path):
        with pytest.raises(TypeError):
            Balance(path).settle(5.0, 0)

    def test_can_afford(self, path):
        balance = Balance(path)
        assert balance.can_afford(100_000)
        assert not balance.can_afford(100_001)


class TestAtomicSave:
    def test_a_failed_save_changes_nothing(self, path, monkeypatch):
        balance = Balance(path)

        def fail(*args):
            raise OSError("disk full")

        monkeypatch.setattr(balance_module.os, "replace", fail)
        with pytest.raises(OSError):
            balance.settle(500, 0)
        assert balance.cents == 100_000
        assert read_file(path)["balance_cents"] == 100_000
        # and no temporary file is left behind
        assert [p.name for p in path.parent.iterdir()] == ["balance.json"]

    def test_the_folder_is_created(self, tmp_path):
        path = tmp_path / "a" / "b" / "balance.json"
        Balance(path)
        assert path.is_file()


class TestDefaultPath:
    home = Path("/home/me")

    def test_windows(self):
        path = default_balance_path("win32", {"APPDATA": r"C:\Users\me\AppData\Roaming"}, self.home)
        assert path == Path(r"C:\Users\me\AppData\Roaming") / "WheelOfFortune" / "balance.json"

    def test_macos(self):
        path = default_balance_path("darwin", {}, self.home)
        assert path == self.home / "Library/Application Support/WheelOfFortune/balance.json"

    def test_linux(self):
        assert default_balance_path("linux", {}, self.home) == (
            self.home / ".local/share/WheelOfFortune/balance.json"
        )

    def test_linux_with_xdg_data_home(self):
        path = default_balance_path("linux", {"XDG_DATA_HOME": "/data"}, self.home)
        assert path == Path("/data/WheelOfFortune/balance.json")

    def test_never_inside_the_repository(self):
        repository = Path(__file__).resolve().parents[2]
        assert repository not in default_balance_path().parents


def test_the_balance_file_is_ignored_by_git():
    gitignore = Path(__file__).resolve().parents[2] / ".gitignore"
    assert "balance.json" in gitignore.read_text().split()
