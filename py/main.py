"""Starts the game.

    python py/main.py                      # the library built by make
    python py/main.py --library path.dll   # another build of the library
    python py/main.py --mock               # no library: the pure-Python stand-in

"make run" does the first, after building the library.
"""

from __future__ import annotations

import argparse
import sys
import tkinter
from tkinter import messagebox

from wof import (
    Balance,
    BalanceFileError,
    LibraryNotFoundError,
    ProtocolError,
    open_library,
)


def parse_arguments(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Wheel of Fortune")
    parser.add_argument("--library", help="path of the game library (.dll, .so, .dylib)")
    parser.add_argument("--mock", action="store_true",
                        help="play with the pure-Python stand-in, without the library "
                             "(for development: its random numbers are predictable)")
    parser.add_argument("--balance", help="path of the balance file "
                                          "(default: the user's data folder)")
    parser.add_argument("--no-splash", action="store_true", help="skip the opening screen")
    return parser.parse_args(argv)


def show_error(title: str, text: str) -> None:
    """Shows an error in the terminal and, if possible, in a window."""
    print(f"{title}: {text}", file=sys.stderr)
    try:
        root = tkinter.Tk()
        root.withdraw()
        messagebox.showerror(title, text, parent=root)
        root.destroy()
    except tkinter.TclError:
        pass  # no display: the terminal message is enough


def ask_start_over(error: BalanceFileError) -> bool:
    """Asks whether to start again with a new balance. Without a display, explains in the
    terminal and answers no: the damaged file is never replaced without asking."""
    try:
        root = tkinter.Tk()
    except tkinter.TclError:
        print(f"Balance: {error}\nDelete or move that file to start again.", file=sys.stderr)
        return False
    root.withdraw()
    answer = messagebox.askyesno(
        "Balance",
        f"{error}\n\nStart again with €1,000.00? The damaged file is kept next to it, "
        "as balance.json.damaged.",
        parent=root,
    )
    root.destroy()
    return answer


def main(argv: list[str] | None = None) -> int:
    args = parse_arguments(argv)
    try:
        library = open_library(args.library, mock=args.mock)
    except (LibraryNotFoundError, ProtocolError) as error:
        show_error("Game library", str(error))
        return 1
    except OSError as error:  # found, but not loadable: built for another system?
        show_error("Game library", f"The game library could not be loaded: {error}")
        return 1

    try:
        balance = Balance(args.balance)
    except BalanceFileError as error:
        if not ask_start_over(error):
            return 1
        balance = Balance.start_over(args.balance)

    # Only now: customtkinter is needed for the window, not to report the errors above
    import customtkinter as ctk

    from wof.gui import App

    ctk.set_appearance_mode("dark")
    game = library.new_game()  # unpredictable random numbers: real play
    App(library, game, balance, splash=not args.no_splash).mainloop()
    return 0


if __name__ == "__main__":
    sys.exit(main())
