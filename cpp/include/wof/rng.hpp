#pragma once

// The random number generator of the game.
//
// The whole project gets its random numbers from this class and from nowhere else. By
// default it uses Alelus (https://github.com/BitwiseMiguel/Alelus).
//
// TO USE ANOTHER GENERATOR, CHANGE ONLY cpp/src/rng.cpp. This header stays as it is: it
// says WHAT the game needs, rng.cpp says HOW. Then run "make tests": the tests in
// cpp/tests/test_rng.cpp check that the new implementation keeps the promises below.

#include <cstddef>
#include <cstdint>
#include <memory>
#include <span>

namespace wof {

class RNG {
public:
    /// Unpredictable: nobody can guess or repeat the numbers. Used for real play.
    /// (Alelus: CryptoRNG, ChaCha20 keyed by the operating system.)
    /// Throws std::runtime_error if the generator cannot be initialised.
    RNG();

    /// Reproducible: the same seed always gives the same numbers, on every system. Used by
    /// the tests and for simulations, never for real play. (Alelus: FastRNG.)
    explicit RNG(std::uint64_t seed);

    ~RNG();
    RNG(RNG &&) noexcept;
    RNG &operator=(RNG &&) noexcept;
    RNG(const RNG &) = delete; // a copy would repeat the same numbers
    RNG &operator=(const RNG &) = delete;

    /// Uniform integer in [lo, hi], BOTH included, with no bias.
    /// Requires lo <= hi.
    std::uint64_t uniform_int(std::uint64_t lo, std::uint64_t hi);

    /// Index i with probability weights[i] / (sum of the weights), exactly.
    /// Requires at least one weight greater than zero, and a sum that fits in 64 bits.
    std::size_t weighted_index(std::span<const std::uint64_t> weights);

    /// Shuffles in place; every order is equally likely.
    void shuffle(std::span<std::uint64_t> values);

private:
    struct Impl; // defined in rng.cpp: the actual generator
    std::unique_ptr<Impl> m_impl;
};

} // namespace wof
