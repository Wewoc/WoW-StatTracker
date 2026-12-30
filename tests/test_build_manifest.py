# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Wewoc (github.com/wewoc)

from pathlib import Path

import pytest

from core import app_info
import build
import build_manifest as manifest
from game import casclib_asset
from pages import plotly_asset

ROOT = Path(__file__).resolve().parent.parent


def test_release_items_come_from_app_info():
    assert manifest.PROGRAM_ITEMS == app_info.PROGRAM_ITEMS
    assert manifest.ZIP_NAME == app_info.ZIP_ASSET_NAME
    assert manifest.CHECKSUM_NAME == app_info.ZIP_CHECKSUM_ASSET_NAME == "StatTracker.zip.sha256"


def test_all_bundled_and_shipped_sources_exist():
    for src, _dest in manifest.DATA_FILES:
        assert (ROOT / src).is_file(), src
    for rel in manifest.INFO_FILES + [manifest.LICENSE_FILE, manifest.ENTRY_POINT, "requirements.txt"]:
        assert (ROOT / rel).is_file(), rel
    assert (ROOT / manifest.ADDON_SRC / "StatTracker" / "StatTracker.toc").is_file()


def test_every_release_item_is_produced_by_the_build():
    produced = {app_info.EXE_NAME, "_internal",                       # PyInstaller onedir
                manifest.ADDON_SRC, manifest.INFO_DIR, manifest.LICENSE_FILE}   # build.copy_extras
    assert set(manifest.PROGRAM_ITEMS) == produced


def test_runtime_files_are_bundled():
    bundled = {Path(src).name for src, _ in manifest.DATA_FILES + manifest.FETCHED_FILES}
    assert {"template.html", "history.html", "movemap.html", "updater_helper.ps1", plotly_asset.FILENAME} <= bundled


def test_fetched_files_are_kept_apart_from_the_checked_in_ones():
    fetched = {Path(src).name for src, _ in manifest.FETCHED_FILES}
    assert fetched == {plotly_asset.FILENAME}
    assert not fetched & {Path(src).name for src, _ in manifest.DATA_FILES}


def fake_bundle(tmp_path, skip_file=None, skip_module=None, toc="ok"):
    """A finished PyInstaller folder reduced to what the check reads: the data files in _internal and the
    module table of the work folder."""
    dist = tmp_path / "dist" / "StatTracker"
    inside = dist / build.CONTENTS_DIR
    inside.mkdir(parents=True)
    for src, _dest in manifest.DATA_FILES + manifest.FETCHED_FILES + manifest.BUILT_FILES:
        if Path(src).name != skip_file:
            (inside / Path(src).name).write_text("x", encoding="utf-8")
    if skip_file != "en-US.pak":
        locales = inside / manifest.LOCALES_DIR
        locales.mkdir(parents=True)
        (locales / "en-US.pak").write_text("x", encoding="utf-8")
    modules = sorted(build.expected_modules(ROOT) - {skip_module})
    toc_path = tmp_path / "PYZ-00.toc"
    if toc == "ok":
        toc_path.write_text(repr(("x.pyz", [(m, f"/x/{m}.py", "PYMODULE") for m in modules])), encoding="utf-8")
    elif toc == "garbage":
        toc_path.write_text("not a table", encoding="utf-8")
    return dist, toc_path


def test_a_complete_bundle_has_no_problems(tmp_path):
    dist, toc = fake_bundle(tmp_path)
    assert build.bundle_problems(ROOT, dist, toc) == []


@pytest.mark.parametrize("name", ["template.html", "history.html", "updater_helper.ps1", plotly_asset.FILENAME])
def test_a_data_file_missing_from_the_bundle_is_reported(tmp_path, name):
    dist, toc = fake_bundle(tmp_path, skip_file=name)
    problems = build.bundle_problems(ROOT, dist, toc)
    assert len(problems) == 1 and name in problems[0]


@pytest.mark.parametrize("module", ["pages.stat_history", "app.stat_parser", "export.export_xlsx", "core.updater", "core", "openpyxl", "ctypes"])
def test_a_module_missing_from_the_bundle_is_reported(tmp_path, module):
    """Imports inside functions are the ones PyInstaller can miss; a bundle without them starts and then fails."""
    dist, toc = fake_bundle(tmp_path, skip_module=module)
    problems = build.bundle_problems(ROOT, dist, toc)
    assert len(problems) == 1 and module in problems[0]


def test_the_entry_script_is_not_expected_in_the_module_table():
    assert Path(manifest.ENTRY_POINT).stem not in build.expected_modules(ROOT)
    assert {"pages.stat_history", "pages", "openpyxl"} <= build.expected_modules(ROOT)


@pytest.mark.parametrize("toc", ["garbage", "absent"])
def test_an_unreadable_module_table_fails_loudly(tmp_path, toc):
    dist, toc_path = fake_bundle(tmp_path, toc=toc)
    problems = build.bundle_problems(ROOT, dist, toc_path)
    assert problems and "module table" in problems[-1]


def test_the_built_file_is_the_casclib_dll_and_not_a_checked_in_or_fetched_one():
    built = {Path(src).name for src, _ in manifest.BUILT_FILES}
    assert built == {casclib_asset.FILENAME}
    assert not built & {Path(src).name for src, _ in manifest.DATA_FILES + manifest.FETCHED_FILES}


def test_a_built_file_that_is_in_the_checkout_must_be_in_the_bundle(tmp_path, monkeypatch):
    monkeypatch.setattr(manifest, "BUILT_FILES", [("src/game/blp_decode.py", ".")])      # stands in: it exists
    dist, toc = fake_bundle(tmp_path, skip_file="blp_decode.py")
    problems = build.bundle_problems(ROOT, dist, toc)
    assert len(problems) == 1 and "blp_decode.py" in problems[0]


def test_a_built_file_that_is_not_in_the_checkout_is_not_expected_unless_required(tmp_path, monkeypatch):
    monkeypatch.setattr(manifest, "BUILT_FILES", [("src/absent-casclib.dll", ".")])
    dist, toc = fake_bundle(tmp_path)
    (dist / build.CONTENTS_DIR / "absent-casclib.dll").unlink(missing_ok=True)
    assert build.bundle_problems(ROOT, dist, toc) == []
    problems = build.bundle_problems(ROOT, dist, toc, require_built=True)
    assert len(problems) == 1 and "absent-casclib.dll" in problems[0]


def test_the_built_files_are_listed_when_they_exist_or_are_required(tmp_path):
    (tmp_path / "src").mkdir()
    assert build.built_files(tmp_path) == []
    (tmp_path / "src" / casclib_asset.FILENAME).write_bytes(b"x")
    assert build.built_files(tmp_path) == manifest.BUILT_FILES
    assert build.built_files(tmp_path / "elsewhere", require=True) == manifest.BUILT_FILES


def test_a_missing_dll_stops_the_build_only_when_it_is_required(monkeypatch, capsys):
    def cannot_build():
        raise build.casclib_build.CasclibBuildError("cmake not found")
    monkeypatch.setattr(build.casclib_build, "ensure", cannot_build)
    assert build.ensure_casclib(required=False) is False
    assert "reads no item icons" in capsys.readouterr().out
    with pytest.raises(SystemExit):
        build.ensure_casclib(required=True)


def test_ensure_casclib_reports_a_dll_that_is_there(monkeypatch):
    monkeypatch.setattr(build.casclib_build, "ensure", lambda: False)
    assert build.ensure_casclib(required=True) is True


def test_fetched_files_exist_once_they_were_fetched():
    missing = [src for src, _ in manifest.FETCHED_FILES if not (ROOT / src).is_file()]
    if missing:
        pytest.skip(f"not fetched yet ({', '.join(missing)}): python compiler/plotly_fetch.py")


# ------------------------------------------------------------------------ the trimmed files
def engine_tree(tmp_path):
    """A bundle folder with the files the trim looks at, in the places PyInstaller puts them."""
    dist = tmp_path / "dist" / "StatTracker"
    qt = dist / build.CONTENTS_DIR / "PyQt6" / "Qt6"
    for name in ("resources/qtwebengine_devtools_resources.pak", "resources/qtwebengine_devtools_resources.debug.pak",
                 "resources/qtwebengine_resources.pak", "translations/qt_de.qm", "translations/qtbase_fr.qm",
                 "translations/qtwebengine_locales/en-US.pak", "translations/qtwebengine_locales/de.pak",
                 "translations/qtwebengine_locales/fr.pak", "translations/qtwebengine_locales/zh-TW.pak"):
        path = qt / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(b"x" * 10)
    return dist, qt


def test_the_trim_removes_the_developer_tools_the_qt_texts_and_the_other_languages(tmp_path):
    dist, qt = engine_tree(tmp_path)
    count, size = build.trim_bundle(dist)
    assert (count, size) == (6, 60)
    left = sorted(str(p.relative_to(qt)).replace("\\", "/") for p in qt.rglob("*") if p.is_file())
    assert left == ["resources/qtwebengine_resources.pak", "translations/qtwebengine_locales/de.pak",
                    "translations/qtwebengine_locales/en-US.pak"]


def test_the_trim_keeps_exactly_the_listed_languages_and_the_fallback_is_one_of_them():
    assert "en-US" in manifest.KEEP_LOCALES and "de" in manifest.KEEP_LOCALES


def test_trimming_a_bundle_without_the_engine_is_not_an_error(tmp_path):
    (tmp_path / "dist" / "StatTracker" / build.CONTENTS_DIR).mkdir(parents=True)
    assert build.trim_bundle(tmp_path / "dist" / "StatTracker") == (0, 0)


def test_a_bundle_without_the_fallback_language_pack_is_reported(tmp_path):
    dist, toc = fake_bundle(tmp_path, skip_file="en-US.pak")
    problems = build.bundle_problems(ROOT, dist, toc)
    assert len(problems) == 1 and "fallback language pack" in problems[0]
