#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Wewoc (github.com/wewoc)
# server.py
# StatTracker - the tools for other programs: the Model Context Protocol over the input and output of this process (stdio),
# one JSON-RPC message per line. No port, no network, no window. Only what a tool server needs: initialize, ping,
# tools/list, tools/call. The databases are asked for anew at every call, so a switch or a hiding rule counts at once.
# Needs catalog and loop.

import json
import sys
import traceback

from ask import catalog
from ask import loop

PROTOCOL_VERSIONS = ("2024-11-05", "2025-03-26", "2025-06-18", "2025-11-25")      # for tools the messages are the same
PARSE_ERROR, INVALID_REQUEST, NO_METHOD, BAD_PARAMS = -32700, -32600, -32601, -32602


class Unavailable(Exception):
    """No answer can be given now; the text says why and goes to the other program."""


def _result(ident, result):
    return {"jsonrpc": "2.0", "id": ident, "result": result}


def _error(ident, code, text):
    return {"jsonrpc": "2.0", "id": ident, "error": {"code": code, "message": text}}


def tool_list():
    return [{"name": spec["function"]["name"], "description": spec["function"]["description"],
             "inputSchema": spec["function"]["parameters"], "annotations": {"readOnlyHint": True}}
            for spec in loop.tool_specs()]


def call_tool(sources, name, arguments):
    """One tools/call as the protocol wants it back; `sources` is a function giving access.Source (or raising Unavailable)."""
    try:
        answer = catalog.call(sources(), name, arguments)
    except Unavailable as exc:
        answer = {"error": str(exc)}
    except Exception as exc:                                # the server stays up, the reason goes to the log of the client
        if sys.stderr is not None:
            traceback.print_exc(file=sys.stderr)
        answer = {"error": f"StatTracker could not answer ({type(exc).__name__})"}
    return {"content": [{"type": "text", "text": json.dumps(answer, ensure_ascii=False)}], "isError": "error" in answer}


def handle(message, sources, version):
    """The reply to one message, or None where the protocol wants none (notifications, replies)."""
    if not isinstance(message, dict):
        return _error(None, INVALID_REQUEST, "not a request")
    method, ident = message.get("method"), message.get("id")
    if ident is None or method is None:
        return None
    params = message.get("params")
    params = params if isinstance(params, dict) else {}
    if method == "initialize":
        wanted = params.get("protocolVersion")
        return _result(ident, {"protocolVersion": wanted if wanted in PROTOCOL_VERSIONS else PROTOCOL_VERSIONS[-1],
                               "capabilities": {"tools": {}}, "serverInfo": {"name": "stattracker", "version": version}})
    if method == "ping":
        return _result(ident, {})
    if method == "tools/list":
        return _result(ident, {"tools": tool_list()})
    if method == "tools/call":
        name = params.get("name")
        if not isinstance(name, str):
            return _error(ident, BAD_PARAMS, "the name of a tool is missing")
        return _result(ident, call_tool(sources, name, params.get("arguments")))
    return _error(ident, NO_METHOD, "unknown method")


def serve(reader, writer, sources, version):
    """Answers until the input ends (the other program closed it). `reader` and `writer` are binary."""
    while line := reader.readline():
        if not line.strip():
            continue
        try:
            message = json.loads(line.decode("utf-8"))
        except (ValueError, RecursionError):
            reply = _error(None, PARSE_ERROR, "not JSON")
        else:
            reply = handle(message, sources, version)
        if reply is not None:
            try:
                writer.write(json.dumps(reply, ensure_ascii=False).encode("utf-8", "replace") + b"\n")
                writer.flush()
            except OSError:                                 # the other program is gone
                return
