// The C API (wof.h): a thin layer over wof::Engine. Its one job is the boundary: check the
// pointers, catch every exception, and turn it into a status code.

#include "wof/wof.h"

#include <exception>
#include <memory>
#include <new>
#include <optional>
#include <string>

#include "wof/game.hpp"

static_assert(WOF_OK == static_cast<int>(wof::Status::Ok));
static_assert(WOF_ERR_NULL_POINTER == static_cast<int>(wof::Status::NullPointer));
static_assert(WOF_ERR_INVALID_ARGUMENT == static_cast<int>(wof::Status::InvalidArgument));
static_assert(WOF_ERR_BUFFER_TOO_SMALL == static_cast<int>(wof::Status::BufferTooSmall));
static_assert(WOF_ERR_NO_WHEEL == static_cast<int>(wof::Status::NoWheel));
static_assert(WOF_ERR_RNG == static_cast<int>(wof::Status::RngFailure));
static_assert(WOF_ERR_OUT_OF_MEMORY == static_cast<int>(wof::Status::OutOfMemory));
static_assert(WOF_ERR_INTERNAL == static_cast<int>(wof::Status::Internal));

struct wof_game {
    wof::Engine engine;
};

namespace {

/// Runs f and turns whatever it throws into a status code.
template <class F>
int guarded(F &&f) noexcept {
    try {
        f();
        return WOF_OK;
    } catch (const wof::Error &e) {
        return static_cast<int>(e.status());
    } catch (const std::bad_alloc &) {
        return WOF_ERR_OUT_OF_MEMORY;
    } catch (...) {
        return WOF_ERR_INTERNAL;
    }
}

/// Creates a game with the given RNG. RNG() throws std::runtime_error if the operating
/// system cannot provide entropy: that is reported as a random-source failure.
template <class MakeRng>
int create(MakeRng &&make_rng, wof_game **out) noexcept {
    if (out == nullptr)
        return WOF_ERR_NULL_POINTER;
    *out = nullptr;
    return guarded([&] {
        std::optional<wof::RNG> rng;
        try {
            rng.emplace(make_rng());
        } catch (const std::bad_alloc &) {
            throw;
        } catch (const std::exception &e) {
            throw wof::Error(wof::Status::RngFailure, e.what());
        }
        *out = new wof_game{wof::Engine(wof::game_definition(), std::move(*rng))};
    });
}

} // namespace

extern "C" {

const char *wof_game_name(void) {
    try {
        static const std::string name =
            std::string(wof::game_definition().name) + "_v" + wof::game_definition().version;
        return name.c_str();
    } catch (...) {
        return "unknown";
    }
}

int wof_get_info(wof_info *out) {
    if (out == nullptr)
        return WOF_ERR_NULL_POINTER;
    const wof::GameDefinition &d = wof::game_definition();
    out->protocol = wof::protocol_version;
    out->min_sectors = d.min_sectors;
    out->max_sectors = d.max_sectors;
    out->total_weight = wof::total_weight;
    out->rtp_basis_points = d.rtp_basis_points;
    out->min_multiplier_x100 = d.min_multiplier_x100;
    out->max_multiplier_x100 = d.max_multiplier_x100;
    return WOF_OK;
}

const char *wof_status_string(int status) {
    switch (status) {
        case WOF_OK:
            return "success";
        case WOF_ERR_NULL_POINTER:
            return "a required pointer was NULL";
        case WOF_ERR_INVALID_ARGUMENT:
            return "invalid argument";
        case WOF_ERR_BUFFER_TOO_SMALL:
            return "the buffer is too small";
        case WOF_ERR_NO_WHEEL:
            return "there is no wheel yet: call wof_new_wheel first";
        case WOF_ERR_RNG:
            return "the random number source failed";
        case WOF_ERR_OUT_OF_MEMORY:
            return "out of memory";
        case WOF_ERR_INTERNAL:
            return "internal error";
        default:
            return "unknown status code";
    }
}

int wof_create(wof_game **out) {
    return create([] { return wof::RNG(); }, out);
}

int wof_create_seeded(uint64_t seed, wof_game **out) {
    return create([seed] { return wof::RNG(seed); }, out);
}

void wof_destroy(wof_game *game) {
    delete game;
}

int wof_new_wheel(wof_game *game, uint32_t sectors) {
    if (game == nullptr)
        return WOF_ERR_NULL_POINTER;
    return guarded([&] { game->engine.new_wheel(sectors); });
}

int wof_get_wheel(const wof_game *game, uint32_t *weights, uint32_t *multipliers_x100,
                  uint32_t capacity, uint32_t *count) {
    if (game == nullptr || count == nullptr)
        return WOF_ERR_NULL_POINTER;
    return guarded([&] {
        const wof::Wheel &wheel = game->engine.wheel();
        const auto n = static_cast<uint32_t>(wheel.sectors.size());
        *count = n;
        if (capacity < n)
            throw wof::Error(wof::Status::BufferTooSmall, "buffer too small");
        if (weights == nullptr || multipliers_x100 == nullptr)
            throw wof::Error(wof::Status::NullPointer, "null array");
        for (uint32_t i = 0; i < n; ++i) {
            weights[i] = wheel.sectors[i].weight;
            multipliers_x100[i] = wheel.sectors[i].multiplier_x100;
        }
    });
}

int wof_spin(wof_game *game, uint32_t *sector) {
    if (game == nullptr || sector == nullptr)
        return WOF_ERR_NULL_POINTER;
    return guarded([&] { *sector = game->engine.spin(); });
}

int wof_payout(uint64_t bet_cents, uint32_t multiplier_x100, uint64_t *out) {
    if (out == nullptr)
        return WOF_ERR_NULL_POINTER;
    return guarded([&] { *out = wof::payout_cents(bet_cents, multiplier_x100); });
}

} // extern "C"
