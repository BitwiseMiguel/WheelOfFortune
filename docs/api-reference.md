# API reference

The game library (`MysticWheel_v1.0.dll` on Windows, `.so` on Linux, `.dylib` on macOS) has a
plain C API, declared in [`cpp/include/wof/wof.h`](../cpp/include/wof/wof.h). Any language that
can call C functions can use it. This page describes every function, with examples in C and
in Python (`ctypes`).

## Conventions

**Status codes.** Every function returns an `int` status, `WOF_OK` (0) on success, except
`wof_game_name`, `wof_status_string` and `wof_destroy`. No function throws, stops the program,
or writes past the sizes it is given.

| Code | Name | Meaning |
|---|---|---|
| 0 | `WOF_OK` | Success |
| 1 | `WOF_ERR_NULL_POINTER` | A required pointer argument was `NULL` |
| 2 | `WOF_ERR_INVALID_ARGUMENT` | For example a sector count outside the limits |
| 3 | `WOF_ERR_BUFFER_TOO_SMALL` | The arrays are too short; `*count` says how long they must be |
| 4 | `WOF_ERR_NO_WHEEL` | `wof_get_wheel` or `wof_spin` before the first `wof_new_wheel` |
| 5 | `WOF_ERR_RNG` | The random number generator could not be initialised |
| 6 | `WOF_ERR_OUT_OF_MEMORY` | Not enough memory |
| 7 | `WOF_ERR_INTERNAL` | A bug in the library: please report it |

**Units.** Everything is an integer, so no floating-point rounding decides any amount:

| Quantity | Unit | Example |
|---|---|---|
| Weight (size of a sector) | 1/1,000,000 of a degree; a wheel totals 360,000,000 | 90,000,000 is a quarter of the wheel |
| Multiplier | hundredths | 201 means x2.01 |
| Money | cents | 500 is 5.00 € |
| RTP | basis points | 9500 means 95.00% |

**Games.** A `wof_game` holds a wheel and its own random number generator. Create it with
`wof_create` (or `wof_create_seeded`), free it with `wof_destroy`. One game must not be used by
two threads at the same time; one game per thread is fine.

**Protocol.** `wof_info.protocol` is the version of the rules and of this API, currently 1. It
increases only when either changes in a way that breaks existing programs.

## Functions

### `wof_status_string`

```c
const char *wof_status_string(int status);
```

A short English description of a status code, for messages and logs. Unknown codes give
`"unknown status code"`. Never `NULL`; the text is static and must not be freed.

### `wof_game_name`

```c
const char *wof_game_name(void);
```

The name and version of the game, as `<name>_v<version>`: `"MysticWheel_v1.0"`. Never `NULL`;
the text is static and must not be freed.

### `wof_get_info`

```c
typedef struct wof_info {
    uint32_t protocol;            // version of these rules and this API (currently 1)
    uint32_t min_sectors;         // fewest sectors a wheel may have
    uint32_t max_sectors;         // most sectors a wheel may have
    uint32_t total_weight;        // sum of the weights of every wheel: 360'000'000
    uint32_t rtp_basis_points;    // the most any sector returns on average: 9500 = 95.00%
    uint32_t min_multiplier_x100; // smallest possible multiplier
    uint32_t max_multiplier_x100; // largest possible multiplier
} wof_info;

int wof_get_info(wof_info *out);
```

Fills `*out` with the rules of the game. Needs no game. For MysticWheel: protocol 1, 2 to 4
sectors, total weight 360,000,000, RTP 9500, multipliers from 101 to 5000.

Errors: `WOF_ERR_NULL_POINTER` if `out` is `NULL`.

### `wof_create`

```c
int wof_create(wof_game **out);
```

Creates a game whose random numbers are unpredictable: nobody can guess or repeat them. Use it
for real play. By default the numbers come from Alelus `CryptoRNG`, keyed by the operating
system (see the class `wof::RNG`, `cpp/src/rng.cpp`).

On success `*out` is the new game; on failure it is `NULL`.

Errors: `WOF_ERR_NULL_POINTER` if `out` is `NULL`; `WOF_ERR_RNG` if the operating system cannot
provide random numbers; `WOF_ERR_OUT_OF_MEMORY`.

### `wof_create_seeded`

```c
int wof_create_seeded(uint64_t seed, wof_game **out);
```

Creates a game whose random numbers are reproducible: the same seed always gives the same
wheels and the same spins, on every system. Use it for tests, simulations and replays,
**never for real play**: whoever knows the seed knows every result.

Errors: as `wof_create`.

### `wof_destroy`

```c
void wof_destroy(wof_game *game);
```

Frees a game. `NULL` is allowed and does nothing. The game must not be used afterwards.

### `wof_new_wheel`

```c
int wof_new_wheel(wof_game *game, uint32_t sectors);
```

Builds a new random wheel with `sectors` sectors, between `min_sectors` and `max_sectors`. The
sizes are random; each multiplier follows from its sector's size and the RTP (see
"How the game works" in the [README](../README.md#how-the-game-works)). If the call fails, the
previous wheel, if any, stays as it was.

Errors: `WOF_ERR_NULL_POINTER` if `game` is `NULL`; `WOF_ERR_INVALID_ARGUMENT` if `sectors` is
outside the limits.

### `wof_get_wheel`

```c
int wof_get_wheel(const wof_game *game, uint32_t *weights, uint32_t *multipliers_x100,
                  uint32_t capacity, uint32_t *count);
```

Copies the current wheel: the weight of sector `i` into `weights[i]` and its multiplier into
`multipliers_x100[i]`. Both arrays have room for `capacity` sectors. `*count` is set to the
number of sectors, and the weights add up to `total_weight`.

If `capacity` is too small, `*count` is still set, nothing is copied, and
`WOF_ERR_BUFFER_TOO_SMALL` is returned. To ask only for the count, pass `NULL` arrays and
`capacity` 0. Arrays of `max_sectors` elements are always large enough.

Errors: `WOF_ERR_NULL_POINTER` if `game` or `count` is `NULL`, or an array is `NULL` while
`capacity` is large enough; `WOF_ERR_NO_WHEEL` before the first `wof_new_wheel`;
`WOF_ERR_BUFFER_TOO_SMALL`.

### `wof_spin`

```c
int wof_spin(wof_game *game, uint32_t *sector);
```

Spins the current wheel and sets `*sector` to the index of the winning sector. Each sector wins
with probability `weight / total_weight`. Spinning does not change the wheel: spin as many
times as you like, or call `wof_new_wheel` for a new one.

The result is decided here, by the library. An interface that animates the wheel only shows
this result.

Errors: `WOF_ERR_NULL_POINTER` if `game` or `sector` is `NULL`; `WOF_ERR_NO_WHEEL` before the
first `wof_new_wheel`.

### `wof_payout`

```c
int wof_payout(uint64_t bet_cents, uint32_t multiplier_x100, uint64_t *out);
```

What a bet pays when its sector wins, in cents: `bet_cents * multiplier_x100 / 100`, rounded
down. The amount includes the bet itself: 1.00 € at x2.01 pays 2.01 €. Bets on the other
sectors are lost.

Use this function rather than computing the payout yourself, so that every program pays
exactly the same amounts. In floating point, `100 * 2.01` is `200.99999999999997`, and rounding
that down loses a cent.

Errors: `WOF_ERR_NULL_POINTER` if `out` is `NULL`; `WOF_ERR_INVALID_ARGUMENT` if the result
does not fit in 64 bits.

## Example in C

```c
#include <stdint.h>
#include <stdio.h>

#include "wof/wof.h"

int main(void) {
    wof_info info;
    wof_get_info(&info);
    printf("%s: %u to %u sectors, RTP %u.%02u%%\n", wof_game_name(), info.min_sectors,
           info.max_sectors, info.rtp_basis_points / 100, info.rtp_basis_points % 100);

    wof_game *game;
    int status = wof_create(&game);
    if (status != WOF_OK) {
        printf("wof_create: %s\n", wof_status_string(status));
        return 1;
    }

    wof_new_wheel(game, 3);
    uint32_t weights[8], multipliers[8], count;
    wof_get_wheel(game, weights, multipliers, 8, &count);
    for (uint32_t i = 0; i < count; ++i)
        printf("sector %u: %.2f degrees, x%u.%02u\n", i, weights[i] / 1e6, multipliers[i] / 100,
               multipliers[i] % 100);

    uint32_t winner;
    wof_spin(game, &winner);
    uint64_t won;
    wof_payout(500, multipliers[winner], &won); // 5.00 EUR on the winning sector
    printf("sector %u wins: 5.00 EUR pays %llu.%02llu EUR\n", winner,
           (unsigned long long)(won / 100), (unsigned long long)(won % 100));

    wof_destroy(game);
    return 0;
}
```

Build it against the library (here on Linux, after `make MODE=release`):

```sh
gcc -std=c99 -I cpp/include example.c build/release/MysticWheel_v1.0.so -o example
```

## Example in Python

`ctypes` needs the type of every argument and result: without them, it would guess, and for
example pass a 64-bit seed as a 32-bit `int`.

```python
import ctypes

lib = ctypes.CDLL("build/release/MysticWheel_v1.0.so")  # .dll on Windows, .dylib on macOS

class WofInfo(ctypes.Structure):
    _fields_ = [(name, ctypes.c_uint32) for name in (
        "protocol", "min_sectors", "max_sectors", "total_weight",
        "rtp_basis_points", "min_multiplier_x100", "max_multiplier_x100")]

u32, u64, p_u32 = ctypes.c_uint32, ctypes.c_uint64, ctypes.POINTER(ctypes.c_uint32)
game_p = ctypes.c_void_p
lib.wof_status_string.argtypes, lib.wof_status_string.restype = [ctypes.c_int], ctypes.c_char_p
lib.wof_game_name.argtypes, lib.wof_game_name.restype = [], ctypes.c_char_p
lib.wof_get_info.argtypes = [ctypes.POINTER(WofInfo)]
lib.wof_create.argtypes = [ctypes.POINTER(game_p)]
lib.wof_create_seeded.argtypes = [u64, ctypes.POINTER(game_p)]
lib.wof_destroy.argtypes, lib.wof_destroy.restype = [game_p], None
lib.wof_new_wheel.argtypes = [game_p, u32]
lib.wof_get_wheel.argtypes = [game_p, p_u32, p_u32, u32, p_u32]
lib.wof_spin.argtypes = [game_p, p_u32]
lib.wof_payout.argtypes = [u64, u32, ctypes.POINTER(u64)]

def check(status):
    if status != 0:
        raise RuntimeError(lib.wof_status_string(status).decode())

info = WofInfo()
check(lib.wof_get_info(ctypes.byref(info)))
print(lib.wof_game_name().decode(), "sectors:", info.min_sectors, "to", info.max_sectors)

game = game_p()
check(lib.wof_create(ctypes.byref(game)))
try:
    check(lib.wof_new_wheel(game, 3))
    capacity = info.max_sectors
    weights, multipliers = (u32 * capacity)(), (u32 * capacity)()
    count = u32()
    check(lib.wof_get_wheel(game, weights, multipliers, capacity, ctypes.byref(count)))
    for i in range(count.value):
        print(f"sector {i}: {weights[i] / 1e6:.2f} degrees, x{multipliers[i] / 100:.2f}")

    winner = u32()
    check(lib.wof_spin(game, ctypes.byref(winner)))
    won = u64()
    check(lib.wof_payout(500, multipliers[winner.value], ctypes.byref(won)))
    print(f"sector {winner.value} wins: 5.00 EUR pays {won.value // 100}.{won.value % 100:02d} EUR")
finally:
    lib.wof_destroy(game)
```

## From Python, with the game's own package

The game's Python code does not call these functions directly: the package `py/wof` wraps
them, declares every type, checks every number before it reaches the library (ctypes would
silently turn -1 into 4294967295), and turns status codes into exceptions.

```python
from wof import open_library

library = open_library()  # the library built by make, or WOF_LIBRARY, or a path
with library.new_game() as game:  # unpredictable; new_game(seed=42) for tests
    wheel = game.new_wheel(3)
    winner = game.spin()
    won = game.payout(500, wheel.sectors[winner].multiplier_x100)  # cents
```

`open_library(mock=True)` gives a pure-Python stand-in that follows the same rules, to work on
the interface without a C++ compiler. It is never used unless asked for: a library that cannot
be found or loaded is an error.
