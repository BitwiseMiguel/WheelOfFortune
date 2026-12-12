# WheelOfFortune

A Wheel of Fortune game in two parts:

| | Game library | Interface |
|---|---|---|
| Language | C++20 | Python 3 (customtkinter) |
| Does | The rules: builds the wheels, spins them, sets the multipliers | Draws the wheel, takes the bets, keeps the balance |
| Delivered as | `.dll` (Windows), `.so` (Linux), `.dylib` (macOS) | `py/main.py` |
| Random numbers | [Alelus](https://github.com/BitwiseMiguel/Alelus), through the class `wof::RNG` | none: every result comes from the library |

The library has a plain C API ([reference](docs/api-reference.md)), so the interface could
also be written in another language.

## How the game works

1. A wheel has between 2 and 4 sectors (in MysticWheel). Their sizes are random, and the
   smaller a sector, the larger its multiplier.
2. The player bets on any sectors, as many as they like.
3. The library spins the wheel: each sector wins with a probability equal to its size.
4. The bet on the winning sector is paid back times its multiplier; the other bets are lost.

The multiplier of each sector is set so that, on average, every bet returns the same share:
the RTP (return to player), 95% in MysticWheel. For example, one possible wheel:

| Sector | Size | Wins | Multiplier | Average return of 1 € |
|---|---|---|---|---|
| 1 | 180.00° | 50.00% of spins | x1.90 | 0.9500 € |
| 2 | 108.23° | 30.06% | x3.16 | 0.9500 € |
| 3 | 48.86° | 13.57% | x7.00 | 0.9500 € |
| 4 | 22.92° | 6.37% | x14.92 | 0.9497 € |

Multipliers are rounded **down** to the hundredth, so the return is never above the RTP.
Rounding down alone would leave most sectors a little below it (sector 2 at exactly 30%
would get x3.16 and return 0.948 €), so every sector but the last is then grown to the
largest size that keeps its multiplier: 30.06% instead of 30%, and the sector returns the
RTP. The last sector fills what is left, so it returns slightly less (sector 4 above).

All of this is integer arithmetic: sizes in millionths of a degree (a wheel totals
360,000,000), multipliers in hundredths, money in cents. No floating-point rounding decides
any amount.

The player starts with €1,000.00 of virtual money, back to €1,000.00 whenever the balance
falls below €1.00. Each round is decided and saved before the wheel is animated, in one step
(bets out, winnings in), so closing the game mid-spin changes nothing. The balance is kept
outside the repository, in `%APPDATA%\WheelOfFortune\balance.json` on Windows,
`~/Library/Application Support/WheelOfFortune/` on macOS and `~/.local/share/WheelOfFortune/`
on Linux: delete that file to start again.

A game is defined in one file, `cpp/games/<Name>.cpp`: its RTP, the smallest and largest
multiplier, and how many sectors a wheel may have. An invalid definition (for example one
where no wheel can respect the multiplier limits) stops the build.

## The random number generator

Every random number in the game comes from one class, `wof::RNG`
([`cpp/include/wof/rng.hpp`](cpp/include/wof/rng.hpp)):

```cpp
wof::RNG rng;          // unpredictable: for real play
wof::RNG test_rng(42); // the same seed always gives the same numbers: for tests

std::uint64_t size = rng.uniform_int(6'840'000, 338'613'861); // both ends included
std::size_t winner = rng.weighted_index(weights);            // probability ~ weight
rng.shuffle(weights);                                         // every order equally likely
```

By default it uses Alelus: `CryptoRNG` (ChaCha20, keyed by the operating system) for
`RNG()`, and `FastRNG` (xoshiro256\*\*) for `RNG(seed)`.

**To use another generator, change only [`cpp/src/rng.cpp`](cpp/src/rng.cpp).** The header
stays as it is, and so does the rest of the project. Then run `make tests`: the tests in
[`cpp/tests/test_rng.cpp`](cpp/tests/test_rng.cpp) check every promise of `rng.hpp`, so they
tell you whether the new generator behaves as the game expects. See
[CONTRIBUTING.md](CONTRIBUTING.md#changing-the-random-number-generator).

## Building

You need a C++20 compiler and GNU `make`. Tested with g++ 13 on Linux; the Makefile also
supports clang++, macOS, and MinGW on Windows (MSYS2 or Git Bash). The interface needs
Python 3.10+ (64-bit, like the library) and the packages in `py/requirements.txt`:

```sh
python3 -m pip install -r py/requirements.txt   # on Windows: py -m pip install ...
```

`clang-format` is optional, for `make format`.

```sh
make             # build the game library: build/debug/MysticWheel_v1.0.so (.dll, .dylib)
make tests       # build and run the C++ tests
make pytest      # run the Python tests against the library
make run         # build the library and start the game (python py/main.py --help)
make format      # format every C++ source file
make clean       # delete build/
make help        # all targets and options
```

Options can be combined with any target:

```sh
make MODE=release            # optimised build (-O2) instead of debug
make GAME=MysticWheel        # the game to build, from cpp/games/ (MysticWheel by default)
make tests WERROR=1          # warnings are errors
make tests SANITIZE=1        # check for memory errors and undefined behaviour (Linux, macOS)
make tests CXX=clang++       # another compiler
make tests T="[rng]"         # only the tests with a tag or name
make run PYTHON=py           # another Python (on Windows, the py launcher)
```

To work on the interface without a C++ compiler, `python3 py/main.py --mock` plays with a
pure-Python stand-in that follows the rules of MysticWheel. Its random numbers are
predictable, so it is for development only, and the window title says "(mock)".

The library needs nothing else at run time. On Windows the C++ runtime is linked into the
`.dll`, so there is no `libstdc++-6.dll` or `libgcc_s_seh-1.dll` to ship next to it.

## Project layout

```
cpp/include/wof/         public headers: the C API (wof.h), the engine, the RNG class
cpp/src/                 library sources; rng.cpp is the only file to change for another RNG
cpp/games/               one file per game definition (MysticWheel.cpp)
cpp/tests/               C++ tests (Catch2)
cpp/external/alelus/     a copy of Alelus 0.1.0, with its own license
py/main.py               starts the game (python py/main.py --help)
py/wof/                  the Python package: the library binding, the balance, a round
py/wof/gui/              the game window (customtkinter)
py/tests/                Python tests (pytest)
docs/                    API reference of the C library (api-reference.md)
```

All text files use Windows line endings (CRLF). `.gitattributes` keeps them that way on every
operating system, and `.clang-format` writes CRLF when it formats.

## A note on what this is

This is a learning project. It plays with virtual money only, and its generator and RTP have
not been audited or certified. Any use with real money would need both, and a licence where
that is required.

## References

- D. Blackman and S. Vigna's xoshiro256\*\* and D. J. Bernstein's ChaCha20, as implemented in
  [Alelus](https://github.com/BitwiseMiguel/Alelus)
- D. Lemire, *Fast Random Integer Generation in an Interval* (2019): how Alelus draws integers
  without bias

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md).

## License

MIT. See [LICENSE](LICENSE). Alelus, in `cpp/external/alelus/`, is also under the MIT License.
