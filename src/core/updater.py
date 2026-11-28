#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Wewoc (github.com/wewoc)
# updater.py
# StatTracker - self-update, client side (pattern from Garmin Local Archive).
# stdlib + app_info/paths/i18n only, no GUI.
#
# Flow:
#   fetch_latest_release()   GitHub "latest release" JSON
#   resolve_release_asset()  exact asset name -> download URL (no guessing)
#   prepare_update()         download ZIP, verify SHA256 (fail closed), extract to
#                            <base>/_update_pending/. Nothing outside that folder is
#                            touched; on any error it is removed again.
#   launch_helper()          starts updater_helper.ps1 detached (copied to a temp
#                            folder first). The helper waits for this process, swaps
#                            ONLY app_info.PROGRAM_ITEMS (never data/), restarts the
#                            app and rolls back if the new version does not start.
#   write_success_flag()     startup handshake: the new version signals "window is up".
#
# The addon (R2b) has its own, stricter path next to it: prepare_addon() downloads the addon ZIP of the repository
# app_info.ADDON_REPO_NAME with a hard size cap, verifies SHA256 (fail closed), checks every entry of the archive BEFORE
# anything is written (check_addon_archive) and extracts entry by entry into <base>/_addon_pending/StatTracker. It never
# touches the installed addon or the program; wow_install.install_addon copies the folder later, clear_addon_pending removes it.

import hashlib
import json
import re
import shutil
import stat
import subprocess
import tempfile
import urllib.parse
import urllib.request
import zipfile
from pathlib import Path, PurePosixPath

from core import app_info
from core import paths
from core.i18n import t

UPDATE_PENDING_DIRNAME = "_update_pending"
UPDATE_SUCCESS_FLAG_NAME = "_update_success.flag"
USER_AGENT = app_info.APP_NAME

# Only https is accepted for downloads; tests widen this to reach local files.
ALLOWED_SCHEMES = ("https",)


def _check_scheme(url: str) -> None:
    if urllib.parse.urlparse(url).scheme.lower() not in ALLOWED_SCHEMES:
        raise RuntimeError(t("err_bad_url", url=url))


class _SchemeCheckedRedirects(urllib.request.HTTPRedirectHandler):
    """urlopen follows a redirect to any scheme it knows (http, ftp), so the check of the first address
    would not hold for the rest of the way: every hop gets the same check."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        _check_scheme(newurl)
        return super().redirect_request(req, fp, code, msg, headers, newurl)


_OPENER = urllib.request.build_opener(_SchemeCheckedRedirects)


def _open(url: str, timeout: int):
    _check_scheme(url)
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    return _OPENER.open(req, timeout=timeout)


def fetch_latest_release(url: str = None, timeout: int = 5) -> dict:
    """The GitHub 'latest release' JSON. Raises OSError/ValueError/RuntimeError."""
    with _open(url or app_info.LATEST_API_URL, timeout) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    if not isinstance(data, dict):
        raise ValueError("unexpected response")
    return data


def resolve_release_asset(release_json: dict, asset_name: str):
    """browser_download_url of the asset with exactly this name, or None. No substring matching."""
    for asset in release_json.get("assets", []):
        if asset.get("name") == asset_name:
            return asset.get("browser_download_url")
    return None


def write_success_flag(base_dir: Path) -> None:
    """Best-effort marker for the helper; a write error must never block app start."""
    try:
        (base_dir / UPDATE_SUCCESS_FLAG_NAME).touch()
    except OSError:
        pass


def _download(url: str, dest: Path) -> None:
    with _open(url, 30) as resp, open(dest, "wb") as f:
        shutil.copyfileobj(resp, f)


def _sha256_of(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def _payload_root(pending_dir: Path) -> Path:
    """The release ZIP has one top folder (StatTracker/); the payload is inside it.
    A flat ZIP works too."""
    children = [p for p in pending_dir.iterdir()]
    if len(children) == 1 and children[0].is_dir() and children[0].name not in app_info.PROGRAM_ITEMS:
        return children[0]
    return pending_dir


def prepare_update(base_dir: Path, zip_url: str, checksum_url) -> Path:
    """Downloads and verifies the release ZIP and extracts it to <base>/_update_pending/.
    Returns the payload folder (the one containing StatTracker.exe).
    Raises RuntimeError (translated) on any problem; the running install is never touched."""
    pending_dir = Path(base_dir) / UPDATE_PENDING_DIRNAME
    if pending_dir.exists():
        shutil.rmtree(pending_dir)  # leftover of an aborted attempt
    pending_dir.mkdir()

    def fail(message):
        shutil.rmtree(pending_dir, ignore_errors=True)
        raise RuntimeError(message)

    if not checksum_url:
        fail(t("err_no_checksum"))

    zip_path = pending_dir / "update.zip"
    try:
        _download(zip_url, zip_path)
        with _open(checksum_url, 10) as resp:
            expected = resp.read().decode("utf-8", "replace").split()[0].lower()
    except (OSError, IndexError) as exc:
        fail(t("err_download", error=exc))
    except RuntimeError as exc:
        fail(str(exc))

    actual = _sha256_of(zip_path).lower()
    if actual != expected:
        fail(t("err_checksum", expected=expected, actual=actual))

    try:
        with zipfile.ZipFile(zip_path) as zf:
            zf.extractall(pending_dir)
    except zipfile.BadZipFile as exc:
        fail(t("err_bad_zip", error=exc))
    zip_path.unlink()

    payload = _payload_root(pending_dir)
    missing = [name for name in app_info.PROGRAM_ITEMS if not (payload / name).exists()]
    if missing:
        fail(t("err_payload_incomplete", missing=", ".join(missing)))
    return payload


# ------------------------------------------------------------------ addon (R2b)
ADDON_PENDING_DIRNAME = "_addon_pending"
ADDON_FOLDER = "StatTracker"        # the one top folder of the ZIP (wow_install.ADDON_NAME; core may not import it, a test keeps the two equal)
ADDON_MAX_FILES = 50                # files in the archive (folder entries do not count)
ADDON_MAX_BYTES = 2 * 1024 * 1024   # the ZIP, and everything it unpacks to; counted on the bytes really read, never on a size the archive claims
ADDON_CHECKSUM_MAX_BYTES = 4096     # the .sha256 file is one line
ADDON_SUFFIXES = (".lua", ".xml", ".toc", ".txt", ".md", ".tga", ".blp")   # what an addon folder may hold; a .dll, .exe or .ps1 is refused
_DEVICE_NAMES = {"con", "prn", "aux", "nul", *(f"com{i}" for i in range(1, 10)), *(f"lpt{i}" for i in range(1, 10)),
                 *(f"com{c}" for c in "¹²³"), *(f"lpt{c}" for c in "¹²³")}   # Windows device names (also with a superscript digit)
_CHUNK = 1 << 16


def _size_text(limit: int) -> str:
    return f"{limit // 1024} KB"


def _entry_parts(raw: str):
    """(parts, is_folder) of an archive entry name, or None when it is not a plain relative path: absolute, '..', a drive or ':', an empty
    part, a NUL byte, a trailing dot or space, a Windows device name. A backslash is a separator on every platform (zipfile only changes it
    on Windows), so the check does not depend on where the program runs."""
    if "\x00" in raw:
        return None
    name = raw.replace("\\", "/")
    if name.startswith("/") or ":" in name:
        return None
    parts = name.split("/")
    is_folder = parts[-1] == ""
    if is_folder:
        parts = parts[:-1]
    if not parts:
        return None
    for part in parts:
        if part in ("", ".", "..") or part != part.rstrip(" .") or part.split(".")[0].strip().casefold() in _DEVICE_NAMES:
            return None
    return parts, is_folder


def toc_file_names(text: str) -> list:
    """The files a .toc names: every line that is not empty and not a '#' line, without a trailing '[directive]', with '/' as separator."""
    names = []
    for line in text.splitlines():
        line = line.strip()
        if line and not line.startswith("#"):
            names.append(re.sub(r"\s*\[[^\]]*\]$", "", line).replace("\\", "/"))
    return names


def _key(parts) -> tuple:
    return tuple(p.casefold() for p in parts)     # NTFS does not tell A.lua from a.lua: one normal form for every comparison


def check_addon_archive(zf: zipfile.ZipFile) -> list:
    """Checks every entry of the addon ZIP before anything is written. Returns the files to extract as [(ZipInfo, parts)] (parts include the
    top folder). Raises RuntimeError (translated): an unsafe entry (path, link, encrypted, a file type an addon does not need, a name twice
    in any capitalisation), a layout other than one folder StatTracker/ with StatTracker.toc and StatTracker.lua, more than ADDON_MAX_FILES
    files or more than ADDON_MAX_BYTES declared, a file that the .toc names but the archive lacks."""
    members, seen, declared = [], set(), 0
    for info in zf.infolist():
        entry = _entry_parts(info.filename)
        if entry is None or info.flag_bits & 0x1 or stat.S_ISLNK(info.external_attr >> 16):
            raise RuntimeError(t("err_addon_unsafe_entry", name=info.filename))
        parts, is_folder = entry
        if parts[0] != ADDON_FOLDER or (len(parts) == 1 and not is_folder):
            raise RuntimeError(t("err_addon_layout"))
        if is_folder:
            continue
        if _key(parts) in seen or PurePosixPath(*parts).suffix.casefold() not in ADDON_SUFFIXES:
            raise RuntimeError(t("err_addon_unsafe_entry", name=info.filename))
        seen.add(_key(parts))
        if len(members) >= ADDON_MAX_FILES:
            raise RuntimeError(t("err_addon_too_many", limit=ADDON_MAX_FILES))
        declared += info.file_size
        if declared > ADDON_MAX_BYTES:
            raise RuntimeError(t("err_addon_too_big", limit=_size_text(ADDON_MAX_BYTES)))
        members.append((info, parts))
    toc_key, lua_key = _key((ADDON_FOLDER, "StatTracker.toc")), _key((ADDON_FOLDER, "StatTracker.lua"))
    if toc_key not in seen or lua_key not in seen:
        raise RuntimeError(t("err_addon_layout"))
    toc_info = next(info for info, parts in members if _key(parts) == toc_key)
    with zf.open(toc_info) as handle:
        raw = handle.read(ADDON_MAX_BYTES + 1)
    if len(raw) > ADDON_MAX_BYTES:
        raise RuntimeError(t("err_addon_too_big", limit=_size_text(ADDON_MAX_BYTES)))
    for listed in toc_file_names(raw.decode("utf-8-sig", "replace")):
        if _key((ADDON_FOLDER, *listed.split("/"))) not in seen:
            raise RuntimeError(t("err_addon_missing_file", name=listed))
    return members


def _download_capped(url: str, dest: Path, limit: int) -> None:
    """Like _download, but stops with an error as soon as more than `limit` bytes have arrived (the cap sits on the final response, after the redirects)."""
    total = 0
    with _open(url, 30) as resp, open(dest, "wb") as f:
        while True:
            chunk = resp.read(_CHUNK)
            if not chunk:
                break
            total += len(chunk)
            if total > limit:
                raise RuntimeError(t("err_addon_too_big", limit=_size_text(limit)))
            f.write(chunk)


def _extract_members(zf: zipfile.ZipFile, members: list, dest: Path, limit: int) -> None:
    """Extracts the checked members one by one (not extractall): the path of each is built from the checked parts and must stay below `dest`, and
    the bytes really written are counted against `limit`."""
    root = dest.resolve()
    written = 0
    for info, parts in members:
        target = dest.joinpath(*parts)
        if not target.resolve().is_relative_to(root):
            raise RuntimeError(t("err_addon_unsafe_entry", name=info.filename))
        target.parent.mkdir(parents=True, exist_ok=True)
        with zf.open(info) as src, open(target, "wb") as out:
            while True:
                chunk = src.read(_CHUNK)
                if not chunk:
                    break
                written += len(chunk)
                if written > limit:
                    raise RuntimeError(t("err_addon_too_big", limit=_size_text(limit)))
                out.write(chunk)


def prepare_addon(base_dir: Path, zip_url: str, checksum_url) -> Path:
    """Downloads the addon ZIP (at most ADDON_MAX_BYTES), verifies its SHA256 (no checksum file: refused), checks the archive
    (check_addon_archive) and extracts it to <base>/_addon_pending/. Returns the folder <base>/_addon_pending/StatTracker.
    Raises RuntimeError (translated) on ANY problem, exactly one message, and <base>/_addon_pending/ is removed again; the installed addon
    and the program are never touched. Only https, also for every redirect."""
    pending = Path(base_dir) / ADDON_PENDING_DIRNAME

    def fail(message):
        shutil.rmtree(pending, ignore_errors=True)
        raise RuntimeError(message)

    stage = "err_addon_failed"
    try:
        if pending.exists():
            shutil.rmtree(pending)      # leftover of an aborted attempt
        pending.mkdir()
        if not checksum_url:
            raise RuntimeError(t("err_no_checksum"))
        zip_path = pending / "addon.zip"
        stage = "err_download"
        _download_capped(zip_url, zip_path, ADDON_MAX_BYTES)
        with _open(checksum_url, 10) as resp:
            raw = resp.read(ADDON_CHECKSUM_MAX_BYTES + 1)
        if len(raw) > ADDON_CHECKSUM_MAX_BYTES:
            raise RuntimeError(t("err_addon_too_big", limit=_size_text(ADDON_CHECKSUM_MAX_BYTES)))
        words = raw.decode("utf-8", "replace").split()
        if not words:                   # an empty checksum file is no checksum
            raise RuntimeError(t("err_no_checksum"))
        expected = words[0].lower()
        stage = "err_addon_failed"
        actual = _sha256_of(zip_path).lower()
        if actual != expected:
            raise RuntimeError(t("err_checksum", expected=expected, actual=actual))
        with zipfile.ZipFile(zip_path) as zf:
            members = check_addon_archive(zf)
            _extract_members(zf, members, pending, ADDON_MAX_BYTES)
        zip_path.unlink()
    except NotImplementedError as exc:      # a compression method zipfile does not know (it is a RuntimeError, so it must come first)
        fail(t("err_bad_zip", error=exc))
    except RuntimeError as exc:
        fail(str(exc))
    except zipfile.BadZipFile as exc:
        fail(t("err_bad_zip", error=exc))
    except (OSError, IndexError) as exc:
        fail(t(stage, error=exc))
    except Exception as exc:  # zlib.error, EOFError, ValueError ...: still exactly one message
        fail(t("err_addon_failed", error=f"{type(exc).__name__}: {exc}"))
    return pending / ADDON_FOLDER


def clear_addon_pending(base_dir: Path) -> None:
    """Removes <base>/_addon_pending (the unpacked addon, once it is installed or not wanted). Never raises."""
    shutil.rmtree(Path(base_dir) / ADDON_PENDING_DIRNAME, ignore_errors=True)


def launch_helper(base_dir: Path, payload_dir: Path, wait_pids, restart: bool = True) -> subprocess.Popen:
    """Starts the PowerShell helper detached. It is copied to a temp folder first, because
    it replaces files in base_dir while it runs. The caller must exit afterwards."""
    src = paths.resource_dir() / "updater_helper.ps1"
    if not src.is_file():
        raise RuntimeError(t("err_download", error=f"{src} missing"))
    helper = Path(tempfile.mkdtemp(prefix="stattracker_update_")) / src.name
    shutil.copy2(src, helper)
    args = [
        "powershell.exe", "-NoProfile", "-ExecutionPolicy", "Bypass",
        "-File", str(helper),
        "-ExeDir", str(base_dir),
        "-PayloadDir", str(payload_dir),
        "-PendingRoot", str(Path(base_dir) / UPDATE_PENDING_DIRNAME),
        "-Items", ",".join(app_info.PROGRAM_ITEMS),
        "-WaitPids", ",".join(str(p) for p in wait_pids),
        "-GuiExeName", app_info.EXE_NAME,
    ]
    if restart:
        args.append("-RestartGui")
    return subprocess.Popen(
        args, creationflags=getattr(subprocess, "CREATE_NEW_CONSOLE", 0)
        | getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0))
