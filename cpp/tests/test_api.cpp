// Tests of the C API (wof.h): every function, through the same calls another program would
// make. The game behind the API is the test definition (test_game_definition.cpp).

#include <cstdint>
#include <cstring>
#include <limits>
#include <set>
#include <string>
#include <vector>

#include "catch.hpp"
#include "mystic.hpp"
#include "wof/wof.h"

namespace {

/// Owns a wof_game, so that a failed REQUIRE never leaks it.
struct GameHandle {
    wof_game *game = nullptr;
    ~GameHandle() {
        wof_destroy(game);
    }
};

/// The current wheel, through the API.
wof::Wheel api_wheel(const wof_game *game) {
    std::vector<std::uint32_t> weights(16), multipliers(16);
    std::uint32_t count = 0;
    REQUIRE(wof_get_wheel(game, weights.data(), multipliers.data(), 16, &count) == WOF_OK);
    wof::Wheel wheel;
    for (std::uint32_t i = 0; i < count; ++i)
        wheel.sectors.push_back({weights[i], multipliers[i]});
    return wheel;
}

} // namespace

TEST_CASE("C API: information", "[api]") {
    SECTION("the game name is <name>_v<version>") {
        CHECK(std::string(wof_game_name()) == "TestWheel_v0.0");
    }

    SECTION("wof_get_info describes the rules") {
        wof_info info{};
        REQUIRE(wof_get_info(&info) == WOF_OK);
        CHECK(info.protocol == 1);
        CHECK(info.min_sectors == 2);
        CHECK(info.max_sectors == 4);
        CHECK(info.total_weight == 360'000'000);
        CHECK(info.rtp_basis_points == 9500);
        CHECK(info.min_multiplier_x100 == 101);
        CHECK(info.max_multiplier_x100 == 5000);
    }

    SECTION("wof_get_info rejects NULL") {
        CHECK(wof_get_info(nullptr) == WOF_ERR_NULL_POINTER);
    }

    SECTION("every status code has its own description") {
        std::set<std::string> texts;
        for (int status = WOF_OK; status <= WOF_ERR_INTERNAL; ++status) {
            const char *text = wof_status_string(status);
            REQUIRE(text != nullptr);
            REQUIRE(std::strlen(text) > 0);
            texts.insert(text);
        }
        CHECK(texts.size() == 8);
        CHECK(std::string(wof_status_string(99)) == "unknown status code");
        CHECK(std::string(wof_status_string(-1)) == "unknown status code");
    }
}

TEST_CASE("C API: creating games", "[api]") {
    SECTION("an unpredictable game") {
        GameHandle h;
        REQUIRE(wof_create(&h.game) == WOF_OK);
        CHECK(h.game != nullptr);
    }

    SECTION("NULL instead of the output pointer is rejected") {
        CHECK(wof_create(nullptr) == WOF_ERR_NULL_POINTER);
        CHECK(wof_create_seeded(1, nullptr) == WOF_ERR_NULL_POINTER);
    }

    SECTION("wof_destroy accepts NULL") {
        wof_destroy(nullptr);
    }

    SECTION("the same seed gives the same wheels and spins") {
        GameHandle a, b;
        REQUIRE(wof_create_seeded(42, &a.game) == WOF_OK);
        REQUIRE(wof_create_seeded(42, &b.game) == WOF_OK);
        for (int i = 0; i < 50; ++i) {
            REQUIRE(wof_new_wheel(a.game, 4) == WOF_OK);
            REQUIRE(wof_new_wheel(b.game, 4) == WOF_OK);
            REQUIRE(api_wheel(a.game) == api_wheel(b.game));
            std::uint32_t sa = 0, sb = 0;
            REQUIRE(wof_spin(a.game, &sa) == WOF_OK);
            REQUIRE(wof_spin(b.game, &sb) == WOF_OK);
            REQUIRE(sa == sb);
        }
    }

    SECTION("the API gives exactly what the engine gives with the same seed") {
        // The API is a thin layer: it must not change any result on the way
        GameHandle h;
        REQUIRE(wof_create_seeded(2026, &h.game) == WOF_OK);
        wof::Engine engine(test::mystic, wof::RNG(2026));
        for (std::uint32_t n : {2u, 3u, 4u, 4u, 3u}) {
            REQUIRE(wof_new_wheel(h.game, n) == WOF_OK);
            REQUIRE(api_wheel(h.game) == engine.new_wheel(n));
            for (int i = 0; i < 20; ++i) {
                std::uint32_t sector = 0;
                REQUIRE(wof_spin(h.game, &sector) == WOF_OK);
                REQUIRE(sector == engine.spin());
            }
        }
    }
}

TEST_CASE("C API: wheels", "[api]") {
    GameHandle h;
    REQUIRE(wof_create_seeded(7, &h.game) == WOF_OK);
    std::uint32_t weights[8] = {}, multipliers[8] = {}, count = 0;

    SECTION("there is no wheel before wof_new_wheel") {
        CHECK(wof_get_wheel(h.game, weights, multipliers, 8, &count) == WOF_ERR_NO_WHEEL);
    }

    SECTION("a sector count outside the limits is rejected") {
        CHECK(wof_new_wheel(h.game, 1) == WOF_ERR_INVALID_ARGUMENT);
        CHECK(wof_new_wheel(h.game, 5) == WOF_ERR_INVALID_ARGUMENT);
        CHECK(wof_new_wheel(h.game, 0) == WOF_ERR_INVALID_ARGUMENT);
    }

    SECTION("NULL pointers are rejected") {
        REQUIRE(wof_new_wheel(h.game, 3) == WOF_OK);
        CHECK(wof_new_wheel(nullptr, 3) == WOF_ERR_NULL_POINTER);
        CHECK(wof_get_wheel(nullptr, weights, multipliers, 8, &count) == WOF_ERR_NULL_POINTER);
        CHECK(wof_get_wheel(h.game, weights, multipliers, 8, nullptr) == WOF_ERR_NULL_POINTER);
        CHECK(wof_get_wheel(h.game, nullptr, multipliers, 8, &count) == WOF_ERR_NULL_POINTER);
        CHECK(wof_get_wheel(h.game, weights, nullptr, 8, &count) == WOF_ERR_NULL_POINTER);
    }

    SECTION("asking for the count only") {
        REQUIRE(wof_new_wheel(h.game, 3) == WOF_OK);
        CHECK(wof_get_wheel(h.game, nullptr, nullptr, 0, &count) == WOF_ERR_BUFFER_TOO_SMALL);
        CHECK(count == 3);
    }

    SECTION("arrays one sector too short: count is set and nothing is written") {
        REQUIRE(wof_new_wheel(h.game, 4) == WOF_OK);
        std::uint32_t w[4] = {11, 22, 33, 44}, m[4] = {55, 66, 77, 88};
        CHECK(wof_get_wheel(h.game, w, m, 3, &count) == WOF_ERR_BUFFER_TOO_SMALL);
        CHECK(count == 4);
        CHECK(w[0] == 11);
        CHECK(m[3] == 88);
    }

    SECTION("larger arrays: only the sectors are written, the rest is untouched") {
        REQUIRE(wof_new_wheel(h.game, 2) == WOF_OK);
        weights[2] = 12345;
        REQUIRE(wof_get_wheel(h.game, weights, multipliers, 8, &count) == WOF_OK);
        CHECK(count == 2);
        CHECK(weights[0] + weights[1] == 360'000'000);
        CHECK(weights[2] == 12345);
    }

    SECTION("a failed wof_new_wheel keeps the previous wheel") {
        REQUIRE(wof_new_wheel(h.game, 3) == WOF_OK);
        const wof::Wheel before = api_wheel(h.game);
        CHECK(wof_new_wheel(h.game, 9) == WOF_ERR_INVALID_ARGUMENT);
        CHECK(api_wheel(h.game) == before);
    }
}

TEST_CASE("C API: spin", "[api]") {
    GameHandle h;
    REQUIRE(wof_create_seeded(8, &h.game) == WOF_OK);
    std::uint32_t sector = 99;

    SECTION("there is no spin before wof_new_wheel") {
        CHECK(wof_spin(h.game, &sector) == WOF_ERR_NO_WHEEL);
    }

    SECTION("NULL pointers are rejected") {
        REQUIRE(wof_new_wheel(h.game, 2) == WOF_OK);
        CHECK(wof_spin(nullptr, &sector) == WOF_ERR_NULL_POINTER);
        CHECK(wof_spin(h.game, nullptr) == WOF_ERR_NULL_POINTER);
    }

    SECTION("the winner is always one of the sectors") {
        REQUIRE(wof_new_wheel(h.game, 4) == WOF_OK);
        for (int i = 0; i < 1000; ++i) {
            REQUIRE(wof_spin(h.game, &sector) == WOF_OK);
            REQUIRE(sector < 4);
        }
    }
}

TEST_CASE("C API: payout", "[api]") {
    std::uint64_t won = 0;

    SECTION("exact in integers") {
        // 1.00 EUR at x2.01 pays 2.01 EUR (with doubles: 200.99999999999997 cents)
        REQUIRE(wof_payout(100, 201, &won) == WOF_OK);
        CHECK(won == 201);
    }

    SECTION("rounded down to the cent") {
        REQUIRE(wof_payout(199, 101, &won) == WOF_OK);
        CHECK(won == 200);
    }

    SECTION("invalid arguments") {
        CHECK(wof_payout(100, 201, nullptr) == WOF_ERR_NULL_POINTER);
        const auto huge = std::numeric_limits<std::uint64_t>::max() / 100;
        CHECK(wof_payout(huge, 5000, &won) == WOF_ERR_INVALID_ARGUMENT);
    }
}
