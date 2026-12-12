#pragma once

// A valid game definition for the tests: the values of MysticWheel, under another name.

#include "wof/game.hpp"

namespace test {

/// The values of MysticWheel, under another name, for tests that need a valid definition.
inline constexpr wof::GameDefinition mystic{
    .name = "TestWheel",
    .version = "0.0",
    .rtp_basis_points = 9500,
    .min_multiplier_x100 = 101,
    .max_multiplier_x100 = 5000,
    .min_sectors = 2,
    .max_sectors = 4,
};

} // namespace test
