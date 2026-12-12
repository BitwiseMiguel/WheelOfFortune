# =============================================================================
# WheelOfFortune — Makefile
#
#   make             build the game library (.dll on Windows, .so on Linux, .dylib on macOS)
#   make tests       build and run the C++ tests
#   make pytest      run the Python tests against the game library
#   make run         build the game library and start the game
#   make format      format every C++ source file with clang-format
#   make clean       delete the build/ folder
#   make help        show this help
#
# Options:
#   GAME=Name        the game to build, defined in cpp/games/Name.cpp (default: MysticWheel)
#   MODE=release     optimised build (-O2) instead of debug (-g -O0)
#   WERROR=1         treat compiler warnings as errors
#   SANITIZE=1       make tests: check for memory errors and undefined behaviour while the
#                    tests run (AddressSanitizer + UndefinedBehaviorSanitizer; Linux, macOS)
#   T="name"         make tests / make pytest: run only the tests whose name matches
#   CXX=clang++      use another compiler (default: g++)
#   PYTHON=python    use another Python interpreter (default: python3)
#
# Files are found automatically: every cpp/src/*.cpp goes into the library and every
# cpp/tests/*.cpp goes into the test program. You do not need to edit this file to add them.
# =============================================================================

MODE   ?= debug
GAME   ?= MysticWheel
PYTHON ?= python3
BUILD  := build/$(MODE)$(if $(SANITIZE),-sanitize)

# --- Compiler flags -----------------------------------------------------------
CXXFLAGS := -std=c++20 -Wall -Wextra -Wpedantic -Wshadow
ifeq ($(MODE),release)
    CXXFLAGS += -O2 -DNDEBUG
else
    CXXFLAGS += -g -O0
endif
ifeq ($(WERROR),1)
    CXXFLAGS += -Werror
endif
# The sanitizers add checks to the compiled code: every memory access is checked against
# the bounds of its object (address), and operations whose result C++ leaves undefined,
# such as signed overflow, are reported (undefined). The first error stops the program, so
# a test run with an error fails. The objects go to their own folder (see BUILD above):
# mixing checked and unchecked objects does not work.
ifeq ($(SANITIZE),1)
    CXXFLAGS += -fsanitize=address,undefined -fno-sanitize-recover=all -fno-omit-frame-pointer
    # With the sanitizers, g++ reports "may be used uninitialized" inside the standard
    # library (std::regex, used by Catch2). clang has no such warning, and rejects the option.
    ifeq ($(findstring clang,$(CXX)),)
        CXXFLAGS += -Wno-maybe-uninitialized
    endif
endif

# -MMD -MP: next to each .o, the compiler writes a .d file listing the headers that the
# .cpp includes. make reads those files (last line of this Makefile), so changing a .hpp
# recompiles everything that uses it.
# WOF_BUILDING: wof.h then marks the API functions for export from the library.
CPPFLAGS := -Icpp/include -Icpp/external/alelus/include -DWOF_BUILDING -MMD -MP

# --- Platform ------------------------------------------------------------------
# The library is linked so that it needs nothing else at run time: on Windows the C++
# runtime goes inside the .dll (no libstdc++-6.dll or libgcc_s_seh-1.dll to ship), and
# BCryptGenRandom, which Alelus uses for entropy, comes from the bcrypt system library.
# Elsewhere, -fPIC is required for a shared library, -fvisibility=hidden exports only the
# functions marked in wof.h, and Alelus needs the thread library (pthread_atfork).
ifeq ($(OS),Windows_NT)
    EXE        := .exe
    LIB_EXT    := .dll
    SHARED     := -shared -static -static-libgcc -static-libstdc++
    LDLIBS     := -lbcrypt
    ifeq ($(SANITIZE),1)
        ifeq ($(findstring clang,$(CXX)),)
            $(error SANITIZE=1 is not supported by MinGW g++ on Windows. Run it on Linux or WSL)
        endif
    endif
else
    CXXFLAGS   += -fPIC -fvisibility=hidden -pthread
    LDLIBS     := -pthread
    ifeq ($(shell uname -s),Darwin)
        LIB_EXT := .dylib
        SHARED  := -dynamiclib
    else
        LIB_EXT := .so
        SHARED  := -shared
    endif
endif

# --- The game ------------------------------------------------------------------
# The library is named after the .name and .version written in the game definition:
# cpp/games/MysticWheel.cpp -> MysticWheel_v1.0.dll (or .so, .dylib).
GAME_SRC     := cpp/games/$(GAME).cpp
GAME_NAME    := $(shell sed -n 's/.*\.name *= *"\([^"]*\)".*/\1/p' $(GAME_SRC) 2>/dev/null)
GAME_VERSION := $(shell sed -n 's/.*\.version *= *"\([^"]*\)".*/\1/p' $(GAME_SRC) 2>/dev/null)
GAME_OBJ     := $(patsubst %.cpp,$(BUILD)/%.o,$(GAME_SRC))
LIB          := $(BUILD)/$(GAME_NAME)_v$(GAME_VERSION)$(LIB_EXT)

# The targets that build the library stop at once, with the list of games, when GAME names
# a file that does not exist or has no .name / .version. The others (tests, help, ...) do
# not need a game.
ifneq ($(if $(MAKECMDGOALS),$(filter all pytest run,$(MAKECMDGOALS)),all),)
    ifeq ($(wildcard $(GAME_SRC)),)
        $(error $(GAME_SRC) does not exist. Games available: $(basename $(notdir $(wildcard cpp/games/*.cpp))))
    endif
    ifeq ($(and $(GAME_NAME),$(GAME_VERSION)),)
        $(error $(GAME_SRC) must set .name and .version in its game definition)
    endif
endif

# --- Files ---------------------------------------------------------------------
# The engine and Alelus: used by both the game library and the test program
CORE_SRC  := $(wildcard cpp/src/*.cpp) $(wildcard cpp/external/alelus/src/*.cpp)
CORE_OBJ  := $(patsubst %.cpp,$(BUILD)/%.o,$(CORE_SRC))

TEST_SRC  := $(wildcard cpp/tests/*.cpp)
TEST_OBJ  := $(patsubst %.cpp,$(BUILD)/%.o,$(TEST_SRC))
TEST_BIN  := $(BUILD)/wof_tests$(EXE)

# Our own C++ files; not catch.hpp, and not Alelus, which has its own formatting
FORMAT_FILES := $(filter-out cpp/tests/catch.hpp, \
    $(wildcard cpp/include/wof/*.h cpp/include/wof/*.hpp cpp/src/*.cpp cpp/games/*.cpp \
               cpp/tests/*.cpp cpp/tests/*.hpp))

# --- Targets -------------------------------------------------------------------
.DEFAULT_GOAL := all
.PHONY: all tests pytest run format clean help

all: $(LIB)

$(LIB): $(CORE_OBJ) $(GAME_OBJ)
	@echo "[LD]  $@"
	@$(CXX) $(CXXFLAGS) $(SHARED) -o $@ $^ $(LDLIBS)

# Generic rule: any .cpp -> build/<mode>/<same path>.o
$(BUILD)/%.o: %.cpp
	@mkdir -p $(dir $@)
	@echo "[CXX] $<"
	@$(CXX) $(CPPFLAGS) $(CXXFLAGS) -c $< -o $@

# The test program links the engine directly, without a game: cpp/tests/ provides the game
# definition the tests need
$(TEST_BIN): $(TEST_OBJ) $(CORE_OBJ)
	@echo "[LD]  $@"
	@$(CXX) $(CXXFLAGS) -o $@ $^ $(LDLIBS)

tests: $(TEST_BIN)
	@echo "Running the C++ tests..."
	@./$(TEST_BIN) $(if $(T),"$(T)")

# The Python tests load the library through the WOF_LIBRARY environment variable
pytest: $(LIB)
ifeq ($(wildcard py/tests/*.py),)
	@echo "No Python tests yet: py/tests/ has no .py files."
else
	@echo "Running the Python tests..."
	@WOF_LIBRARY="$(abspath $(LIB))" $(PYTHON) -m pytest py/tests $(if $(T),-k "$(T)")
endif

run: $(LIB)
ifeq ($(wildcard py/main.py),)
	@echo "The game interface is not written yet: py/main.py does not exist."
else
	@$(PYTHON) py/main.py --library "$(LIB)"
endif

format:
	@clang-format -i $(FORMAT_FILES)
	@echo "Formatted $(words $(FORMAT_FILES)) file(s)."

clean:
	@rm -rf build
	@echo "build/ deleted"

help:
	@# print the comment block at the top, up to the closing line of '=' signs
	@sed -n '2,/^# ====/{/^# ====/!p;}' Makefile

# Header dependencies, generated by -MMD. The "-" ignores them while they do not exist.
-include $(CORE_OBJ:.o=.d) $(GAME_OBJ:.o=.d) $(TEST_OBJ:.o=.d)
