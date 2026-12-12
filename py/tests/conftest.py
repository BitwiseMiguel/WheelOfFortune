"""Shared fixtures of the Python tests.

"make pytest" builds the library and passes its path in WOF_LIBRARY. Run directly with
"python -m pytest py/tests", the tests look for the library built by make; without one, the
tests of the real library are skipped and only the mock is tested.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

# The tests import the package from py/, wherever pytest is started
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from wof import LibraryNotFoundError, MockLibrary, NativeLibrary  # noqa: E402


@pytest.fixture(scope="session")
def native_library() -> NativeLibrary:
    try:
        return NativeLibrary()
    except LibraryNotFoundError as error:
        pytest.skip(f"no game library ({error})")


@pytest.fixture(params=["native", "mock"])
def library(request: pytest.FixtureRequest):
    """Each test that uses this fixture runs twice: on the real library and on the mock."""
    if request.param == "native":
        return request.getfixturevalue("native_library")
    return MockLibrary()


@pytest.fixture
def game(library):
    """A reproducible game (fixed seed), closed after the test."""
    with library.new_game(seed=2026) as g:
        yield g
