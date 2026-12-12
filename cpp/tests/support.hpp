#pragma once

// Shared test helpers: statistics.

#include <cstddef>
#include <cstdint>
#include <vector>

namespace test {

/// Chi-square statistic of observed counts against expected probabilities.
inline double chi_square(const std::vector<std::uint64_t> &observed,
                         const std::vector<double> &probabilities) {
    std::uint64_t total = 0;
    for (const auto c : observed)
        total += c;
    double chi2 = 0.0;
    for (std::size_t i = 0; i < observed.size(); ++i) {
        const double expected = probabilities[i] * static_cast<double>(total);
        const double diff = static_cast<double>(observed[i]) - expected;
        chi2 += diff * diff / expected;
    }
    return chi2;
}

// Critical values of the chi-square distribution at p = 0.001. The statistical tests use
// fixed seeds, so they always pass or always fail: never sometimes.
inline constexpr double chi2_p001[] = {0, 10.828, 13.816, 16.266, 18.467, 20.515};

} // namespace test
