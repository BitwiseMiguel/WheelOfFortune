#include "wof/game.hpp"

#include <algorithm>
#include <limits>
#include <string>
#include <utility>

namespace wof {

std::uint64_t payout_cents(std::uint64_t bet_cents, std::uint32_t multiplier_x100) {
    if (multiplier_x100 != 0 &&
        bet_cents > std::numeric_limits<std::uint64_t>::max() / multiplier_x100)
        throw Error(Status::InvalidArgument, "payout_cents: the bet is too large");
    return bet_cents * multiplier_x100 / multiplier_scale;
}

Engine::Engine(const GameDefinition &definition, RNG rng)
    : m_definition(definition), m_rng(std::move(rng)) {
    if (!m_definition.is_valid())
        throw Error(Status::InvalidArgument, "Engine: the game definition is not valid");
}

const Wheel &Engine::new_wheel(std::uint32_t sectors) {
    if (sectors < m_definition.min_sectors || sectors > m_definition.max_sectors)
        throw Error(Status::InvalidArgument, "new_wheel: the number of sectors must be between " +
                                                 std::to_string(m_definition.min_sectors) +
                                                 " and " +
                                                 std::to_string(m_definition.max_sectors));

    const std::uint64_t lo_weight = m_definition.min_weight();
    const std::uint64_t hi_weight = m_definition.max_weight();

    // Draw the weights one by one. Each draw is limited so that the sectors still to come can
    // always complete the wheel: with k sectors left after this one, the remaining weight must
    // stay within [k * lo_weight, k * hi_weight]. The definition was validated, so the range
    // is never empty, and the last sector gets exactly what is left.
    std::vector<std::uint64_t> weights(sectors);
    std::uint64_t remaining = total_weight;
    for (std::uint32_t i = 0; i < sectors; ++i) {
        const std::uint64_t left_after = sectors - i - 1;
        const std::uint64_t most_after = left_after * hi_weight;
        const std::uint64_t least_after = left_after * lo_weight;
        const std::uint64_t lo =
            std::max(lo_weight, remaining > most_after ? remaining - most_after : 0);
        const std::uint64_t hi = std::min(hi_weight, remaining - least_after);
        std::uint64_t weight = m_rng.uniform_int(lo, hi);

        // The multiplier is rounded down, so the sector returns a little less than the RTP.
        // Growing the sector to the largest weight that keeps the same multiplier brings it
        // back to the RTP. The last sector cannot grow: it must fill what is left.
        if (left_after > 0) {
            const auto grown = m_definition.largest_weight_for(m_definition.multiplier_for(weight));
            if (grown <= hi)
                weight = grown;
        }

        weights[i] = weight;
        remaining -= weight;
    }

    // Drawing in order makes the first sectors larger on average (the first draw has the
    // widest range). Shuffling removes any link between a sector's position and its size.
    m_rng.shuffle(weights);

    Wheel wheel;
    wheel.sectors.reserve(sectors);
    for (const std::uint64_t w : weights) {
        const auto weight = static_cast<std::uint32_t>(w);
        wheel.sectors.push_back({weight, m_definition.multiplier_for(weight)});
    }

    // Replace the old wheel only once the new one is complete
    m_wheel = std::move(wheel);
    m_weights = std::move(weights);
    return m_wheel;
}

const Wheel &Engine::wheel() const {
    if (!has_wheel())
        throw Error(Status::NoWheel, "there is no wheel yet: call new_wheel first");
    return m_wheel;
}

std::uint32_t Engine::spin() {
    if (!has_wheel())
        throw Error(Status::NoWheel, "there is no wheel yet: call new_wheel first");
    return static_cast<std::uint32_t>(m_rng.weighted_index(m_weights));
}

} // namespace wof
