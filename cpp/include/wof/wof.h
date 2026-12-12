// Wheel of Fortune: the C API of the game library (.dll on Windows, .so on Linux, .dylib on
// macOS). Plain C, so any language can use it: Python (ctypes), C#, Rust, ...
//
// Every function follows these rules:
//   - It returns a status code, WOF_OK (0) on success, unless documented otherwise.
//     wof_status_string() describes any code.
//   - It never throws, never stops the program, and never writes past the sizes it is given.
//   - A wof_game must not be used by two threads at the same time; one per thread is fine.
//
// Units: a weight is 1/1'000'000 of a degree (a wheel totals 360'000'000), a multiplier is in
// hundredths (201 means x2.01), money is in cents, and the RTP is in basis points (9500
// means 95.00%). Everything is an integer: no floating-point rounding decides any amount.
//
// Typical use:
//
//     wof_game *game;
//     wof_create(&game);                  // unpredictable random numbers
//     wof_new_wheel(game, 4);             // a wheel of 4 sectors
//
//     uint32_t weights[4], multipliers[4], count;
//     wof_get_wheel(game, weights, multipliers, 4, &count);
//
//     uint32_t winner;
//     wof_spin(game, &winner);            // the index of the winning sector
//
//     uint64_t won;
//     wof_payout(500, multipliers[winner], &won); // 5.00 EUR on the winner: won, in cents
//
//     wof_destroy(game);
//
// See docs/api-reference.md for every function, with examples in C and Python.

#ifndef WOF_H
#define WOF_H

#include <stdint.h>

#if defined(_WIN32)
#if defined(WOF_BUILDING)
#define WOF_API __declspec(dllexport)
#else
#define WOF_API __declspec(dllimport)
#endif
#else
#define WOF_API __attribute__((visibility("default")))
#endif

#ifdef __cplusplus
extern "C" {
#endif

// --- Status codes ----------------------------------------------------------------------------

#define WOF_OK 0
#define WOF_ERR_NULL_POINTER 1     // a required pointer argument was NULL
#define WOF_ERR_INVALID_ARGUMENT 2 // for example a sector count outside the limits
#define WOF_ERR_BUFFER_TOO_SMALL 3 // the arrays are too short: see *count
#define WOF_ERR_NO_WHEEL 4         // wof_get_wheel or wof_spin before the first wof_new_wheel
#define WOF_ERR_RNG 5              // the random number generator could not be initialised
#define WOF_ERR_OUT_OF_MEMORY 6    // not enough memory
#define WOF_ERR_INTERNAL 7         // a bug in the library: please report it

// A short English description of a status code. Never NULL; the text is static.
WOF_API const char *wof_status_string(int status);

// --- Information about the game --------------------------------------------------------------

typedef struct wof_info {
    uint32_t protocol;            // version of these rules and this API (currently 1)
    uint32_t min_sectors;         // fewest sectors a wheel may have
    uint32_t max_sectors;         // most sectors a wheel may have
    uint32_t total_weight;        // sum of the weights of every wheel: 360'000'000
    uint32_t rtp_basis_points;    // the most any sector returns on average: 9500 = 95.00%
    uint32_t min_multiplier_x100; // smallest possible multiplier
    uint32_t max_multiplier_x100; // largest possible multiplier
} wof_info;

// "<name>_v<version>", for example "MysticWheel_v1.0". Never NULL; the text is static.
WOF_API const char *wof_game_name(void);

// Fills *out with the rules of the game.
WOF_API int wof_get_info(wof_info *out);

// --- Creating a game -------------------------------------------------------------------------
// The random numbers come from the class wof::RNG (cpp/src/rng.cpp: Alelus by default).

typedef struct wof_game wof_game;

// A game with unpredictable random numbers: nobody can guess or repeat them. For real play.
// On success *out is the new game; on failure it is NULL.
WOF_API int wof_create(wof_game **out);

// A game with reproducible random numbers: the same seed always gives the same wheels and
// spins, on every system. For tests and simulations only: whoever knows the seed knows every
// result. On success *out is the new game; on failure it is NULL.
WOF_API int wof_create_seeded(uint64_t seed, wof_game **out);

// Frees a game created by wof_create or wof_create_seeded. NULL is allowed and does nothing.
WOF_API void wof_destroy(wof_game *game);

// --- Playing ---------------------------------------------------------------------------------

// Builds a new random wheel with `sectors` sectors, between min_sectors and max_sectors.
// If it fails, the previous wheel (if any) stays as it was.
WOF_API int wof_new_wheel(wof_game *game, uint32_t sectors);

// Copies the current wheel into weights[] and multipliers_x100[], which have room for
// `capacity` sectors each, and sets *count to the number of sectors. If capacity is too
// small, *count is still set, nothing is copied, and WOF_ERR_BUFFER_TOO_SMALL is returned:
// to ask only for the count, pass NULL arrays and capacity 0.
WOF_API int wof_get_wheel(const wof_game *game, uint32_t *weights, uint32_t *multipliers_x100,
                          uint32_t capacity, uint32_t *count);

// Spins the current wheel: *sector is set to the index of the winning sector. Each sector
// wins with probability weight / total_weight.
WOF_API int wof_spin(wof_game *game, uint32_t *sector);

// What a bet of bet_cents on a sector with this multiplier pays when the sector wins, in
// cents, rounded down: bet_cents * multiplier_x100 / 100. The amount paid back includes the
// bet itself. WOF_ERR_INVALID_ARGUMENT if the result does not fit in 64 bits.
WOF_API int wof_payout(uint64_t bet_cents, uint32_t multiplier_x100, uint64_t *out);

#ifdef __cplusplus
}
#endif

#endif // WOF_H
