"""The bets: one box per sector, with its colour, its multiplier and the amount bet."""

from __future__ import annotations

import tkinter as tk
from collections.abc import Callable

import customtkinter as ctk

from ..core import Wheel
from ..money import format_cents
from .colors import UI

STEP_CENTS = 100  # each click adds or removes €1.00, as in the original game


class SectorBet(ctk.CTkFrame):
    """The bet on one sector."""

    def __init__(self, master, color: str, multiplier_x100: int,
                 on_change: Callable[[], None]) -> None:
        super().__init__(master, fg_color=UI["box"], corner_radius=8)
        self.cents = 0
        self._on_change = on_change

        swatch = tk.Canvas(self, width=18, height=18, bg=UI["box"], highlightthickness=0)
        swatch.create_oval(2, 2, 16, 16, fill=color, outline="")
        swatch.grid(row=0, column=0, padx=(6, 2), pady=(6, 0))
        ctk.CTkLabel(self, text=f"x{multiplier_x100 / 100:.2f}", text_color=UI["text"],
                     font=("Arial", 14, "bold")).grid(row=0, column=1, columnspan=2,
                                                      sticky="w", pady=(6, 0))

        self.minus = ctk.CTkButton(self, text="−", width=28, command=lambda: self._add(-1))
        self.minus.grid(row=1, column=0, padx=(6, 2), pady=8)
        self.amount = ctk.CTkLabel(self, width=72, text=format_cents(0), text_color=UI["text"])
        self.amount.grid(row=1, column=1, padx=2, pady=8)
        self.plus = ctk.CTkButton(self, text="+", width=28, command=lambda: self._add(1))
        self.plus.grid(row=1, column=2, padx=(2, 6), pady=8)

    def _add(self, steps: int) -> None:
        self.set_cents(max(0, self.cents + steps * STEP_CENTS))
        self._on_change()

    def set_cents(self, cents: int) -> None:
        self.cents = cents
        self.amount.configure(text=format_cents(cents))

    def set_enabled(self, enabled: bool) -> None:
        state = "normal" if enabled else "disabled"
        self.minus.configure(state=state)
        self.plus.configure(state=state)


class BetPanel(ctk.CTkFrame):
    """All the bets of the current wheel, and their total."""

    def __init__(self, master, on_change: Callable[[], None] = lambda: None, **kwargs) -> None:
        super().__init__(master, fg_color=UI["panel"], **kwargs)
        self._on_change = on_change
        self.row = ctk.CTkFrame(self, fg_color="transparent")
        self.row.pack(padx=8, pady=(8, 4))
        bottom = ctk.CTkFrame(self, fg_color="transparent")
        bottom.pack(fill="x", padx=12, pady=(0, 8))
        self.total = ctk.CTkLabel(bottom, text="", text_color=UI["muted"])
        self.total.pack(side="left")
        self.clear = ctk.CTkButton(bottom, text="Clear bets", width=90, fg_color=UI["box"],
                                   command=self.clear_bets)
        self.clear.pack(side="right")
        self.sectors: list[SectorBet] = []

    def show(self, wheel: Wheel, colors: list[str]) -> None:
        """One box per sector of a new wheel; the bets start at zero."""
        for widget in self.sectors:
            widget.destroy()
        self.sectors = [
            SectorBet(self.row, colors[i], s.multiplier_x100, self._changed)
            for i, s in enumerate(wheel.sectors)
        ]
        for column, widget in enumerate(self.sectors):
            widget.grid(row=0, column=column, padx=4)
        self._update_total()

    def bets_cents(self) -> list[int]:
        return [widget.cents for widget in self.sectors]

    def clear_bets(self) -> None:
        for widget in self.sectors:
            widget.set_cents(0)
        self._changed()

    def set_enabled(self, enabled: bool) -> None:
        for widget in self.sectors:
            widget.set_enabled(enabled)
        self.clear.configure(state="normal" if enabled else "disabled")

    def _changed(self) -> None:
        self._update_total()
        self._on_change()

    def _update_total(self) -> None:
        self.total.configure(text=f"Total bet: {format_cents(sum(self.bets_cents()))}")
