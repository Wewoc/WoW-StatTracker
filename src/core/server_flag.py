#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Wewoc (github.com/wewoc)
# server_flag.py
# StatTracker - "a server for other programs is running from this folder" (app/server_entry), so that an update is not
# started under it. A named Windows mutex: it exists as long as one server process holds it and vanishes with the last one,
# also after a crash. Nothing is written to disk. Elsewhere than on Windows no server is ever seen. Stdlib only.

import ctypes
import hashlib
import sys

SYNCHRONIZE = 0x00100000


def _name(base_dir) -> str:
    folder = str(base_dir).lower().encode("utf-8")
    return "Local\\StatTracker-server-" + hashlib.sha256(folder).hexdigest()[:24]


def _kernel():
    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel.CreateMutexW.restype = kernel.OpenMutexW.restype = ctypes.c_void_p
    kernel.CreateMutexW.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_wchar_p]
    kernel.OpenMutexW.argtypes = [ctypes.c_uint32, ctypes.c_int, ctypes.c_wchar_p]
    kernel.CloseHandle.argtypes = [ctypes.c_void_p]
    return kernel


def hold(base_dir):
    """Marks this process as a server of the folder. Returns the handle (None where there is none); keep it, or close it
    with release()."""
    if sys.platform != "win32":
        return None
    return _kernel().CreateMutexW(None, False, _name(base_dir))


def release(handle) -> None:
    if handle:
        _kernel().CloseHandle(handle)


def running(base_dir) -> bool:
    """Is a server of this folder running (in this Windows session)?"""
    if sys.platform != "win32":
        return False
    kernel = _kernel()
    handle = kernel.OpenMutexW(SYNCHRONIZE, False, _name(base_dir))
    if not handle:
        return False
    kernel.CloseHandle(handle)
    return True
