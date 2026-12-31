# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Wewoc (github.com/wewoc)
# Runs the REAL updater_helper.ps1 against temporary folders. The point of these
# tests: the swap replaces the program items and never touches data/.

import os
import shutil
import subprocess
import time
from pathlib import Path

import pytest

HELPER = Path(__file__).resolve().parent.parent / "src" / "updater_helper.ps1"
POWERSHELL = shutil.which("powershell") or shutil.which("pwsh")

ITEMS = ["StatTracker.exe", "_internal", "addon", "info", "LICENSE"]


def test_helper_is_plain_ascii():
    HELPER.read_bytes().decode("ascii")      # raises UnicodeDecodeError on any non-ASCII byte


pytestmark_ps = pytest.mark.skipif(POWERSHELL is None, reason="PowerShell not available")


def write_tree(root: Path, content: str, items=ITEMS):
    root.mkdir(parents=True, exist_ok=True)
    for item in items:
        p = root / item
        if item in ("_internal", "addon", "info"):
            p.mkdir(exist_ok=True)
            (p / "file.txt").write_text(content, encoding="utf-8")
        else:
            p.write_text(content, encoding="utf-8")


def helper_command(exe_dir, payload, items, extra=()):
    return [POWERSHELL, "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass", "-File", str(HELPER),
            "-ExeDir", str(exe_dir), "-PayloadDir", str(payload),
            "-PendingRoot", str(exe_dir / "_update_pending"), "-Items", ",".join(items), *extra]


def run_helper(exe_dir, payload, items, extra=(), timeout=120):
    return subprocess.run(helper_command(exe_dir, payload, items, extra), capture_output=True, text=True,
                          encoding="utf-8", errors="replace", timeout=timeout, stdin=subprocess.DEVNULL)


@pytest.fixture
def instance_dirs(tmp_path):
    exe_dir = tmp_path / "app with space"
    write_tree(exe_dir, "old")
    (exe_dir / "data").mkdir()
    (exe_dir / "data" / "wow_stats.db").write_text("history", encoding="utf-8")
    (exe_dir / "data" / "config.json").write_text("{}", encoding="utf-8")
    payload = exe_dir / "_update_pending" / "StatTracker"
    write_tree(payload, "new")
    return exe_dir, payload


@pytestmark_ps
def test_swap_replaces_program_items_and_keeps_data(instance_dirs):
    exe_dir, payload = instance_dirs
    res = run_helper(exe_dir, payload, ITEMS)
    assert res.returncode == 0, res.stdout + res.stderr
    for item in ITEMS:
        p = exe_dir / item
        text = (p / "file.txt" if p.is_dir() else p).read_text(encoding="utf-8")
        assert text == "new", item
    assert (exe_dir / "data" / "wow_stats.db").read_text(encoding="utf-8") == "history"
    assert (exe_dir / "data" / "config.json").is_file()
    # the old version is kept as a rollback net; leftovers are cleaned up
    assert (exe_dir / "_update_backup" / "StatTracker.exe").read_text(encoding="utf-8") == "old"
    assert not (exe_dir / "_update_pending").exists()
    assert not (exe_dir / "_update_helper.lock").exists()


@pytestmark_ps
def test_incomplete_payload_changes_nothing(instance_dirs):
    exe_dir, payload = instance_dirs
    (payload / "LICENSE").unlink()
    res = run_helper(exe_dir, payload, ITEMS)
    assert res.returncode != 0
    assert "incomplete" in (res.stdout + res.stderr)
    for item in ITEMS:
        p = exe_dir / item
        assert (p / "file.txt" if p.is_dir() else p).read_text(encoding="utf-8") == "old", item
    assert (exe_dir / "data" / "wow_stats.db").read_text(encoding="utf-8") == "history"
    assert not (exe_dir / "_update_helper.lock").exists()


@pytestmark_ps
@pytest.mark.parametrize("held", ["_internal/file.txt", "addon/file.txt", "LICENSE"])
def test_a_file_held_open_during_the_backup_leaves_the_installation_complete(instance_dirs, held):
    """The backup stops at the held item. The rollback must not remove what was never backed up, and the
    held folder must not end up split between the installation and _update_backup."""
    exe_dir, payload = instance_dirs
    for folder in ("_internal", "addon", "info"):
        for name in ("a_first.txt", "z_last.txt"):     # one file before and one after the held one
            (exe_dir / folder / name).write_text("old", encoding="utf-8")

    def program_files():
        return {p.relative_to(exe_dir).as_posix(): p.read_text(encoding="utf-8")
                for item in ITEMS for p in [exe_dir / item, *(exe_dir / item).rglob("*")] if p.is_file()}

    before = program_files()
    with open(exe_dir / held, "rb"):
        res = run_helper(exe_dir, payload, ITEMS)
    text = res.stdout + res.stderr
    assert res.returncode != 0
    assert program_files() == before, text
    assert "Previous version restored" in text and "ROLLBACK FAILED" not in text
    assert (exe_dir / "data" / "wow_stats.db").read_text(encoding="utf-8") == "history"
    assert not (exe_dir / "_update_helper.lock").exists()


@pytestmark_ps
def test_wait_pids_that_are_already_gone_do_not_block(instance_dirs):
    exe_dir, payload = instance_dirs
    res = run_helper(exe_dir, payload, ITEMS, extra=["-WaitPids", "999999"])
    assert res.returncode == 0, res.stdout + res.stderr


FAKE_OK = '@echo off\r\ntype nul > "%~dp0_update_success.flag"\r\n'
FAKE_BROKEN = "@echo off\r\nexit /b 3\r\n"


def write_gui_tree(root: Path, gui_text: str, lib_text: str):
    root.mkdir(parents=True, exist_ok=True)
    (root / "fake.bat").write_bytes(gui_text.encode("ascii"))     # bytes: no newline translation
    (root / "_internal").mkdir(exist_ok=True)
    (root / "_internal" / "file.txt").write_text(lib_text, encoding="utf-8")


@pytestmark_ps
def test_restart_with_handshake_succeeds(tmp_path):
    exe_dir = tmp_path / "app"
    write_gui_tree(exe_dir, FAKE_BROKEN, "old")
    (exe_dir / "data").mkdir()
    (exe_dir / "data" / "wow_stats.db").write_text("history", encoding="utf-8")
    payload = exe_dir / "_update_pending" / "StatTracker"
    write_gui_tree(payload, FAKE_OK, "new")

    res = run_helper(exe_dir, payload, ["fake.bat", "_internal"],
                     extra=["-RestartGui", "-GuiExeName", "fake.bat", "-HideGuiWindow",
                            "-SuccessTimeoutSeconds", "20", "-MaxLaunchAttempts", "2"])
    assert res.returncode == 0, res.stdout + res.stderr
    assert (exe_dir / "_internal" / "file.txt").read_text(encoding="utf-8") == "new"
    assert not (exe_dir / "_update_success.flag").exists()      # consumed by the helper
    assert (exe_dir / "data" / "wow_stats.db").read_text(encoding="utf-8") == "history"


@pytestmark_ps
@pytest.mark.parametrize("folder", ["WoW [Retail]", "O'Brien", "Grüße [1]"])
def test_swap_and_restart_work_in_a_folder_with_brackets_quotes_and_umlauts(tmp_path, folder):
    """Square brackets are wildcards for -Path; every path of the helper must be taken literally."""
    exe_dir = tmp_path / folder
    write_gui_tree(exe_dir, FAKE_BROKEN, "old")
    payload = exe_dir / "_update_pending" / "StatTracker"
    write_gui_tree(payload, FAKE_OK, "new")

    res = run_helper(exe_dir, payload, ["fake.bat", "_internal"],
                     extra=["-RestartGui", "-GuiExeName", "fake.bat", "-HideGuiWindow",
                            "-SuccessTimeoutSeconds", "20", "-MaxLaunchAttempts", "2"])
    assert res.returncode == 0, res.stdout + res.stderr
    assert (exe_dir / "_internal" / "file.txt").read_text(encoding="utf-8") == "new"
    assert (exe_dir / "_update_backup" / "_internal" / "file.txt").read_text(encoding="utf-8") == "old"
    assert not (exe_dir / "_update_pending").exists()
    assert not (exe_dir / "_update_helper.lock").exists()


@pytestmark_ps
def test_a_stale_lock_of_an_unrelated_process_does_not_block_the_update(instance_dirs):
    """The lock holds a PID; a dead helper's PID can be taken over by any program."""
    exe_dir, payload = instance_dirs
    (exe_dir / "_update_helper.lock").write_text(str(os.getpid()), encoding="ascii")    # alive, but not a helper
    res = run_helper(exe_dir, payload, ITEMS)
    assert res.returncode == 0, res.stdout + res.stderr
    assert (exe_dir / "LICENSE").read_text(encoding="utf-8") == "new"


@pytestmark_ps
def test_a_lock_held_by_a_running_helper_blocks_the_update(instance_dirs):
    exe_dir, payload = instance_dirs
    other = subprocess.Popen([POWERSHELL, "-NoProfile", "-Command", "Start-Sleep -Seconds 60"],
                             stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        (exe_dir / "_update_helper.lock").write_text(str(other.pid), encoding="ascii")
        res = run_helper(exe_dir, payload, ITEMS)
    finally:
        other.kill()
    assert res.returncode != 0
    assert "already in progress" in (res.stdout + res.stderr)
    assert (exe_dir / "LICENSE").read_text(encoding="utf-8") == "old"


FAKE_SLOW_BROKEN = "@echo off\r\nping -n 30 127.0.0.1 >nul\r\nexit /b 3\r\n"


@pytestmark_ps
def test_a_rollback_that_cannot_remove_the_new_files_says_so_and_does_not_nest_the_old_ones(tmp_path):
    """A new file held open by another program stops the removal of the new folder. Moving the old folder
    onto the remaining one would bury it inside (_internal/_internal) and still report a restore."""
    exe_dir = tmp_path / "app"
    write_gui_tree(exe_dir, FAKE_OK, "old")
    payload = exe_dir / "_update_pending" / "StatTracker"
    write_gui_tree(payload, FAKE_SLOW_BROKEN, "new")           # the new gui hangs without a flag
    cmd = helper_command(exe_dir, payload, ["fake.bat", "_internal"],
                         extra=["-RestartGui", "-GuiExeName", "fake.bat", "-HideGuiWindow",
                                "-SuccessTimeoutSeconds", "4", "-MaxLaunchAttempts", "1"])
    helper = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, stdin=subprocess.DEVNULL,
                              text=True, encoding="utf-8", errors="replace")
    held = None
    try:
        target = exe_dir / "_internal" / "file.txt"
        deadline = time.time() + 30
        while held is None and time.time() < deadline:
            try:
                if target.read_text(encoding="utf-8") == "new":
                    held = open(target, "rb")                  # blocks deleting the file and its folder
            except OSError:
                pass
            time.sleep(0.05)
        assert held is not None, "the swap never happened"
        out, err = helper.communicate(timeout=120)
    finally:
        if held:
            held.close()
        if helper.poll() is None:
            helper.kill()
    text = out + err
    assert helper.returncode != 0
    assert "Rollback incomplete" in text and "_internal" in text
    assert not (exe_dir / "_internal" / "_internal").exists()
    assert (exe_dir / "_update_backup" / "_internal" / "file.txt").read_text(encoding="utf-8") == "old"


@pytestmark_ps
def test_new_version_that_never_starts_is_rolled_back(tmp_path):
    exe_dir = tmp_path / "app"
    write_gui_tree(exe_dir, FAKE_OK, "old")           # the OLD gui would signal success
    (exe_dir / "data").mkdir()
    (exe_dir / "data" / "wow_stats.db").write_text("history", encoding="utf-8")
    payload = exe_dir / "_update_pending" / "StatTracker"
    write_gui_tree(payload, FAKE_BROKEN, "new")       # the NEW gui exits without a flag

    res = run_helper(exe_dir, payload, ["fake.bat", "_internal"],
                     extra=["-RestartGui", "-GuiExeName", "fake.bat", "-HideGuiWindow",
                            "-SuccessTimeoutSeconds", "3", "-MaxLaunchAttempts", "2"])
    assert res.returncode != 0
    assert "rolled back" in (res.stdout + res.stderr)
    assert (exe_dir / "_internal" / "file.txt").read_text(encoding="utf-8") == "old"
    assert (exe_dir / "fake.bat").read_bytes() == FAKE_OK.encode("ascii")
    assert (exe_dir / "data" / "wow_stats.db").read_text(encoding="utf-8") == "history"
