// Tests of wof::RNG. They check the promises of wof/rng.hpp, not Alelus itself: if you
// replace the implementation in cpp/src/rng.cpp, these tests tell you whether the new one
// still behaves as the game expects.
//
// The statistical tests use fixed seeds, so they always pass or always fail, never
// "sometimes". Critical values: chi-square at p = 0.001.

#include <algorithm>
#include <cstdint>
#include <numeric>
#include <utility>
#include <vector>

#include "catch.hpp"
#include "support.hpp"
#include "wof/rng.hpp"

using wof::RNG;

TEST_CASE("RNG: construction", "[rng]") {
    SECTION("the unpredictable generator can be created and used") {
        RNG rng;
        const auto v = rng.uniform_int(1, 6);
        CHECK(v >= 1);
        CHECK(v <= 6);
    }

    SECTION("the same seed gives the same numbers") {
        RNG a(42), b(42);
        for (int i = 0; i < 100; ++i)
            REQUIRE(a.uniform_int(0, 1'000'000) == b.uniform_int(0, 1'000'000));
    }

    SECTION("different seeds give different numbers") {
        RNG a(1), b(2);
        int equal = 0;
        for (int i = 0; i < 100; ++i)
            equal += a.uniform_int(0, 1'000'000) == b.uniform_int(0, 1'000'000);
        CHECK(equal < 5);
    }

    SECTION("two unpredictable generators do not repeat each other") {
        RNG a, b;
        int equal = 0;
        for (int i = 0; i < 100; ++i)
            equal += a.uniform_int(0, 1'000'000) == b.uniform_int(0, 1'000'000);
        CHECK(equal < 5);
    }

    SECTION("moving keeps the sequence") {
        RNG a(7), reference(7);
        RNG b = std::move(a);
        for (int i = 0; i < 10; ++i)
            REQUIRE(b.uniform_int(0, 1000) == reference.uniform_int(0, 1000));
    }
}

TEST_CASE("RNG: uniform_int", "[rng]") {
    RNG rng(100);

    SECTION("both ends are included, and nothing outside them comes out") {
        std::vector<std::uint64_t> seen(4, 0);
        for (int i = 0; i < 40'000; ++i) {
            const auto v = rng.uniform_int(10, 13);
            REQUIRE(v >= 10);
            REQUIRE(v <= 13);
            ++seen[v - 10];
        }
        CHECK(test::chi_square(seen, {0.25, 0.25, 0.25, 0.25}) < test::chi2_p001[3]);
    }

    SECTION("a range of one value") {
        CHECK(rng.uniform_int(42, 42) == 42);
    }

    SECTION("the ranges the game uses") {
        for (int i = 0; i < 10'000; ++i) {
            const auto v = rng.uniform_int(6'840'000, 338'613'861);
            REQUIRE(v >= 6'840'000);
            REQUIRE(v <= 338'613'861);
        }
    }
}

TEST_CASE("RNG: weighted_index", "[rng]") {
    RNG rng(200);

    SECTION("frequencies follow the weights") {
        const std::vector<std::uint64_t> weights{50, 30, 15, 5};
        std::vector<std::uint64_t> seen(weights.size(), 0);
        for (int i = 0; i < 100'000; ++i)
            ++seen[rng.weighted_index(weights)];
        CHECK(test::chi_square(seen, {0.50, 0.30, 0.15, 0.05}) < test::chi2_p001[3]);
    }

    SECTION("a weight of zero is never picked") {
        const std::vector<std::uint64_t> weights{0, 1, 0, 1};
        for (int i = 0; i < 1000; ++i) {
            const auto index = rng.weighted_index(weights);
            REQUIRE((index == 1 || index == 3));
        }
    }

    SECTION("weights as large as the game's (total 360'000'000)") {
        const std::vector<std::uint64_t> weights{6'840'000, 353'160'000};
        std::vector<std::uint64_t> seen(2, 0);
        for (int i = 0; i < 100'000; ++i)
            ++seen[rng.weighted_index(weights)];
        CHECK(test::chi_square(seen, {0.019, 0.981}) < test::chi2_p001[1]);
    }
}

TEST_CASE("RNG: shuffle", "[rng]") {
    RNG rng(300);

    SECTION("keeps the same values") {
        std::vector<std::uint64_t> v(20);
        std::iota(v.begin(), v.end(), 0);
        rng.shuffle(v);
        std::vector<std::uint64_t> sorted = v;
        std::sort(sorted.begin(), sorted.end());
        for (std::uint64_t i = 0; i < 20; ++i)
            REQUIRE(sorted[i] == i);
    }

    SECTION("all 6 orders of 3 values are equally likely") {
        std::vector<std::uint64_t> seen(6, 0);
        for (int i = 0; i < 60'000; ++i) {
            std::vector<std::uint64_t> v{0, 1, 2};
            rng.shuffle(v);
            ++seen[v[0] * 2 + (v[1] > v[2] ? 1 : 0)]; // a number 0..5 for each order
        }
        CHECK(test::chi_square(seen, std::vector<double>(6, 1.0 / 6)) < test::chi2_p001[5]);
    }

    SECTION("an empty or one-element list is fine") {
        std::vector<std::uint64_t> empty, one{9};
        rng.shuffle(empty);
        rng.shuffle(one);
        CHECK(one[0] == 9);
    }
}
