# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Wewoc (github.com/wewoc)
# updater.prepare_addon (R2b): the addon ZIP is downloaded with a hard size cap, verified by its SHA256 (no checksum, no addon), every entry of the
# archive is checked BEFORE anything is written, the files are extracted one by one, any failure is exactly one translated message and leaves no
# _addon_pending/ behind. The tests assert that the archive check REFUSES: zipfile.extractall would quietly cut a ".." out of a name, so "nothing
# was written outside" alone would also pass with a missing check.

import hashlib
import stat
import warnings
import zipfile

import pytest

from core import app_info
from core import updater
from game import wow_install

GOOD = {
    "StatTracker/StatTracker.toc": "## Interface: 120105\n## Version: 9.9.9\n\nStatTracker.lua\nUI.lua\n",
    "StatTracker/StatTracker.lua": "-- main\n",
    "StatTracker/UI.lua": "-- ui\n",
}
FOLDER_ATTRS = (0o40755 << 16) | 0x10


@pytest.fixture
def allow_files(monkeypatch):
    monkeypatch.setattr(updater, "ALLOWED_SCHEMES", ("https", "file"))


@pytest.fixture
def no_extraction(monkeypatch):
    """A test that uses this must be stopped by the archive check: reaching the extraction fails it."""
    def reached(*_args, **_kwargs):
        raise AssertionError("extraction reached")
    monkeypatch.setattr(updater, "_extract_members", reached)


@pytest.fixture
def base(tmp_path):
    folder = tmp_path / "app"
    folder.mkdir()
    return folder


def write_zip(path, entries):
    """entries: [(name, data)] or [(name, data, mutate)]; the name is set on the ZipInfo AFTER it is built (zipfile changes a backslash on
    Windows only), mutate(info) may change more (link bits, flags)."""
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")             # zipfile warns about a name that is there twice
        with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as zf:
            for entry in entries:
                info = zipfile.ZipInfo("x", date_time=(1980, 1, 1, 0, 0, 0))
                info.filename = entry[0]
                info.compress_type = zipfile.ZIP_DEFLATED
                if len(entry) > 2:
                    entry[2](info)
                zf.writestr(info, entry[1])


def make_addon(folder, extra=(), entries=None, checksum=None):
    """Writes StatTracker-addon.zip and its .sha256 into `folder`; returns (zip_url, checksum_url)."""
    folder.mkdir(parents=True, exist_ok=True)
    zip_path = folder / "StatTracker-addon.zip"
    write_zip(zip_path, list(GOOD.items() if entries is None else entries) + list(extra))
    digest = checksum or hashlib.sha256(zip_path.read_bytes()).hexdigest()
    sum_path = folder / (zip_path.name + ".sha256")
    sum_path.write_text(f"{digest}  {zip_path.name}\n", encoding="ascii")
    return zip_path.as_uri(), sum_path.as_uri()


def snapshot(root):
    return sorted(str(p.relative_to(root)) for p in root.rglob("*"))


def assert_refused(tmp_path, base, urls, match):
    """prepare_addon raises exactly this message, _addon_pending/ is gone and nothing new exists anywhere below tmp_path."""
    before = snapshot(tmp_path)
    with pytest.raises(RuntimeError, match=match):
        updater.prepare_addon(base, *urls)
    assert not (base / "_addon_pending").exists()
    assert snapshot(tmp_path) == before


# ---------------------------------------------------------------- the good case
def test_the_checked_folder_is_extracted_and_the_zip_removed(tmp_path, base, allow_files):
    urls = make_addon(tmp_path / "rel")
    folder = updater.prepare_addon(base, *urls)
    assert folder == base / "_addon_pending" / "StatTracker"
    for name, text in GOOD.items():
        assert (base / "_addon_pending" / name).read_text(encoding="utf-8") == text
    assert not (base / "_addon_pending" / "addon.zip").exists()


def test_folder_entries_are_allowed_and_do_not_count_as_files(tmp_path, base, allow_files):
    extra = [("StatTracker/", b"", lambda i: setattr(i, "external_attr", FOLDER_ATTRS)),
             ("StatTracker/Libs/", b"", lambda i: setattr(i, "external_attr", FOLDER_ATTRS))]
    urls = make_addon(tmp_path / "rel", entries=extra + list(GOOD.items()))
    assert (updater.prepare_addon(base, *urls) / "UI.lua").is_file()


def test_the_toc_is_read_with_a_bom_crlf_comments_directives_backslashes_and_any_capitalisation(tmp_path, base, allow_files):
    toc = "\ufeff## Version: 1\r\n# a comment\r\n\r\nStatTracker.lua\r\nlibs\\Foo.LUA [AllowLoadGameType mainline]\r\n"
    entries = [("StatTracker/StatTracker.toc", toc), ("StatTracker/StatTracker.lua", "-- main"), ("StatTracker/Libs/foo.lua", "-- lib")]
    urls = make_addon(tmp_path / "rel", entries=entries)
    assert (updater.prepare_addon(base, *urls) / "Libs" / "foo.lua").is_file()


def test_toc_file_names():
    assert updater.toc_file_names("## Title: x\n\n# note\nA.lua\r\n  B\\C.xml [Directive x]  \n") == ["A.lua", "B/C.xml"]


def test_a_second_run_cleans_the_leftover_of_the_first(tmp_path, base, allow_files):
    (base / "_addon_pending").mkdir()
    (base / "_addon_pending" / "stale.txt").write_text("old", encoding="utf-8")
    updater.prepare_addon(base, *make_addon(tmp_path / "rel"))
    assert not (base / "_addon_pending" / "stale.txt").exists()


def test_clear_addon_pending_removes_the_folder_and_does_not_mind_a_missing_one(tmp_path, base, allow_files):
    updater.prepare_addon(base, *make_addon(tmp_path / "rel"))
    updater.clear_addon_pending(base)
    assert not (base / "_addon_pending").exists()
    updater.clear_addon_pending(base)
    updater.clear_addon_pending(tmp_path / "does-not-exist")


# ---------------------------------------------------------------- checksum, https, download
def test_a_wrong_checksum_discards_everything(tmp_path, base, allow_files):
    assert_refused(tmp_path, base, make_addon(tmp_path / "rel", checksum="0" * 64), "Checksum mismatch")


def test_no_checksum_file_means_no_addon(tmp_path, base, allow_files):
    zip_url, _ = make_addon(tmp_path / "rel")
    assert_refused(tmp_path, base, (zip_url, None), "checksum")


@pytest.mark.parametrize("content", ["", "  \n"], ids=["empty", "blank"])
def test_an_empty_checksum_file_is_refused_with_the_checksum_message(tmp_path, base, allow_files, content):
    zip_url, sum_url = make_addon(tmp_path / "rel")
    (tmp_path / "rel" / "StatTracker-addon.zip.sha256").write_text(content, encoding="ascii")
    assert_refused(tmp_path, base, (zip_url, sum_url), "does not publish a checksum file")


def test_a_file_that_is_not_a_zip_is_refused(tmp_path, base, allow_files):
    rel = tmp_path / "rel"
    rel.mkdir()
    (rel / "a.zip").write_bytes(b"this is not a zip")
    (rel / "a.zip.sha256").write_text(hashlib.sha256(b"this is not a zip").hexdigest(), encoding="ascii")
    assert_refused(tmp_path, base, ((rel / "a.zip").as_uri(), (rel / "a.zip.sha256").as_uri()), "not a valid ZIP")


def test_only_https_is_accepted_by_default(tmp_path, base):
    urls = make_addon(tmp_path / "rel")                    # file:// addresses
    assert_refused(tmp_path, base, urls, "Refused download address")


def test_a_missing_download_is_a_download_error(tmp_path, base, allow_files):
    _, sum_url = make_addon(tmp_path / "rel")
    assert_refused(tmp_path, base, ((tmp_path / "rel" / "nope.zip").as_uri(), sum_url), "Download failed")


def test_a_download_over_the_cap_is_stopped(tmp_path, base, allow_files, monkeypatch):
    urls = make_addon(tmp_path / "rel")
    monkeypatch.setattr(updater, "ADDON_MAX_BYTES", 200)
    assert_refused(tmp_path, base, urls, "larger than allowed")


def test_a_checksum_file_over_the_cap_is_refused(tmp_path, base, allow_files):
    zip_url, sum_url = make_addon(tmp_path / "rel")
    (tmp_path / "rel" / "StatTracker-addon.zip.sha256").write_text("a" * 5000, encoding="ascii")
    assert_refused(tmp_path, base, (zip_url, sum_url), "larger than allowed")


# ---------------------------------------------------------------- the archive check refuses (extraction is never reached)
def link(info):
    info.external_attr = (stat.S_IFLNK | 0o777) << 16


UNSAFE = [
    ("StatTracker/../evil.lua",), ("/StatTracker/evil.lua",), ("StatTracker\\..\\evil.lua",), ("C:/evil.lua",), ("StatTracker/C:evil.lua",),
    ("StatTracker/evil.lua.",), ("StatTracker/evil.lua ",), ("StatTracker/NUL.lua",), ("StatTracker/aux.txt",), ("StatTracker//evil.lua",),
    ("StatTracker/./evil.lua",), ("StatTracker/UI.lua", b"-- again"), ("StatTracker/ui.LUA", b"-- case"),
    ("StatTracker/CON .lua",), ("StatTracker/COM¹.lua",), ("StatTracker/lpt².txt",),
    ("StatTracker/evil.dll",), ("StatTracker/evil.exe",), ("StatTracker/run.ps1",), ("StatTracker/README",),
    ("StatTracker/link.lua", b"UI.lua", link),
]


@pytest.mark.usefixtures("allow_files", "no_extraction")
@pytest.mark.parametrize("entry", UNSAFE, ids=[e[0] for e in UNSAFE])
def test_an_unsafe_entry_is_refused_before_anything_is_written(tmp_path, base, entry):
    name, *rest = entry
    extra = [(name, rest[0] if rest else b"x", *rest[1:])]
    assert_refused(tmp_path, base, make_addon(tmp_path / "rel", extra=extra), "refused entry")


def test_an_encrypted_entry_is_refused(tmp_path):
    """Set on the opened archive: zipfile resets the flag when it writes an entry, so a ZIP with an encrypted entry cannot be built with it."""
    path = tmp_path / "a.zip"
    write_zip(path, list(GOOD.items()))
    with zipfile.ZipFile(path) as zf:
        zf.getinfo("StatTracker/UI.lua").flag_bits |= 0x1
        with pytest.raises(RuntimeError, match="refused entry"):
            updater.check_addon_archive(zf)


LAYOUT = {
    "a second top folder": [("Other/x.lua", b"-")],
    "a file named like the folder": [("StatTracker", b"-")],
}


@pytest.mark.usefixtures("allow_files", "no_extraction")
@pytest.mark.parametrize("extra", LAYOUT.values(), ids=list(LAYOUT))
def test_a_wrong_layout_is_refused(tmp_path, base, extra):
    assert_refused(tmp_path, base, make_addon(tmp_path / "rel", extra=extra), "expected layout")


@pytest.mark.usefixtures("allow_files", "no_extraction")
def test_the_top_folder_is_compared_case_sensitively(tmp_path, base):
    entries = [(name.replace("StatTracker/", "stattracker/"), data) for name, data in GOOD.items()]
    assert_refused(tmp_path, base, make_addon(tmp_path / "rel", entries=entries), "expected layout")


@pytest.mark.usefixtures("allow_files", "no_extraction")
@pytest.mark.parametrize("missing", ["StatTracker/StatTracker.toc", "StatTracker/StatTracker.lua"])
def test_the_toc_and_the_main_lua_must_be_there(tmp_path, base, missing):
    entries = [(name, data) for name, data in GOOD.items() if name != missing]
    assert_refused(tmp_path, base, make_addon(tmp_path / "rel", entries=entries), "expected layout")


@pytest.mark.usefixtures("allow_files", "no_extraction")
def test_a_file_the_toc_names_must_be_in_the_archive(tmp_path, base):
    entries = [(name, data) for name, data in GOOD.items() if name != "StatTracker/UI.lua"]
    assert_refused(tmp_path, base, make_addon(tmp_path / "rel", entries=entries), r"named in the \.toc but not contained: UI\.lua")


@pytest.mark.usefixtures("allow_files", "no_extraction")
def test_more_than_the_allowed_number_of_files_is_refused(tmp_path, base):
    extra = [(f"StatTracker/f{i}.lua", b"-") for i in range(updater.ADDON_MAX_FILES - len(GOOD) + 1)]
    assert_refused(tmp_path, base, make_addon(tmp_path / "rel", extra=extra), f"more than {updater.ADDON_MAX_FILES} files")


def test_exactly_the_allowed_number_of_files_is_fine(tmp_path, base, allow_files):
    extra = [(f"StatTracker/f{i}.lua", b"-") for i in range(updater.ADDON_MAX_FILES - len(GOOD))]
    updater.prepare_addon(base, *make_addon(tmp_path / "rel", extra=extra))


@pytest.mark.usefixtures("allow_files", "no_extraction")
def test_a_file_that_claims_more_than_the_cap_is_refused(tmp_path, base):
    extra = [("StatTracker/Big.lua", b"-" * (updater.ADDON_MAX_BYTES + 1))]          # packs to a few KB: the ZIP itself is under the cap
    assert_refused(tmp_path, base, make_addon(tmp_path / "rel", extra=extra), "larger than allowed")


# ---------------------------------------------------------------- the extraction counts what it writes
def test_the_extraction_counts_the_bytes_really_written(tmp_path):
    path = tmp_path / "a.zip"
    write_zip(path, [("StatTracker/A.lua", b"x" * 100)])
    with zipfile.ZipFile(path) as zf:
        members = [(zf.infolist()[0], ["StatTracker", "A.lua"])]
        with pytest.raises(RuntimeError, match="larger than allowed"):
            updater._extract_members(zf, members, tmp_path / "out", 10)


def test_the_extraction_refuses_a_path_that_leaves_the_folder(tmp_path):
    path = tmp_path / "a.zip"
    write_zip(path, [("StatTracker/A.lua", b"x")])
    with zipfile.ZipFile(path) as zf:
        members = [(zf.infolist()[0], ["StatTracker", "..", "..", "evil.lua"])]
        with pytest.raises(RuntimeError, match="refused entry"):
            updater._extract_members(zf, members, tmp_path / "out", 100)
    assert not (tmp_path / "evil.lua").exists()


# ---------------------------------------------------------------- exactly one message, whatever goes wrong
@pytest.mark.parametrize("error, match", [
    (ValueError("boom"), "could not be prepared: ValueError: boom"),
    (NotImplementedError("compression"), "not a valid ZIP"),
    (OSError("disk full"), "could not be prepared: disk full"),
], ids=["ValueError", "NotImplementedError", "OSError"])
def test_any_failure_while_extracting_is_one_translated_message(tmp_path, base, allow_files, monkeypatch, error, match):
    def broken(*_args, **_kwargs):
        raise error
    monkeypatch.setattr(updater, "_extract_members", broken)
    assert_refused(tmp_path, base, make_addon(tmp_path / "rel"), match)


def test_two_failures_in_a_row_leave_nothing_behind(tmp_path, base, allow_files):
    urls = make_addon(tmp_path / "rel", checksum="0" * 64)
    for _ in range(2):
        assert_refused(tmp_path, base, urls, "Checksum mismatch")


# ---------------------------------------------------------------- the constants
def test_the_folder_of_the_zip_is_the_folder_of_the_installed_addon():
    assert updater.ADDON_FOLDER == wow_install.ADDON_NAME


def test_the_pending_folder_is_not_a_program_item():
    assert updater.ADDON_PENDING_DIRNAME not in app_info.PROGRAM_ITEMS
    assert updater.ADDON_PENDING_DIRNAME != updater.UPDATE_PENDING_DIRNAME
