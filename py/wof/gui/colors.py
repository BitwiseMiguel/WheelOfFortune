"""The colours of the interface. Sector colours are fixed, not random, so the same position
always has the same colour and every colour is easy to tell apart."""

from __future__ import annotations

import colorsys

UI = {
    "background": "#1f1f24",
    "panel": "#2a2a31",
    "box": "#36363f",
    "text": "#ececf1",
    "muted": "#9a9aa6",
    "win": "#4caf50",
    "loss": "#ef5350",
    "pointer": "#f5f5f5",
    "outline": "#15151a",
}

# Twelve colours that stay distinct from each other and readable with white text
SECTOR_COLORS = [
    "#3b82f6", "#f59e0b", "#10b981", "#ef4444", "#8b5cf6", "#06b6d4",
    "#ec4899", "#84cc16", "#f97316", "#6366f1", "#14b8a6", "#e11d48",
]


def sector_colors(count: int) -> list[str]:
    """`count` sector colours: the fixed palette, then evenly spaced hues if more are needed."""
    if count <= len(SECTOR_COLORS):
        return SECTOR_COLORS[:count]
    extra = count - len(SECTOR_COLORS)
    hues = [colorsys.hsv_to_rgb(i / extra, 0.65, 0.85) for i in range(extra)]
    return SECTOR_COLORS + [
        "#{:02x}{:02x}{:02x}".format(*(round(c * 255) for c in rgb)) for rgb in hues
    ]
