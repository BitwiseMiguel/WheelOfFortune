// MysticWheel: the game definition. To make another game, copy this file to
// cpp/games/<Name>.cpp, change the values, and build it with "make GAME=<Name>".
//
// The library file is named after .name and .version: MysticWheel_v1.0.dll (or .so, .dylib).

#include "wof/game.hpp"

namespace {

constexpr wof::GameDefinition definition{
    .name = "MysticWheel",
    .version = "1.0",
    .rtp_basis_points = 9500,    // 95.00%: every sector returns at most this, on average
    .min_multiplier_x100 = 101,  // x1.01
    .max_multiplier_x100 = 5000, // x50.00
    .min_sectors = 2,
    .max_sectors = 4,
};

// An invalid definition stops the build here, instead of failing when the game starts
static_assert(definition.is_valid(), "MysticWheel: invalid game definition");

} // namespace

const wof::GameDefinition &wof::game_definition() {
    return definition;
}
