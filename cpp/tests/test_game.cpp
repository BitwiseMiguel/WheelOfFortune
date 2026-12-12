// Tests of the game rules: the game definition, the wheels, the spins and the payouts.

#include <cstdint>
#include <limits>
#include <vector>

#include "catch.hpp"
#include "mystic.hpp"
#include "support.hpp"
#include "wof/game.hpp"

using wof::Engine;
using wof::Error;
using wof::GameDefinition;
using wof::RNG;
using wof::Status;
using wof::total_weight;

// Every definition used below must be checked at compile time like the real games are
static_assert(test::mystic.is_valid());

namespace {

/// Runs f and returns the status of the wof::Error it throws (Status::Ok if none).
template <class F>
Status status_of(F &&f) {
    try {
        f();
    } catch (const Error &e) {
        return e.status();
    }
    return Status::Ok;
}

/// RTP of one sector in basis points, rounded down: P(sector) * multiplier.
std::uint64_t sector_rtp_basis_points(const wof::Sector &s) {
    return std::uint64_t{s.weight} * s.multiplier_x100 * 100 / total_weight;
}

} // namespace

TEST_CASE("GameDefinition: limits", "[definition]") {
    const GameDefinition &d = test::mystic;

    SECTION("the numbers of MysticWheel") {
        // 95.00% x 360'000'000 x 100
        CHECK(d.payout_numerator() == 34'200'000'000);
        CHECK(d.min_weight() == 6'838'633);
        CHECK(d.max_weight() == 338'613'861);
    }

    SECTION("min_weight is exactly the smallest weight within the largest multiplier") {
        CHECK(d.multiplier_for(d.min_weight()) <= d.max_multiplier_x100);
        CHECK(d.multiplier_for(d.min_weight() - 1) > d.max_multiplier_x100);
    }

    SECTION("max_weight is exactly the largest weight within the smallest multiplier") {
        CHECK(d.multiplier_for(d.max_weight()) >= d.min_multiplier_x100);
        CHECK(d.multiplier_for(d.max_weight() + 1) < d.min_multiplier_x100);
    }

    SECTION("largest_weight_for is exactly the largest weight with that multiplier") {
        // 34'200'000'000 / 316 = 108'227'848.1
        CHECK(d.largest_weight_for(316) == 108'227'848);
        CHECK(d.multiplier_for(108'227'848) == 316);
        CHECK(d.multiplier_for(108'227'849) == 315);
    }

    SECTION("multipliers are rounded down") {
        // 34'200'000'000 / 180'000'000 = 190 exactly; / 108'000'000 = 316.67 -> 316
        CHECK(d.multiplier_for(180'000'000) == 190);
        CHECK(d.multiplier_for(108'000'000) == 316);
    }
}

TEST_CASE("GameDefinition: validation", "[definition]") {
    SECTION("MysticWheel is valid") {
        CHECK(test::mystic.is_valid());
    }

    SECTION("invalid values are rejected") {
        auto check_invalid = [&](auto change) {
            GameDefinition copy = test::mystic;
            change(copy);
            return !copy.is_valid();
        };

        CHECK(check_invalid([](GameDefinition &g) { g.name = nullptr; }));
        CHECK(check_invalid([](GameDefinition &g) { g.name = ""; }));
        CHECK(check_invalid([](GameDefinition &g) { g.version = nullptr; }));
        CHECK(check_invalid([](GameDefinition &g) { g.rtp_basis_points = 0; }));
        CHECK(check_invalid([](GameDefinition &g) { g.rtp_basis_points = 10'001; }));
        CHECK(check_invalid([](GameDefinition &g) { g.min_multiplier_x100 = 0; }));
        CHECK(check_invalid([](GameDefinition &g) { g.min_multiplier_x100 = 6000; }));
        CHECK(check_invalid([](GameDefinition &g) { g.min_sectors = 1; }));
        CHECK(check_invalid([](GameDefinition &g) { g.min_sectors = 5; }));
        CHECK(check_invalid([](GameDefinition &g) { g.max_sectors = 65; }));
    }

    SECTION("a definition where no wheel fits the multipliers is rejected") {
        // Two sectors can cover at most 2 x max_weight: with x4.00 as the smallest multiplier
        // a sector is at most 85'500'000, and two of them cannot fill 360'000'000
        GameDefinition too_few = test::mystic;
        too_few.min_multiplier_x100 = 400;
        CHECK_FALSE(too_few.is_valid());

        // 64 sectors of at least 6'838'633 need more than 360'000'000
        GameDefinition too_many = test::mystic;
        too_many.max_sectors = 64;
        CHECK_FALSE(too_many.is_valid());
    }

    SECTION("a multiplier too small for any weight is rejected, without overflow") {
        GameDefinition d = test::mystic;
        d.rtp_basis_points = 10'000;
        d.min_multiplier_x100 = 1;
        d.max_multiplier_x100 = 1;
        CHECK(d.min_weight() > total_weight);
        CHECK_FALSE(d.is_valid());
    }
}

TEST_CASE("Engine: construction", "[engine]") {
    SECTION("an invalid definition is rejected") {
        GameDefinition d = test::mystic;
        d.rtp_basis_points = 0;
        CHECK(status_of([&] { Engine engine(d, RNG(1)); }) == Status::InvalidArgument);
    }

    SECTION("by default the engine has its own unpredictable RNG") {
        Engine engine(test::mystic);
        CHECK(engine.new_wheel(4).sectors.size() == 4);
    }

    SECTION("there is no wheel until new_wheel is called") {
        Engine engine(test::mystic, RNG(1));
        CHECK_FALSE(engine.has_wheel());
        CHECK(status_of([&] { (void)engine.wheel(); }) == Status::NoWheel);
        CHECK(status_of([&] { (void)engine.spin(); }) == Status::NoWheel);
    }
}

TEST_CASE("Engine: new_wheel", "[engine]") {
    Engine engine(test::mystic, RNG(2026));
    const GameDefinition &d = test::mystic;

    SECTION("the number of sectors must be within the limits") {
        CHECK(status_of([&] { engine.new_wheel(1); }) == Status::InvalidArgument);
        CHECK(status_of([&] { engine.new_wheel(5); }) == Status::InvalidArgument);
    }

    SECTION("every wheel follows the rules") {
        for (std::uint32_t n = d.min_sectors; n <= d.max_sectors; ++n) {
            for (int i = 0; i < 2000; ++i) {
                const wof::Wheel &wheel = engine.new_wheel(n);
                REQUIRE(wheel.sectors.size() == n);

                std::uint64_t sum = 0;
                for (const wof::Sector &s : wheel.sectors) {
                    sum += s.weight;
                    REQUIRE(s.weight >= d.min_weight());
                    REQUIRE(s.weight <= d.max_weight());
                    REQUIRE(s.multiplier_x100 == d.multiplier_for(s.weight));
                    REQUIRE(s.multiplier_x100 >= d.min_multiplier_x100);
                    REQUIRE(s.multiplier_x100 <= d.max_multiplier_x100);
                    // Never above the RTP: the multiplier is floor(N / weight), rounded
                    // down, so weight * multiplier <= N < weight * (multiplier + 1)
                    const std::uint64_t w = s.weight;
                    REQUIRE(w * s.multiplier_x100 <= d.payout_numerator());
                    REQUIRE(w * (s.multiplier_x100 + 1) > d.payout_numerator());
                    REQUIRE(sector_rtp_basis_points(s) <= d.rtp_basis_points);
                }
                REQUIRE(sum == total_weight);
            }
        }
    }

    SECTION("every sector but the last is grown back to the RTP") {
        // A grown sector has the largest weight for its multiplier, so the rounding down of
        // the multiplier costs it less than multiplier / payout_numerator: below 0.00002%.
        // The last sector fills what is left; rarely, growing a sector does not fit either.
        const std::uint64_t n_payout = d.payout_numerator();
        for (std::uint32_t n = d.min_sectors; n <= d.max_sectors; ++n) {
            int wheels_with_one_or_none = 0;
            constexpr int wheels = 2000;
            for (int i = 0; i < wheels; ++i) {
                int not_grown = 0;
                for (const wof::Sector &s : engine.new_wheel(n).sectors) {
                    const std::uint64_t w = s.weight;
                    if (w == d.largest_weight_for(s.multiplier_x100))
                        REQUIRE(w * s.multiplier_x100 + s.multiplier_x100 > n_payout);
                    else
                        ++not_grown;
                }
                wheels_with_one_or_none += not_grown <= 1;
            }
            CAPTURE(n);
            CHECK(wheels_with_one_or_none >= wheels * 98 / 100);
        }
    }

    SECTION("a sector's position says nothing about its size") {
        // Drawn in order without shuffling, the first sector would take about 48% of a
        // 4-sector wheel on average. Shuffled, every position takes 25%.
        constexpr int wheels = 20'000;
        std::vector<double> share(4, 0.0);
        for (int i = 0; i < wheels; ++i) {
            const wof::Wheel &wheel = engine.new_wheel(4);
            for (std::size_t p = 0; p < 4; ++p)
                share[p] += static_cast<double>(wheel.sectors[p].weight) / total_weight;
        }
        for (std::size_t p = 0; p < 4; ++p) {
            CAPTURE(p);
            CHECK(share[p] / wheels == Approx(0.25).margin(0.01));
        }
    }

    SECTION("the extreme multipliers can come out") {
        bool saw_max = false, saw_near_min = false;
        for (int i = 0; i < 20'000 && !(saw_max && saw_near_min); ++i) {
            for (const wof::Sector &s : engine.new_wheel(4).sectors) {
                saw_max |= s.multiplier_x100 == d.max_multiplier_x100;
                saw_near_min |= s.multiplier_x100 <= d.min_multiplier_x100 + 10;
            }
        }
        CHECK(saw_max);
        CHECK(saw_near_min);
    }

    SECTION("a failed new_wheel keeps the previous wheel") {
        const wof::Wheel before = engine.new_wheel(3);
        CHECK(status_of([&] { engine.new_wheel(9); }) == Status::InvalidArgument);
        CHECK(engine.wheel() == before);
    }
}

TEST_CASE("Engine: reproducibility", "[engine]") {
    SECTION("the same seed gives the same wheels and spins") {
        Engine a(test::mystic, RNG(7)), b(test::mystic, RNG(7));
        for (int i = 0; i < 100; ++i) {
            REQUIRE(a.new_wheel(4) == b.new_wheel(4));
            REQUIRE(a.spin() == b.spin());
        }
    }

    SECTION("different seeds give different wheels") {
        Engine a(test::mystic, RNG(7)), b(test::mystic, RNG(8));
        int equal = 0;
        for (int i = 0; i < 100; ++i)
            equal += a.new_wheel(4) == b.new_wheel(4);
        CHECK(equal == 0);
    }
}

TEST_CASE("Engine: spin", "[engine]") {
    Engine engine(test::mystic, RNG(99));

    SECTION("each sector wins in proportion to its size") {
        for (std::uint32_t n = 2; n <= 4; ++n) {
            const wof::Wheel wheel = engine.new_wheel(n);
            std::vector<double> expected;
            for (const wof::Sector &s : wheel.sectors)
                expected.push_back(static_cast<double>(s.weight) / total_weight);

            std::vector<std::uint64_t> wins(n, 0);
            for (int i = 0; i < 200'000; ++i) {
                const std::uint32_t winner = engine.spin();
                REQUIRE(winner < n);
                ++wins[winner];
            }
            CAPTURE(n);
            CHECK(test::chi_square(wins, expected) < test::chi2_p001[n - 1]);
        }
    }

    SECTION("spinning does not change the wheel") {
        const wof::Wheel wheel = engine.new_wheel(4);
        for (int i = 0; i < 10; ++i)
            (void)engine.spin();
        CHECK(engine.wheel() == wheel);
    }
}

TEST_CASE("payout_cents", "[payout]") {
    SECTION("exact in integers, where floating point loses a cent") {
        // 1.00 EUR at x2.01: 201 cents. As doubles, 100 * 2.01 = 200.99999999999997
        CHECK(wof::payout_cents(100, 201) == 201);
    }

    SECTION("rounded down to the cent") {
        // 1.99 EUR at x1.01 = 2.0099 EUR -> 2.00 EUR
        CHECK(wof::payout_cents(199, 101) == 200);
    }

    SECTION("no bet, no payout") {
        CHECK(wof::payout_cents(0, 5000) == 0);
    }

    SECTION("a bet too large for 64 bits is rejected") {
        const auto huge = std::numeric_limits<std::uint64_t>::max() / 100;
        CHECK(status_of([&] { (void)wof::payout_cents(huge, 5000); }) == Status::InvalidArgument);
    }
}
