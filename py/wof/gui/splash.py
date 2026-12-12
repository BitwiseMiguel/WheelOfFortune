"""The opening screen: the logo, for a moment or until a click or a key."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

import customtkinter as ctk
from PIL import Image

from .colors import UI

LOGO = Path(__file__).resolve().parents[2] / "assets" / "MysticWheelLogo.png"


class Splash(ctk.CTkFrame):
    def __init__(self, master, on_done: Callable[[], None], seconds: float = 2.5) -> None:
        super().__init__(master, fg_color=UI["background"])
        self._on_done = on_done
        self._done = False
        image = Image.open(LOGO)
        self._logo = ctk.CTkImage(light_image=image, dark_image=image, size=(520, 520))
        label = ctk.CTkLabel(self, image=self._logo, text="")
        label.pack(expand=True)
        ctk.CTkLabel(self, text="Click or press any key to start",
                     text_color=UI["muted"]).pack(pady=(0, 16))

        for widget in (self, label):
            widget.bind("<Button-1>", lambda _event: self.finish())
        master.bind("<Key>", lambda _event: self.finish())
        self._timer = self.after(int(seconds * 1000), self.finish)

    def finish(self) -> None:
        """Ends the splash once, however it was ended."""
        if self._done:
            return
        self._done = True
        self.after_cancel(self._timer)
        self.master.unbind("<Key>")
        self._on_done()
