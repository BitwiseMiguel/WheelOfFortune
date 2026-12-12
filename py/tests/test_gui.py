"""The game window, driven by code: bets, spins, messages and balance.

Skipped without customtkinter or without a display. The window is hidden (withdrawn), so the
tests do not flash windows on the screen, and the animation is shortened.
"""

from __future__ import annotations

import time

import pytest

from wof import Balance

ctk = pytest.importorskip("customtkinter")  # also needs tkinter
import tkinter  # noqa: E402

from wof.gui import App, geometry  # noqa: E402


@pytest.fixture(scope="session")
def display() -> None:
    """Skips the window tests without a display. Checked once: every Tk window starts a new
    Tcl interpreter, and on Windows each one reads Tcl's files again from disk."""
    try:
        tkinter.Tk().destroy()
    except tkinter.TclError as error:
        pytest.skip(f"no display ({error})")


@pytest.fixture
def make_app(display, library, tmp_path):
    """Opens hidden game windows and closes them after the test."""
    windows = []

    def make(seed: int = 21, spin_seconds: float = 0.05, path=None) -> App:
        balance = Balance(path or tmp_path / "balance.json")
        window = App(library, library.new_game(seed=seed), balance, splash=False,
                     spin_seconds=spin_seconds)
        window.withdraw()
        windows.append(window)
        return window

    yield make
    for window in windows:
        try:
            window.close()
        except tkinter.TclError:
            pass  # the test closed it already


@pytest.fixture
def app(make_app):
    return make_app()


def wait_for_spin(app) -> None:
    deadline = time.monotonic() + 10
    while app.screen.wheel_view.spinning:
        assert time.monotonic() < deadline, "the wheel never stopped"
        app.update()
        time.sleep(0.005)


def bet(app, *cents: int) -> None:
    for widget, amount in zip(app.screen.bets.sectors, cents):
        widget.set_cents(amount)
    app.screen.bets._changed()


class TestStart:
    def test_the_window_title_is_the_game(self, app, library):
        assert app.title() == library.info.name

    def test_a_wheel_and_one_bet_box_per_sector(self, app):
        screen = app.screen
        assert len(screen.bets.sectors) == len(screen.game.wheel()) == 4
        assert screen.balance_label.cget("text") == "Balance: €1,000.00"


class TestRound:
    def test_a_round_from_bet_to_result(self, app):
        screen = app.screen
        bet(app, 500, 200, 0, 100)
        screen.spin()
        assert screen.spin_button.cget("state") == "disabled"
        assert screen.balance_label.cget("text") == "Balance: €992.00"  # bets already taken
        wait_for_spin(app)

        assert screen.spin_button.cget("state") == "normal"
        wheel = screen.game.wheel()
        winner = geometry.sector_at_pointer(wheel, screen.wheel_view.rotation)
        multiplier = wheel.sectors[winner].multiplier_x100
        assert f"x{multiplier / 100:.2f} wins" in screen.message.cget("text")
        expected = 100_000 - 800 + [500, 200, 0, 100][winner] * multiplier // 100
        assert screen.balance.cents == expected
        assert Balance(screen.balance.path).cents == expected  # saved

    def test_the_pointer_always_stops_on_the_winner(self, app):
        screen = app.screen
        for _ in range(15):
            screen.new_wheel()
            bet(app, 100, 100, 100, 100)
            before = screen.balance.cents
            screen.spin()
            wait_for_spin(app)
            wheel = screen.game.wheel()
            winner = geometry.sector_at_pointer(wheel, screen.wheel_view.rotation)
            paid = 100 * wheel.sectors[winner].multiplier_x100 // 100
            assert screen.balance.cents == before - 400 + paid

    def test_closing_during_the_spin_keeps_the_result(self, make_app, tmp_path):
        path = tmp_path / "closing.json"
        window = make_app(seed=3, spin_seconds=30, path=path)
        bet(window, 1000, 0, 0, 0)
        window.screen.spin()
        saved = window.screen.balance.cents
        assert saved != 100_000  # the round is already applied...
        window.close()  # ...and the window closes long before the animation ends
        assert Balance(path).cents == saved


class TestMessages:
    def test_no_bet(self, app):
        app.screen.spin()
        assert app.screen.message.cget("text") == "Place a bet before spinning."
        assert not app.screen.wheel_view.spinning

    def test_changing_a_bet_clears_the_error(self, app):
        app.screen.spin()
        bet(app, 100)
        assert app.screen.message.cget("text") == "Place your bets."

    def test_not_enough_balance(self, app):
        bet(app, 100_001)
        app.screen.spin()
        assert app.screen.message.cget("text").startswith("Not enough balance")
        assert app.screen.balance.cents == 100_000

    def test_a_new_wheel_clears_the_bets(self, app):
        bet(app, 300, 300)
        app.screen.sector_choice.set("2")
        app.screen.new_wheel()
        assert app.screen.bets.bets_cents() == [0, 0]
