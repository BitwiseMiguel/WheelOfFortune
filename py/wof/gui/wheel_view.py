"""The wheel: drawn from the exact weights, and animated towards a result already decided."""

from __future__ import annotations

import math
import time
import tkinter as tk
from collections.abc import Callable

import customtkinter as ctk

from ..core import Wheel
from . import geometry
from .colors import UI

FRAME_MS = 16  # about 60 frames per second
LABEL_MIN_DEGREES = 14  # smaller sectors are too thin for their multiplier


class WheelView(ctk.CTkFrame):
    def __init__(self, master, size: int = 420, **kwargs) -> None:
        super().__init__(master, fg_color=UI["background"], **kwargs)
        self.size = size
        self.canvas = tk.Canvas(
            self, width=size, height=size, bg=UI["background"], highlightthickness=0
        )
        self.canvas.pack()
        self.wheel: Wheel | None = None
        self.colors: list[str] = []
        self.rotation = 0.0
        self._animation: str | None = None

    @property
    def spinning(self) -> bool:
        return self._animation is not None

    def show(self, wheel: Wheel, colors: list[str]) -> None:
        """Draws a new wheel, unturned."""
        self.wheel, self.colors, self.rotation = wheel, colors, 0.0
        self._redraw()

    def spin_to(
        self,
        sector: int,
        fraction: float,
        on_done: Callable[[], None],
        duration: float = 4.0,
    ) -> None:
        """Turns the wheel until `sector` (already decided by the library) is under the
        pointer, at `fraction` of its width, then calls on_done."""
        assert self.wheel is not None and not self.spinning
        start_rotation = self.rotation
        end_rotation = geometry.target_rotation(start_rotation, self.wheel, sector, fraction)
        started = time.monotonic()

        def frame() -> None:
            t = (time.monotonic() - started) / duration if duration > 0 else 1.0
            progress = geometry.ease_out(t)
            self.rotation = start_rotation + (end_rotation - start_rotation) * progress
            self._redraw()
            if t >= 1.0:
                self.rotation = end_rotation % 360
                self._animation = None
                on_done()
            else:
                self._animation = self.after(FRAME_MS, frame)

        frame()

    def stop(self) -> None:
        """Cancels a running animation (when the window closes)."""
        if self._animation is not None:
            self.after_cancel(self._animation)
            self._animation = None

    def _redraw(self) -> None:
        c, wheel = self.canvas, self.wheel
        c.delete("all")
        if wheel is None:
            return
        middle, radius = self.size / 2, self.size / 2 - 24
        box = (middle - radius, middle - radius, middle + radius, middle + radius)

        for index, (start, extent) in enumerate(geometry.sector_spans(wheel)):
            c.create_arc(
                *box, start=start + self.rotation, extent=extent, style=tk.PIESLICE,
                fill=self.colors[index], outline=UI["outline"], width=2,
            )
            if extent >= LABEL_MIN_DEGREES:
                angle = math.radians(start + extent / 2 + self.rotation)
                x = middle + 0.66 * radius * math.cos(angle)
                y = middle - 0.66 * radius * math.sin(angle)  # screen y grows downwards
                text = f"x{wheel.sectors[index].multiplier_x100 / 100:.2f}"
                c.create_text(x, y, text=text, fill="white", font=("Arial", 13, "bold"))

        c.create_oval(middle - 10, middle - 10, middle + 10, middle + 10,
                      fill=UI["outline"], outline="")
        # The pointer, at the top, pointing down into the wheel
        top = middle - radius
        c.create_polygon(middle - 14, top - 18, middle + 14, top - 18, middle, top + 14,
                         fill=UI["pointer"], outline=UI["outline"], width=2)
