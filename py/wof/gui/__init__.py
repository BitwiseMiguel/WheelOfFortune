"""The graphical interface (customtkinter). Imported only by main.py: the rest of the package
works without customtkinter installed."""

from .app import App, GameScreen

__all__ = ["App", "GameScreen"]
