// The implementation of wof::RNG, with Alelus.
//
// This is the only file to change to use another generator. Keep the declarations of
// wof/rng.hpp and give each function the same meaning; then "make tests" checks it.
//
// Alelus provides both generators and every algorithm used here (Lemire's method for
// integers, Fisher-Yates for shuffling), so nothing is reimplemented in this project.

#include "wof/rng.hpp"

#include <optional>

#include <alelus/crypto_rng.hpp>
#include <alelus/fast_rng.hpp>

namespace wof {

// RNG() uses CryptoRNG and RNG(seed) uses FastRNG: exactly one of the two exists.
// CryptoRNG cannot be moved, so it is built in place inside the optional; the RNG itself
// moves by moving the pointer to Impl.
struct RNG::Impl {
    std::optional<alelus::CryptoRNG> crypto;
    std::optional<alelus::FastRNG> fast;

    /// Calls f with whichever generator this RNG uses. Both have the same methods.
    template <class F>
    decltype(auto) with(F &&f) {
        if (fast)
            return f(*fast);
        return f(*crypto);
    }
};

RNG::RNG() : m_impl(std::make_unique<Impl>()) {
    m_impl->crypto.emplace();
}

RNG::RNG(std::uint64_t seed) : m_impl(std::make_unique<Impl>()) {
    m_impl->fast.emplace(seed);
}

RNG::~RNG() = default;
RNG::RNG(RNG &&) noexcept = default;
RNG &RNG::operator=(RNG &&) noexcept = default;

std::uint64_t RNG::uniform_int(std::uint64_t lo, std::uint64_t hi) {
    return m_impl->with([&](auto &g) { return g.uniform_int(lo, hi); });
}

std::size_t RNG::weighted_index(std::span<const std::uint64_t> weights) {
    return m_impl->with([&](auto &g) { return g.weighted_index(weights); });
}

void RNG::shuffle(std::span<std::uint64_t> values) {
    m_impl->with([&](auto &g) { g.shuffle(values); });
}

} // namespace wof
