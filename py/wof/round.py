"""One round of the game: the bets, the spin, the winnings and the balance, in that order.

The round is decided and saved BEFORE anything is shown: the interface gets the result and
only animates it. Closing the game during the animation changes nothing.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

from .balance import MAX_CENTS, Balance, InsufficientFundsError
from .core import check_int


@dataclass(frozen=True)
class RoundResult:
    winner: int  # index of the winning sector
    bet_cents: int  # everything that was bet, on all sectors
    won_cents: int  # what the bet on the winning sector paid (0 if there was none)
    balance_cents: int  # the balance after the round, already saved


def play_round(game, balance: Balance, bets_cents: Sequence[int]) -> RoundResult:
    """Plays one round on the current wheel of `game`.

    bets_cents[i] is the bet on sector i, in cents (0 for no bet). Raises ValueError if the
    bets do not match the wheel or add up to nothing, and InsufficientFundsError if they add
    up to more than the balance. In both cases nothing happens: no spin, no change.
    """
    wheel = game.wheel()
    if len(bets_cents) != len(wheel):
        raise ValueError(f"{len(bets_cents)} bets for a wheel of {len(wheel)} sectors")
    for i, bet in enumerate(bets_cents):
        check_int(bet, f"bets_cents[{i}]", 0, MAX_CENTS)
    total = sum(bets_cents)
    if total == 0:
        raise ValueError("there is no bet")
    if not balance.can_afford(total):
        raise InsufficientFundsError(
            f"the bets ({total} cents) are larger than the balance ({balance.cents} cents)"
        )

    winner = game.spin()
    won = game.payout(bets_cents[winner], wheel.sectors[winner].multiplier_x100)
    new_balance = balance.settle(total, won)
    return RoundResult(winner, total, won, new_balance)
