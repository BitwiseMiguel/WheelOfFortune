"""A whole round: bets, spin, winnings and balance. Runs on the real library and on the mock."""

from __future__ import annotations

import pytest

from wof import Balance, InsufficientFundsError, play_round
from wof import balance as balance_module


@pytest.fixture
def balance(tmp_path) -> Balance:
    return Balance(tmp_path / "balance.json")


class TestRound:
    def test_the_result_adds_up(self, game, balance):
        wheel = game.new_wheel(3)
        bets = [500, 0, 200]
        result = play_round(game, balance, bets)
        multiplier = wheel.sectors[result.winner].multiplier_x100
        assert result.bet_cents == 700
        assert result.won_cents == bets[result.winner] * multiplier // 100
        assert result.balance_cents == 100_000 - 700 + result.won_cents
        assert balance.cents == result.balance_cents

    def test_the_result_is_saved_before_play_round_returns(self, game, tmp_path):
        game.new_wheel(2)
        result = play_round(game, Balance(tmp_path / "balance.json"), [100, 100])
        assert Balance(tmp_path / "balance.json").cents == result.balance_cents

    def test_a_bet_on_a_losing_sector_is_lost(self, game, balance):
        game.new_wheel(2)
        for _ in range(50):
            before = balance.cents
            result = play_round(game, balance, [100, 0])
            if result.winner == 1:
                assert result.won_cents == 0
                assert balance.cents == before - 100
                return
        pytest.fail("sector 1 never won in 50 rounds")

    def test_the_same_seed_plays_the_same_rounds(self, library, tmp_path):
        results = []
        for name in ("a", "b"):
            balance = Balance(tmp_path / f"{name}.json")
            with library.new_game(seed=11) as game:
                game.new_wheel(4)
                results.append([play_round(game, balance, [100, 200, 0, 50]) for _ in range(20)])
        assert results[0] == results[1]


class TestNothingHappens:
    """An invalid round neither spins nor touches the balance."""

    def test_no_bet(self, game, balance):
        game.new_wheel(2)
        with pytest.raises(ValueError, match="no bet"):
            play_round(game, balance, [0, 0])
        assert balance.cents == 100_000

    def test_bets_that_do_not_match_the_wheel(self, game, balance):
        game.new_wheel(3)
        with pytest.raises(ValueError, match="3 sectors"):
            play_round(game, balance, [100, 100])

    def test_more_than_the_balance(self, game, balance):
        game.new_wheel(2)
        with pytest.raises(InsufficientFundsError):
            play_round(game, balance, [60_000, 40_001])
        assert balance.cents == 100_000

    def test_a_negative_bet(self, game, balance):
        game.new_wheel(2)
        with pytest.raises(ValueError):
            play_round(game, balance, [200, -100])
        assert balance.cents == 100_000

    def test_no_spin_is_used_by_an_invalid_round(self, library, tmp_path):
        # Two games with the same seed: an invalid round in one must not shift its numbers
        with library.new_game(seed=3) as a, library.new_game(seed=3) as b:
            a.new_wheel(2)
            b.new_wheel(2)
            with pytest.raises(ValueError):
                play_round(a, Balance(tmp_path / "a.json"), [0, 0])
            assert a.spin() == b.spin()


class TestReturnToPlayer:
    ROUNDS = 20_000

    def test_the_expected_return_of_the_wheels_is_just_below_95_percent(self, library):
        # Exact, without luck: for every wheel, the average return of 1.00 EUR on each sector
        # is sum(weight * multiplier) / (total_weight * 100 * sectors). Most sectors return
        # 95.00%; the last of each wheel a little less (see "How the game works").
        returns = []
        with library.new_game(seed=95) as game:
            for i in range(self.ROUNDS):
                wheel = game.new_wheel(2 + i % 3)
                paid = sum(s.weight * s.multiplier_x100 for s in wheel.sectors)
                returns.append(paid / (360_000_000 * 100 * len(wheel)))
        average = sum(returns) / len(returns)
        assert 0.949 <= average <= 0.950

    def test_the_whole_chain_returns_about_95_percent(self, library, tmp_path, monkeypatch):
        # 1.00 EUR on every sector, through the library's spins and payouts and the balance.
        # Luck moves the result by about 1.5 points over 5'000 rounds, so the margin (5
        # points) only catches real mistakes, such as a payout 100 times too large or small.
        # The seed is fixed: the test always passes or always fails, never "sometimes".
        monkeypatch.setattr(balance_module.os, "fsync", lambda fd: None)  # speed only
        balance = Balance(tmp_path / "balance.json")
        bet = won = 0
        with library.new_game(seed=95) as game:
            for i in range(5_000):
                sectors = len(game.new_wheel(2 + i % 3))
                result = play_round(game, balance, [100] * sectors)
                bet += result.bet_cents
                won += result.won_cents
                if balance.cents < 1_000:
                    balance.settle(0, 100_000)  # keep playing: this test is about the ratio
        assert won / bet == pytest.approx(0.95, abs=0.05)
