"""The rules of the game, through the Python interface. Every test runs on the real library
and on the mock (see the `library` fixture), so the two cannot drift apart."""

from __future__ import annotations

import pytest

from wof import WofError
from wof.core import ERR_INVALID_ARGUMENT, ERR_NO_WHEEL

TOTAL = 360_000_000
NUMERATOR = 9500 * TOTAL * 100 // 10_000  # RTP * total weight * 100: multiplier = this / weight

# Critical values of the chi-square distribution at p = 0.001, by degrees of freedom. The
# tests use fixed seeds, so they always pass or always fail, never "sometimes".
CHI2_P001 = {1: 10.828, 2: 13.816, 3: 16.266}


def chi_square(observed: list[int], probabilities: list[float]) -> float:
    total = sum(observed)
    return sum((o - p * total) ** 2 / (p * total) for o, p in zip(observed, probabilities))


class TestInfo:
    def test_the_rules_of_mysticwheel(self, library):
        info = library.info
        assert info.protocol == 1
        assert (info.min_sectors, info.max_sectors) == (2, 4)
        assert info.total_weight == TOTAL
        assert info.rtp_basis_points == 9500
        assert (info.min_multiplier_x100, info.max_multiplier_x100) == (101, 5000)

    def test_the_name(self, library):
        assert library.info.name.startswith("MysticWheel_v1.0")

    def test_the_mock_says_it_is_a_mock(self):
        from wof import MockLibrary

        assert MockLibrary().info.name.endswith("(mock)")


class TestWheel:
    def test_every_wheel_follows_the_rules(self, game):
        for sectors in (2, 3, 4):
            for _ in range(300):
                wheel = game.new_wheel(sectors)
                assert len(wheel) == sectors
                assert sum(s.weight for s in wheel.sectors) == TOTAL
                for s in wheel.sectors:
                    assert s.multiplier_x100 == NUMERATOR // s.weight
                    assert 101 <= s.multiplier_x100 <= 5000
                    # Never above the RTP
                    assert s.weight * s.multiplier_x100 <= NUMERATOR

    def test_every_sector_but_the_last_is_grown_back_to_the_rtp(self, game):
        wheels, at_most_one_not_grown = 1000, 0
        for _ in range(wheels):
            sectors = game.new_wheel(4).sectors
            not_grown = sum(s.weight != NUMERATOR // s.multiplier_x100 for s in sectors)
            at_most_one_not_grown += not_grown <= 1
        assert at_most_one_not_grown >= wheels * 98 // 100

    def test_a_sectors_position_says_nothing_about_its_size(self, game):
        wheels, share = 5000, [0.0] * 4
        for _ in range(wheels):
            for position, s in enumerate(game.new_wheel(4).sectors):
                share[position] += s.weight / TOTAL
        for total in share:
            assert total / wheels == pytest.approx(0.25, abs=0.02)

    def test_wheel_returns_the_current_wheel(self, game):
        wheel = game.new_wheel(3)
        assert game.wheel() == wheel

    def test_a_sector_count_outside_the_limits_is_rejected(self, game):
        for sectors in (0, 1, 5):
            with pytest.raises(WofError) as error:
                game.new_wheel(sectors)
            assert error.value.status == ERR_INVALID_ARGUMENT

    def test_a_failed_new_wheel_keeps_the_previous_wheel(self, game):
        wheel = game.new_wheel(3)
        with pytest.raises(WofError):
            game.new_wheel(9)
        assert game.wheel() == wheel

    def test_there_is_no_wheel_before_new_wheel(self, game):
        with pytest.raises(WofError) as error:
            game.wheel()
        assert error.value.status == ERR_NO_WHEEL


class TestSpin:
    def test_each_sector_wins_in_proportion_to_its_size(self, game):
        for sectors in (2, 3, 4):
            wheel = game.new_wheel(sectors)
            wins = [0] * sectors
            for _ in range(100_000):
                wins[game.spin()] += 1
            expected = [s.weight / TOTAL for s in wheel.sectors]
            assert chi_square(wins, expected) < CHI2_P001[sectors - 1]

    def test_there_is_no_spin_before_new_wheel(self, game):
        with pytest.raises(WofError) as error:
            game.spin()
        assert error.value.status == ERR_NO_WHEEL


class TestReproducibility:
    def test_the_same_seed_gives_the_same_wheels_and_spins(self, library):
        with library.new_game(seed=7) as a, library.new_game(seed=7) as b:
            for _ in range(50):
                assert a.new_wheel(4) == b.new_wheel(4)
                assert a.spin() == b.spin()

    def test_different_seeds_give_different_wheels(self, library):
        with library.new_game(seed=7) as a, library.new_game(seed=8) as b:
            assert [a.new_wheel(4) for _ in range(20)] != [b.new_wheel(4) for _ in range(20)]

    def test_an_unpredictable_game_works(self, library):
        with library.new_game() as game:
            assert len(game.new_wheel(4)) == 4


class TestPayout:
    def test_exact_in_integers(self, library):
        # 1.00 EUR at x2.01: 201 cents. As floats, 100 * 2.01 = 200.99999999999997
        assert library.payout(100, 201) == 201

    def test_rounded_down_to_the_cent(self, library):
        assert library.payout(199, 101) == 200

    def test_the_game_pays_like_the_library(self, game):
        assert game.payout(500, 237) == 1185

    def test_a_result_too_large_for_64_bits_is_rejected(self, library):
        with pytest.raises(WofError) as error:
            library.payout(2**64 // 100, 5000)
        assert error.value.status == ERR_INVALID_ARGUMENT


class TestArguments:
    """ctypes would turn -1 into 4294967295 without a word: every number is checked first."""

    @pytest.mark.parametrize("value", [-1, 2**32])
    def test_sectors_out_of_range(self, game, value):
        with pytest.raises(ValueError):
            game.new_wheel(value)

    @pytest.mark.parametrize("value", [3.0, "3", True, None])
    def test_sectors_of_the_wrong_type(self, game, value):
        with pytest.raises(TypeError):
            game.new_wheel(value)

    def test_a_negative_bet(self, library):
        with pytest.raises(ValueError):
            library.payout(-100, 201)

    def test_a_float_bet(self, library):
        with pytest.raises(TypeError):
            library.payout(1.0, 201)

    @pytest.mark.parametrize("seed", [-1, 2**64])
    def test_a_seed_out_of_range(self, library, seed):
        with pytest.raises(ValueError):
            library.new_game(seed=seed)


class TestClosing:
    def test_closing_twice_does_nothing(self, library):
        game = library.new_game(seed=1)
        game.close()
        game.close()

    def test_a_closed_game_cannot_be_used(self, library):
        game = library.new_game(seed=1)
        game.new_wheel(2)
        game.close()
        with pytest.raises(ValueError):
            game.spin()
        with pytest.raises(ValueError):
            game.new_wheel(2)

    def test_a_with_block_closes_the_game(self, library):
        with library.new_game(seed=1) as game:
            game.new_wheel(2)
        with pytest.raises(ValueError):
            game.wheel()
