#pragma once

// The rules of the game.
//
// A wheel has N sectors whose sizes (weights) add up to total_weight. A sector's
// multiplier is set by its size so that every sector returns the same share of the bet:
//
//     multiplier = floor(RTP * total_weight / weight), in hundredths
//
// so the expected return of a bet on any sector, P(sector) * multiplier, is at most the RTP:
// the multiplier is rounded down, never up. To bring that return back to the RTP, every
// sector but the last of each wheel is then grown to the largest weight that keeps its
// multiplier. All of it is integer arithmetic: no floating-point rounding in the rules.

#include <cstdint>
#include <vector>

#include "wof/errors.hpp"
#include "wof/rng.hpp"

namespace wof {

/// One degree of the wheel is split into this many units, so even the smallest sector is
/// drawn and drawn exactly.
inline constexpr std::uint32_t weight_per_degree = 1'000'000;

/// The sum of the weights of every wheel: 360 degrees.
inline constexpr std::uint32_t total_weight = 360 * weight_per_degree;

/// Multipliers are in hundredths: 201 means x2.01. Kept as integers, so payouts are exact.
inline constexpr std::uint32_t multiplier_scale = 100;

/// Version of the rules and of the C API. Increases when either changes incompatibly.
inline constexpr std::uint32_t protocol_version = 1;

/// Everything that makes one game different from another. Defined once per game, in
/// cpp/games/<Name>.cpp.
struct GameDefinition {
    const char *name;                  ///< "MysticWheel"
    const char *version;               ///< "1.0"
    std::uint32_t rtp_basis_points;    ///< return to player, 9500 = 95.00%
    std::uint32_t min_multiplier_x100; ///< smallest multiplier, 101 = x1.01
    std::uint32_t max_multiplier_x100; ///< largest multiplier, 5000 = x50.00
    std::uint32_t min_sectors;         ///< fewest sectors a wheel may have
    std::uint32_t max_sectors;         ///< most sectors a wheel may have

    /// RTP * total_weight * multiplier_scale, exactly: multiplier = this / weight.
    [[nodiscard]] constexpr std::uint64_t payout_numerator() const noexcept {
        // The division by 10'000 (basis points) must be exact for every RTP
        static_assert(std::uint64_t{total_weight} * multiplier_scale % 10'000 == 0);
        return std::uint64_t{rtp_basis_points} * total_weight * multiplier_scale / 10'000;
    }

    /// The smallest weight whose multiplier does not exceed max_multiplier_x100: one weight
    /// less and the multiplier would be above it. (Above total_weight if no weight can be
    /// small enough, which makes the definition invalid.)
    [[nodiscard]] constexpr std::uint32_t min_weight() const noexcept {
        // multiplier_for(w) <= max  <=>  floor(n / w) < max + 1  <=>  w > n / (max + 1)
        const std::uint64_t w = payout_numerator() / (std::uint64_t{max_multiplier_x100} + 1) + 1;
        return w > total_weight ? total_weight + 1 : static_cast<std::uint32_t>(w);
    }

    /// The largest weight whose multiplier is not below min_multiplier_x100: one weight more
    /// and the multiplier would be below it. (At most total_weight.)
    [[nodiscard]] constexpr std::uint32_t max_weight() const noexcept {
        // multiplier_for(w) >= min  <=>  floor(n / w) >= min  <=>  w <= n / min
        const std::uint64_t w = payout_numerator() / min_multiplier_x100;
        return w > total_weight ? total_weight : static_cast<std::uint32_t>(w);
    }

    /// The multiplier, in hundredths, of a sector of the given weight (weight > 0).
    [[nodiscard]] constexpr std::uint32_t multiplier_for(std::uint32_t weight) const noexcept {
        return static_cast<std::uint32_t>(payout_numerator() / weight);
    }

    /// The largest weight that still has the given multiplier (multiplier > 0). A sector of
    /// this weight returns the RTP to within a hair: the rounding of its multiplier costs
    /// less than 1 / 1'000'000 of the bet.
    [[nodiscard]] constexpr std::uint64_t
    largest_weight_for(std::uint32_t multiplier_x100) const noexcept {
        return payout_numerator() / multiplier_x100;
    }

    /// True if a wheel can be built for every sector count in [min_sectors, max_sectors]
    /// with every multiplier inside [min_multiplier_x100, max_multiplier_x100].
    [[nodiscard]] constexpr bool is_valid() const noexcept {
        if (name == nullptr || name[0] == '\0' || version == nullptr || version[0] == '\0')
            return false;
        if (rtp_basis_points == 0 || rtp_basis_points > 10'000)
            return false;
        if (min_multiplier_x100 == 0 || min_multiplier_x100 > max_multiplier_x100)
            return false;
        if (min_sectors < 2 || min_sectors > max_sectors || max_sectors > 64)
            return false;
        if (min_weight() == 0 || min_weight() > max_weight())
            return false;
        for (std::uint64_t n = min_sectors; n <= max_sectors; ++n)
            if (n * min_weight() > total_weight || n * max_weight() < total_weight)
                return false;
        return true;
    }
};

/// One sector of a wheel.
struct Sector {
    std::uint32_t weight;          ///< size, in units of 1/1'000'000 of a degree
    std::uint32_t multiplier_x100; ///< 201 means the bet is paid x2.01

    friend bool operator==(const Sector &, const Sector &) = default;
};

/// A complete wheel: the weights of its sectors add up to total_weight.
struct Wheel {
    std::vector<Sector> sectors;

    friend bool operator==(const Wheel &, const Wheel &) = default;
};

/// Winnings for a bet, in cents, rounded down: bet_cents * multiplier / 100.
/// Throws Error(InvalidArgument) if the result would not fit in 64 bits.
std::uint64_t payout_cents(std::uint64_t bet_cents, std::uint32_t multiplier_x100);

/// One game: builds wheels and spins them. Not thread-safe; use one Engine per thread.
class Engine {
public:
    /// Throws Error(InvalidArgument) if the definition is not valid. By default the
    /// random numbers are unpredictable: RNG() (see wof/rng.hpp).
    explicit Engine(const GameDefinition &definition, RNG rng = RNG());

    [[nodiscard]] const GameDefinition &definition() const noexcept {
        return m_definition;
    }

    /// Builds a new random wheel with the given number of sectors and returns it.
    /// Throws Error(InvalidArgument) if sectors is outside [min_sectors, max_sectors].
    const Wheel &new_wheel(std::uint32_t sectors);

    [[nodiscard]] bool has_wheel() const noexcept {
        return !m_wheel.sectors.empty();
    }

    /// The current wheel. Throws Error(NoWheel) before the first new_wheel().
    [[nodiscard]] const Wheel &wheel() const;

    /// Spins the current wheel: the index of the winning sector, each sector winning with
    /// probability weight / total_weight. Throws Error(NoWheel) before the first new_wheel().
    std::uint32_t spin();

private:
    GameDefinition m_definition;
    RNG m_rng;
    Wheel m_wheel;
    std::vector<std::uint64_t> m_weights; // the same weights, ready for weighted_index
};

/// The game this library was built for: defined in cpp/games/<GAME>.cpp.
const GameDefinition &game_definition();

} // namespace wof
