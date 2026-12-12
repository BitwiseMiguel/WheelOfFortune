# Contributing to WheelOfFortune

Thank you for your interest in WheelOfFortune. This document explains how to build the
project, what a change needs before it is merged, and the conventions the code follows.

## Getting started

1. Fork the repository and create a branch for your change:
   `git switch -c fix-wheel-rounding`
2. Build the game library and run the tests:
   ```sh
   make
   make tests
   make pytest
   ```
3. Make your change, add or update tests, and run them again.

You need a C++20 compiler (g++ 11+ or clang++ 14+), GNU `make`, Python 3.10+ with the
packages of `py/requirements.txt` and, ideally, `clang-format`. On Windows, use an MSYS2 or
Git Bash shell with MinGW.

## Before opening a pull request

Every change must pass this checklist:

- [ ] `make clean && make tests WERROR=1` passes: it builds without warnings and every test
      passes.
- [ ] It also builds with the other compiler: `make clean && make tests WERROR=1 CXX=clang++`
      (or `CXX=g++` if you normally use clang).
- [ ] The tests pass under the sanitizers: `make tests SANITIZE=1` (Linux or macOS; MinGW on
      Windows does not support them). They stop at the first memory error or undefined
      behaviour, and print the line where it happened.
- [ ] `make pytest` passes: the Python code still works with the library.
- [ ] `make format` leaves no changes (`git diff` is empty after running it).
- [ ] New behaviour has tests, and fixed bugs have a test that failed before the fix.
- [ ] Public functions and classes have a short comment explaining what they do.
- [ ] If the change affects how the game is built, played or used from another program,
      `README.md` and `docs/` are updated.

GitHub Actions runs most of this checklist automatically on every push to Master and every
pull request (`.github/workflows/ci.yml`): the C++ tests with g++ and clang on Linux, Apple
clang on macOS and MSYS2 g++ on Windows, in debug and release, with warnings as errors; the
same under the sanitizers on Linux; the Python tests on all three systems (the window tests on
Linux, with a virtual display, and on Windows); and the formatting and `pyflakes` checks. A
pull request is merged only when every job is green. The CI uses the clang-format of Ubuntu
24.04 (version 18); another version may format a few lines differently.

## Code conventions

- **Language:** everything in the code is in English: names, comments, error messages, test
  names and commit messages.
- **Standard:** C++20. Compiler-specific features are allowed only behind a portable form.
- **Formatting:** whatever `.clang-format` produces. Run `make format`; do not format by hand.
  Python follows PEP 8.
- **Line endings:** CRLF in every text file. `.gitattributes` and `.clang-format` take care of it.
- **Naming:** `PascalCase` for types, `snake_case` for functions and variables, `m_` prefix for
  private members, `UPPER_CASE` for macros. The exception is `RNG`, an established name.
- **Headers:** `#pragma once`; public headers live in `cpp/include/wof/`. The C API (`wof.h`) is
  plain C and uses include guards, so C compilers can read it too.
- **Errors:** inside the engine, errors are `wof::Error` exceptions with a status. No exception
  may leave the library: every function of the C API catches them and returns the status code.
- **Third-party code:** `cpp/external/alelus/` is a copy of
  [Alelus](https://github.com/BitwiseMiguel/Alelus). Do not edit it here: change Alelus itself,
  then copy the new version.

## Money and randomness

These rules protect the fairness of the game. A change that breaks one of them is not merged:

- **Money is always an integer number of cents**, and multipliers are integers in hundredths
  (201 means x2.01). Never use `float` or `double` for amounts: `100 * 2.01` is
  `200.99999999999997` in floating point, and rounding it down loses a cent.
- **Every random number comes from the class `wof::RNG`** (`cpp/include/wof/rng.hpp`). Never use
  `rand()`, `std::random_device`, the `<random>` engines or Python's `random` in the game itself.
  The one exception is the mock (`py/wof/mock.py`), a stand-in for development only.
- **The mock follows the same rules as the library.** A change to the rules in
  `cpp/src/game.cpp` must be made in `py/wof/mock.py` too: the tests in `py/tests/` run on both,
  and fail when they disagree.
- **The result of a spin is decided by the library, before the wheel is animated.** The
  interface only shows it.
- **The return to player can never exceed the RTP of the game definition.** Multipliers are
  rounded down, never to the nearest value.

## Changing the random number generator

The game uses [Alelus](https://github.com/BitwiseMiguel/Alelus) by default. To use another
generator:

1. Change **only** `cpp/src/rng.cpp`. Keep the declarations of `cpp/include/wof/rng.hpp` and
   give each function the same meaning: in particular, `uniform_int(lo, hi)` includes **both**
   ends.
2. Run `make clean && make tests`. The tests in `cpp/tests/test_rng.cpp` check every promise of
   `rng.hpp`: ranges, frequencies, shuffling and reproducibility with a seed.
3. If the new generator needs other source files or libraries, add them to the Makefile.

## Tests

- C++ tests use [Catch2](https://github.com/catchorg/Catch2) and live in `cpp/tests/`. Python
  tests use [pytest](https://pytest.org) and live in `py/tests/`.
- Group tests by topic: one `TEST_CASE` per component and feature, named
  `"<Component>: <feature>"` (for example `"RNG: uniform_int"`), with one `SECTION` per
  behaviour (for example `"both ends are included"`).
- Shared setup goes at the top of the `TEST_CASE`, before the sections: Catch2 runs it again for
  each section, so every section starts from a clean state.
- Statistical tests must use a **fixed seed** (`RNG(seed)`), so they are deterministic. A test
  that fails only sometimes is a bug in the test.

## Commit messages

- Write in the imperative mood: "Add the payout rounding test", not "Added" or "Adds".
- Keep the first line under about 70 characters; add details after a blank line if needed.
- One logical change per commit.

## Reporting bugs and requesting features

Open an issue on GitHub:

- **Bugs:** what you did, what you expected, what happened, your compiler, Python version and
  operating system, and the smallest set of steps that reproduces the problem.
- **Features:** the use case, and why the existing game does not cover it.

## License

By contributing, you agree that your contributions are licensed under the MIT License (see
[LICENSE](LICENSE)).
