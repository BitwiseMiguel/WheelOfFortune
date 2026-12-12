"""What only the real library has: finding the library file, and checking its protocol."""

from __future__ import annotations

import pytest

from wof import LibraryNotFoundError, ProtocolError, find_library, native, open_library


class TestFindLibrary:
    @pytest.fixture
    def repository(self, tmp_path, monkeypatch):
        """An empty repository, as find_library sees it, with WOF_LIBRARY unset."""
        monkeypatch.setattr(native, "REPOSITORY", tmp_path)
        monkeypatch.delenv("WOF_LIBRARY", raising=False)
        return tmp_path

    def make_library(self, folder, name):
        folder.mkdir(parents=True, exist_ok=True)
        path = folder / f"{name}{native.LIBRARY_SUFFIX}"
        path.write_bytes(b"")
        return path

    def test_nothing_built_says_to_run_make(self, repository):
        with pytest.raises(LibraryNotFoundError, match="make"):
            find_library()

    def test_the_library_built_by_make(self, repository):
        built = self.make_library(repository / "build/debug", "MysticWheel_v1.0")
        assert find_library() == built

    def test_release_comes_before_debug(self, repository):
        self.make_library(repository / "build/debug", "MysticWheel_v1.0")
        release = self.make_library(repository / "build/release", "MysticWheel_v1.0")
        assert find_library() == release

    def test_two_libraries_in_one_folder_must_be_chosen_between(self, repository):
        self.make_library(repository / "build/release", "MysticWheel_v1.0")
        self.make_library(repository / "build/release", "OtherWheel_v2.0")
        with pytest.raises(LibraryNotFoundError, match="more than one"):
            find_library()

    def test_the_environment_variable_comes_before_the_build_folders(
        self, repository, monkeypatch
    ):
        self.make_library(repository / "build/release", "MysticWheel_v1.0")
        chosen = self.make_library(repository / "elsewhere", "Chosen")
        monkeypatch.setenv("WOF_LIBRARY", str(chosen))
        assert find_library() == chosen

    def test_a_path_given_comes_first(self, repository, monkeypatch):
        monkeypatch.setenv("WOF_LIBRARY", str(repository / "missing.so"))
        given = self.make_library(repository / "elsewhere", "Given")
        assert find_library(given) == given

    def test_a_path_that_does_not_exist(self, repository):
        with pytest.raises(LibraryNotFoundError, match="does not exist"):
            find_library(repository / "nothing.dll")


class TestMsysPaths:
    """make on Windows runs in the MSYS2 shell, which writes paths as /c/Users/..."""

    @pytest.mark.parametrize(
        "path, expected",
        [
            ("/c/Users/me/MysticWheel_v1.0.dll", "C:/Users/me/MysticWheel_v1.0.dll"),
            ("/d", "D:/"),
            ("C:/Users/me/x.dll", "C:/Users/me/x.dll"),
            ("build/release/x.dll", "build/release/x.dll"),
            ("/home/me/x.dll", "/home/me/x.dll"),
        ],
    )
    def test_on_windows(self, path, expected):
        assert native.from_msys_path(path, platform="win32") == expected

    def test_unchanged_elsewhere(self):
        assert native.from_msys_path("/c/x.so", platform="linux") == "/c/x.so"


class TestOpenLibrary:
    def test_a_missing_library_is_an_error_not_the_mock(self, tmp_path):
        with pytest.raises(LibraryNotFoundError):
            open_library(tmp_path / "missing.so")

    def test_the_mock_only_when_asked_for(self):
        assert open_library(mock=True).info.name.endswith("(mock)")

    def test_the_real_library(self, native_library):
        library = open_library(native_library.path)
        assert library.info == native_library.info
        assert not library.info.name.endswith("(mock)")


class TestProtocol:
    def test_a_library_with_another_protocol_is_refused(self, native_library, monkeypatch):
        monkeypatch.setattr(native, "SUPPORTED_PROTOCOL", 99)
        with pytest.raises(ProtocolError, match="protocol 1"):
            native.NativeLibrary(native_library.path)
