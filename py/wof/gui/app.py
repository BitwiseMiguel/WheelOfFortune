"""The game window: the wheel, the bets, the controls, and the balance.

A round goes: play_round() decides it and saves the balance, THEN the wheel is animated
towards the result. The window only shows what has already happened, so closing it during
the animation changes nothing.
"""

from __future__ import annotations

import customtkinter as ctk

from ..balance import TOP_UP_BELOW_CENTS, Balance, InsufficientFundsError
from ..money import format_cents
from ..round import RoundResult, play_round
from . import geometry
from .bet_panel import BetPanel
from .colors import UI, sector_colors
from .splash import Splash
from .wheel_view import WheelView


class GameScreen(ctk.CTkFrame):
    def __init__(self, master, library, game, balance: Balance, spin_seconds: float = 4.0):
        super().__init__(master, fg_color=UI["background"])
        self.library, self.game, self.balance = library, game, balance
        self.spin_seconds = spin_seconds
        self.rounds = 0
        info = library.info

        # Top: the balance and the last message
        self.balance_label = ctk.CTkLabel(self, text="", font=("Arial", 22, "bold"),
                                          text_color=UI["text"])
        self.balance_label.pack(pady=(14, 0))
        self.message = ctk.CTkLabel(self, text="", font=("Arial", 14), text_color=UI["muted"])
        self.message.pack(pady=(2, 0))

        self.wheel_view = WheelView(self)
        self.wheel_view.pack(pady=(4, 0))
        self.bets = BetPanel(self, on_change=lambda: self.say("Place your bets."),
                             corner_radius=10)
        self.bets.pack(padx=16, pady=(4, 8))

        # Bottom: the number of sectors, a new wheel, and the spin
        controls = ctk.CTkFrame(self, fg_color="transparent")
        controls.pack(pady=(0, 6))
        ctk.CTkLabel(controls, text="Sectors:", text_color=UI["text"]).pack(side="left", padx=6)
        choices = [str(n) for n in range(info.min_sectors, info.max_sectors + 1)]
        self.sector_choice = ctk.CTkOptionMenu(controls, values=choices, width=70)
        self.sector_choice.set(choices[-1])
        self.sector_choice.pack(side="left", padx=6)
        self.new_wheel_button = ctk.CTkButton(controls, text="New wheel", width=110,
                                              command=self.new_wheel)
        self.new_wheel_button.pack(side="left", padx=6)
        self.spin_button = ctk.CTkButton(self, text="SPIN", width=200, height=44,
                                         font=("Arial", 18, "bold"), command=self.spin)
        self.spin_button.pack(pady=(4, 16))

        self.show_balance(balance.cents)
        self.new_wheel()
        if balance.topped_up:
            self.say(f"Your balance was topped up to {format_cents(balance.cents)}.")

    # --- Actions ------------------------------------------------------------------------

    def new_wheel(self) -> None:
        if self.wheel_view.spinning:
            return
        wheel = self.game.new_wheel(int(self.sector_choice.get()))
        colors = sector_colors(len(wheel))
        self.wheel_view.show(wheel, colors)
        self.bets.show(wheel, colors)
        self.say("Place your bets.")

    def spin(self) -> None:
        if self.wheel_view.spinning:
            return
        try:
            result = play_round(self.game, self.balance, self.bets.bets_cents())
        except InsufficientFundsError:
            self.say(f"Not enough balance: you have {format_cents(self.balance.cents)}.",
                     UI["loss"])
            return
        except ValueError as error:
            text = "Place a bet before spinning." if "no bet" in str(error) else str(error)
            self.say(text, UI["loss"])
            return
        except OSError as error:
            self.say(f"The balance could not be saved, so nothing was played: {error}",
                     UI["loss"])
            return

        # Decided and saved. During the animation the bet is shown as already taken.
        self.rounds += 1
        self.set_controls(False)
        self.show_balance(result.balance_cents - result.won_cents)
        self.say("Spinning...")
        self.wheel_view.spin_to(
            result.winner,
            geometry.landing_fraction(self.rounds),
            on_done=lambda: self.finish(result),
            duration=self.spin_seconds,
        )

    def finish(self, result: RoundResult) -> None:
        self.show_balance(result.balance_cents)
        sector = f"Sector x{self.game.wheel().sectors[result.winner].multiplier_x100 / 100:.2f}"
        if result.won_cents > 0:
            self.say(f"{sector} wins! You won {format_cents(result.won_cents)}.", UI["win"])
        else:
            self.say(f"{sector} wins. You lost {format_cents(result.bet_cents)}.", UI["loss"])
        if result.balance_cents < TOP_UP_BELOW_CENTS:
            self.say("Your balance is below €1.00: it goes back to €1,000.00 the next time "
                     "you start the game.", UI["loss"])
        self.set_controls(True)

    # --- Display ------------------------------------------------------------------------

    def show_balance(self, cents: int) -> None:
        self.balance_label.configure(text=f"Balance: {format_cents(cents)}")

    def say(self, text: str, color: str = UI["muted"]) -> None:
        self.message.configure(text=text, text_color=color)

    def set_controls(self, enabled: bool) -> None:
        state = "normal" if enabled else "disabled"
        for widget in (self.spin_button, self.new_wheel_button, self.sector_choice):
            widget.configure(state=state)
        self.bets.set_enabled(enabled)


class App(ctk.CTk):
    """The window: the splash, then the game. Closes the game when the window closes."""

    def __init__(self, library, game, balance: Balance, *, splash: bool = True,
                 spin_seconds: float = 4.0) -> None:
        super().__init__(fg_color=UI["background"])
        self.title(library.info.name)
        self.geometry("760x790")
        self.minsize(760, 790)
        self.game = game
        self.screen: GameScreen | None = None
        self.protocol("WM_DELETE_WINDOW", self.close)

        def start() -> None:
            if splash_screen is not None:
                splash_screen.destroy()
            self.screen = GameScreen(self, library, game, balance, spin_seconds)
            self.screen.pack(fill="both", expand=True)

        splash_screen = None
        if splash:
            splash_screen = Splash(self, on_done=start)
            splash_screen.pack(fill="both", expand=True)
        else:
            start()

    def close(self) -> None:
        if self.screen is not None:
            self.screen.wheel_view.stop()
        self.game.close()
        # customtkinter schedules its own tasks (scaling checks, redraws): cancel them, or
        # they run after the window is gone and print "invalid command name" errors
        for task in self.tk.call("after", "info"):
            self.after_cancel(task)
        self.destroy()
