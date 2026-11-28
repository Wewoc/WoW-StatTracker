# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Wewoc (github.com/wewoc)
# actions.prepare_addon_source (R2b, step B1): where the install button takes the addon from. GitHub is used only for a release that is strictly newer
# than the bundled copy AND the installed addon; equal, older or doubtful means the bundled copy (no download); every failure is a reason and no folder,
# never something unchecked, never an exception. The ZIPs are the real ones (compiler/addon_zip.py), reached over file:// addresses.

import hashlib
import importlib.util
import re
import urllib.error
from pathlib import Path

import pytest

from app import actions
from core import app_info
from core import paths
from core import updater
from game import wow_install

ROOT = Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location("addon_zip", ROOT / "compiler" / "addon_zip.py")
addon_zip = importlib.util.module_from_spec(spec)
spec.loader.exec_module(addon_zip)
SRC = ROOT / "addon" / "StatTracker"
REAL = wow_install.toc_version(SRC / "StatTracker.toc")        # the version the real ZIP carries
RETAIL = "_retail_"


def set_version(toc, version):
    toc.write_text(re.sub(r"(?m)^## Version:.*$", f"## Version: {version}", toc.read_text(encoding="utf-8")), encoding="utf-8")


class Setup:
    """The pieces of one scenario: the instance folder with the bundled copy, a fake WoW folder, the release GitHub would answer with."""

    def __init__(self, tmp_path, instance, fake_wow, monkeypatch):
        self.tmp, self.instance, self.wow, self.monkeypatch = tmp_path, instance, fake_wow, monkeypatch
        self.bundled_toc = paths.addon_src() / "StatTracker.toc"
        self.asked = []
        monkeypatch.setattr(updater, "ALLOWED_SCHEMES", ("https", "file"))

    def bundled(self, version):
        set_version(self.bundled_toc, version)

    def installed(self, version):
        """Installs the bundled copy and then gives the installed one this version."""
        wow_install.install_addon(self.wow, RETAIL)
        set_version(wow_install.addon_dir(self.wow, RETAIL) / "StatTracker.toc", version)

    def release(self, tag=None, zip_bytes=None, checksum=None, assets=True, checksum_asset=True):
        """Writes the ZIP and its checksum and makes GitHub answer with a release that names them; returns the release data."""
        tag = tag or f"v{REAL}"
        folder = self.tmp / "rel"
        folder.mkdir(exist_ok=True)
        data = zip_bytes or addon_zip.make_zip(SRC)
        (folder / app_info.ADDON_ZIP_ASSET_NAME).write_bytes(data)
        (folder / app_info.ADDON_ZIP_CHECKSUM_ASSET_NAME).write_text(f"{checksum or hashlib.sha256(data).hexdigest()}  x\n", encoding="ascii")
        listed = []
        if assets:
            listed.append({"name": app_info.ADDON_ZIP_ASSET_NAME, "browser_download_url": (folder / app_info.ADDON_ZIP_ASSET_NAME).as_uri()})
        if assets and checksum_asset:
            listed.append({"name": app_info.ADDON_ZIP_CHECKSUM_ASSET_NAME,
                           "browser_download_url": (folder / app_info.ADDON_ZIP_CHECKSUM_ASSET_NAME).as_uri()})
        return self.answer({"tag_name": tag, "assets": listed})

    def answer(self, data=None, error=None):
        def fetch(url=None, timeout=5):
            self.asked.append(url)
            if error:
                raise error
            return data
        self.monkeypatch.setattr(updater, "fetch_latest_release", fetch)
        return data

    def no_download(self):
        def reached(*_args, **_kwargs):
            raise AssertionError("a download was started")
        self.monkeypatch.setattr(updater, "prepare_addon", reached)

    def pending(self):
        return self.instance / "_addon_pending"

    def source(self):
        return actions.prepare_addon_source(self.wow, RETAIL)


@pytest.fixture
def setup(tmp_path, instance, fake_wow, monkeypatch):
    return Setup(tmp_path, instance, fake_wow, monkeypatch)


# ---------------------------------------------------------------- the check at GitHub
def test_the_addon_release_is_asked_of_the_addon_repository_and_handed_on_as_it_is(monkeypatch):
    asked = []
    monkeypatch.setattr(updater, "fetch_latest_release", lambda url=None, timeout=5: asked.append(url) or {"tag_name": "v9.9.9"})
    assert actions.fetch_addon_release() == ("addon_release", {"tag_name": "v9.9.9"})
    assert asked == [app_info.ADDON_LATEST_API_URL] and asked[0] != app_info.LATEST_API_URL


def _fetched_with(monkeypatch, error):
    def fetch(url=None, timeout=5):
        raise error
    monkeypatch.setattr(updater, "fetch_latest_release", fetch)
    return actions.fetch_addon_release()


def test_a_repository_without_a_release_is_no_error(monkeypatch):
    err = urllib.error.HTTPError("https://api.github.com/x", 404, "Not Found", None, None)
    assert _fetched_with(monkeypatch, err) == ("addon_release", {})


@pytest.mark.parametrize("error, text", [
    (urllib.error.HTTPError("https://api.github.com/x", 403, "rate limit", None, None), "403"),
    (OSError("offline"), "offline"),
    (ValueError("garbage"), "garbage"),
], ids=["rate limit", "offline", "any other error"])
def test_every_other_failure_of_the_check_is_reported_not_raised(monkeypatch, error, text):
    kind, message = _fetched_with(monkeypatch, error)
    assert kind == "addon_release_error" and text in message


# ---------------------------------------------------------------- versions
@pytest.mark.parametrize("data, expected", [
    ({"tag_name": "v0.2.6"}, "0.2.6"), ({"tag_name": "0.3.0"}, "0.3.0"), ({"tag_name": " V1.0 "}, "1.0"),
    ({"tag_name": "latest"}, None), ({"tag_name": "v1.2.x"}, None), ({"tag_name": ""}, None), ({}, None), (None, None),
])
def test_the_version_of_a_release_is_its_tag_when_that_is_a_plain_dotted_number(data, expected):
    assert actions.release_version(data) == expected


@pytest.mark.parametrize("latest, installed, bundled, expected", [
    ("0.2.6", "0.2.5", "0.2.5", True),         # newer than both
    ("0.2.6", None, "0.2.5", True),            # not installed: only the bundled copy counts
    ("0.2.5", "0.2.4", "0.2.5", False),        # the same as the bundled copy: no download
    ("0.2.5", "0.2.5", "0.2.4", False),        # the same as the installed one
    ("0.2.5", "0.2.6", "0.2.4", False),        # installed is newer
    ("0.2.4", "0.2.3", "0.2.5", False),        # older than the bundled copy
    ("0.2.6", "by hand", "0.2.5", False),      # an installed version that is no number: doubt, no download
    ("0.2.6", "0.2.5", None, False),           # the bundled version is unknown
    (None, "0.2.5", "0.2.5", False),
])
def test_a_download_is_wanted_only_for_a_strictly_newer_addon(latest, installed, bundled, expected):
    assert actions.wants_download(latest, installed, bundled) is expected


# ---------------------------------------------------------------- the bundled copy is enough
def test_no_release_at_all_means_the_bundled_copy_without_a_word(setup):
    setup.answer({})
    setup.no_download()
    assert setup.source() == actions.AddonSource()


def test_a_failed_check_means_the_bundled_copy_and_a_reason(setup):
    setup.answer(error=OSError("offline"))
    setup.no_download()
    result = setup.source()
    assert result.folder is None and result.version is None and "offline" in result.reason


def test_the_same_version_as_the_bundled_copy_is_not_downloaded(setup):
    setup.release()                                    # the real ZIP, the bundled copy has the same version
    setup.no_download()
    assert setup.source() == actions.AddonSource()
    assert setup.asked == [app_info.ADDON_LATEST_API_URL]


def test_a_newer_installed_addon_is_not_replaced_by_a_download(setup):
    setup.bundled("0.0.1")
    setup.installed("99.0.0")
    setup.release()
    setup.no_download()
    assert setup.source() == actions.AddonSource()


def test_a_release_older_than_the_bundled_copy_is_not_downloaded(setup):
    setup.bundled("99.0.0")
    setup.release()
    setup.no_download()
    assert setup.source() == actions.AddonSource()


def test_a_tag_that_is_no_version_is_a_reason_and_no_download(setup):
    setup.bundled("0.0.1")
    setup.release(tag="latest")
    setup.no_download()
    result = setup.source()
    assert result.folder is None and "not a version: latest" in result.reason


# ---------------------------------------------------------------- the download
@pytest.mark.parametrize("installed", [None, "0.1.0"], ids=["not installed", "older installed"])
def test_a_newer_release_is_downloaded_checked_and_handed_out_as_a_folder(setup, installed):
    setup.bundled("0.0.1")
    if installed:
        setup.installed(installed)
    setup.release()
    result = setup.source()
    assert result.reason is None and result.version == REAL
    assert result.folder == setup.pending() / "StatTracker"
    found = {p.relative_to(result.folder).as_posix(): p.read_bytes() for p in result.folder.rglob("*") if p.is_file()}
    assert found == {p.relative_to(SRC).as_posix(): p.read_bytes() for p in SRC.rglob("*") if p.is_file() and "__pycache__" not in p.parts}


def test_the_folder_can_be_installed_and_the_installed_addon_then_has_the_new_version(setup):
    setup.bundled("0.0.1")
    result = (setup.release(), setup.source())[1]
    res = wow_install.install_addon(setup.wow, RETAIL, addon_src=result.folder)
    assert res.kept is False and wow_install.toc_version(res.dest / "StatTracker.toc") == REAL
    updater.clear_addon_pending(setup.instance)
    assert not setup.pending().exists()


def test_a_release_without_the_zip_is_a_reason(setup):
    setup.bundled("0.0.1")
    setup.release(assets=False)
    result = setup.source()
    assert result.folder is None and f"no asset {app_info.ADDON_ZIP_ASSET_NAME}" in result.reason
    assert not setup.pending().exists()


def test_a_release_without_a_checksum_is_a_reason_and_leaves_nothing(setup):
    setup.bundled("0.0.1")
    setup.release(checksum_asset=False)
    result = setup.source()
    assert result.folder is None and "checksum" in result.reason
    assert not setup.pending().exists()


def test_a_wrong_checksum_is_a_reason_and_leaves_nothing(setup):
    setup.bundled("0.0.1")
    setup.release(checksum="0" * 64)
    result = setup.source()
    assert result.folder is None and "Checksum mismatch" in result.reason
    assert not setup.pending().exists()


def test_a_package_that_does_not_carry_the_version_of_its_tag_is_refused(setup):
    """The tag says 9.9.9, the .toc in the ZIP says what the repository says: nothing is installed."""
    setup.bundled("0.0.1")
    setup.release(tag="v9.9.9")
    result = setup.source()
    assert result.folder is None and result.version is None
    assert f"addon version in the package ({REAL}) does not match the release tag (9.9.9)" in result.reason
    assert not setup.pending().exists()


@pytest.mark.parametrize("error, text", [
    (RuntimeError("refused entry"), "refused entry"),
    (ValueError("boom"), "ValueError: boom"),
    (OSError("disk full"), "disk full"),
], ids=["RuntimeError", "ValueError", "OSError"])
def test_whatever_goes_wrong_in_the_download_is_one_reason_and_never_an_exception(setup, error, text):
    setup.bundled("0.0.1")
    setup.release()

    def broken(*_args, **_kwargs):
        raise error
    setup.monkeypatch.setattr(updater, "prepare_addon", broken)
    result = setup.source()
    assert result.folder is None and text in result.reason
    assert not setup.pending().exists()


# ---------------------------------------------------------------- the status line
def _status(wow, latest, variant=RETAIL):
    return actions.status_parts(wow, [variant], "ACC1", variant, addon_latest=latest)[-1]


def test_an_installed_addon_in_order_shows_a_newer_release_at_github(fake_wow):
    wow_install.install_addon(fake_wow, RETAIL)
    installed = wow_install.toc_version(wow_install.addon_dir(fake_wow, RETAIL) / "StatTracker.toc")
    assert _status(fake_wow, "99.0.0") == f"Addon: version {installed} (new: 99.0.0) - update the addon"


@pytest.mark.parametrize("latest", [None, "", "0.0.1", REAL], ids=["unknown", "empty", "older", "the same"])
def test_nothing_is_added_when_github_has_nothing_newer(fake_wow, latest):
    wow_install.install_addon(fake_wow, RETAIL)
    assert _status(fake_wow, latest) == f"Addon: version {REAL}"


def test_a_missing_addon_and_an_outdated_one_keep_their_own_text(fake_wow, instance):
    assert _status(fake_wow, "99.0.0") == "Addon: not installed"
    wow_install.install_addon(fake_wow, RETAIL)
    set_version(wow_install.addon_dir(fake_wow, RETAIL) / "StatTracker.toc", "0.0.1")
    assert "Addon: outdated" in _status(fake_wow, "99.0.0") and "(new:" not in _status(fake_wow, "99.0.0")


def test_the_status_without_the_new_argument_is_unchanged(fake_wow):
    wow_install.install_addon(fake_wow, RETAIL)
    assert actions.status_parts(fake_wow, [RETAIL], "ACC1", RETAIL)[-1] == f"Addon: version {REAL}"
