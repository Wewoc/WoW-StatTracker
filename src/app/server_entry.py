#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Wewoc (github.com/wewoc)
# server_entry.py
# StatTracker - "StatTracker.exe --mcp": the program as a server for another program (ask/server), without a window. Off
# until the player switches it on; the switch and the hiding rules are read at every call. Nothing is written: the settings
# are read without moving a broken file aside, the databases are opened read-only. Needs ask/server, ask_sources, core.

import os
import sys

from app import ask_sources
from ask import server
from core import app_info, config, paths, server_flag

SWITCH = "--mcp"


def current_sources():
    """What a call may look into now, or server.Unavailable with the reason."""
    try:
        cfg = config.read_only()
    except (OSError, ValueError):
        raise server.Unavailable("the settings of StatTracker cannot be read; open StatTracker once")
    if not cfg["ai_server"]:
        raise server.Unavailable("access for other programs is switched off in StatTracker (Chat tab)")
    sources = ask_sources.build(cfg, ask_sources.variant_order(cfg["enabled_variants"]))
    if not sources:
        raise server.Unavailable("StatTracker has no data yet; read the data in StatTracker first")
    return sources


def streams():
    """(input, output) of this process as binary streams. A program built without a console has no sys.stdin/stdout, but
    the pipes the other program handed over are there. Raises OSError without them (started by hand)."""
    if sys.stdin is not None and sys.stdout is not None:
        return sys.stdin.buffer, sys.stdout.buffer
    import ctypes
    import msvcrt
    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel.GetStdHandle.restype = ctypes.c_void_p
    handles = [kernel.GetStdHandle(number) for number in (-10, -11)]          # STD_INPUT_HANDLE, STD_OUTPUT_HANDLE
    if any(handle in (None, ctypes.c_void_p(-1).value) for handle in handles):
        raise OSError("no input and output: this switch is for another program to start StatTracker")
    return (open(msvcrt.open_osfhandle(handles[0], os.O_RDONLY), "rb"),
            open(msvcrt.open_osfhandle(handles[1], 0), "wb"))


def run():
    try:
        reader, writer = streams()
    except OSError:
        return 2
    sys.stdout = sys.stderr                         # a stray print must not end up between the messages
    flag = server_flag.hold(paths.base_dir())
    try:
        server.serve(reader, writer, current_sources, app_info.APP_VERSION)
    finally:
        server_flag.release(flag)
    return 0
