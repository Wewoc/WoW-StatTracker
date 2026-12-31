# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Wewoc (github.com/wewoc)
# The server for other programs ("StatTracker.exe --mcp"): the protocol, the switch, what never leaves, that nothing is
# written, the flag an update looks at, and the window parts (switch in the Chat tab, no update under a running server).

import io
import json
import os
import sys

import pytest

import start
from app import dialogs, server_entry
from ask import server
from core import config, paths, server_flag, updater
from game import wow_install
from test_ask import EVERY_CALL, NEVER_SHOWN, make_database
from test_main_window import env, window  # noqa: F401  (fixtures)

HIDDEN = {"char_rules": {"_retail_": [{"type": "char", "value": "Secret-Realm", "for": ["page"]}]},
          "char_blacklist": {"_retail_": ["Gone-Realm"]}}


def settings(**changes):
    cfg = config.defaults()
    cfg.update(HIDDEN, **changes)
    config.save(cfg)


def talk(*messages, sources=server_entry.current_sources):
    lines = [m if isinstance(m, bytes) else json.dumps(m).encode() for m in messages]
    writer = io.BytesIO()
    server.serve(io.BytesIO(b"\n".join(lines) + b"\n"), writer, sources, "9.9.9")
    return [json.loads(line) for line in writer.getvalue().splitlines()]


def request(ident, method, **params):
    return {"jsonrpc": "2.0", "id": ident, "method": method, "params": params}


def call(name, arguments=None):
    (reply,) = talk(request(1, "tools/call", name=name, arguments=arguments or {}))
    result = reply["result"]
    return result["isError"], result["content"][0]["text"]


@pytest.fixture
def filled(instance):
    paths.data_dir().mkdir()
    make_database(wow_install.out_files("_retail_")[0])
    settings(ai_server=True)
    return instance


def test_the_protocol():
    replies = talk(request(1, "initialize", protocolVersion="2025-03-26"), {"jsonrpc": "2.0", "method": "notifications/initialized"},
                   request(2, "ping"), request(3, "tools/list"), request(4, "resources/list"), b"not json", b"[1]", b"",
                   request(5, "initialize", protocolVersion="1999-01-01"), request(6, "tools/call"))
    assert [r["id"] for r in replies] == [1, 2, 3, 4, None, None, 5, 6]
    assert replies[0]["result"] == {"protocolVersion": "2025-03-26", "capabilities": {"tools": {}},
                                    "serverInfo": {"name": "stattracker", "version": "9.9.9"}}
    assert replies[1]["result"] == {}
    tools = replies[2]["result"]["tools"]
    assert [t["name"] for t in tools][0] == "list_characters" and len(tools) == 6
    assert all(t["annotations"] == {"readOnlyHint": True} and t["inputSchema"]["type"] == "object" for t in tools)
    assert [r["error"]["code"] for r in (replies[3], replies[4], replies[5], replies[7])] == [-32601, -32700, -32600, -32602]
    assert replies[6]["result"]["protocolVersion"] == server.PROTOCOL_VERSIONS[-1]


@pytest.mark.parametrize("name, arguments", EVERY_CALL)
def test_hidden_and_deleted_characters_never_leave(filled, name, arguments):
    _failed, text = call(name, arguments)
    assert [word for word in NEVER_SHOWN if word in text] == []


def test_switched_off_nothing_comes_out_and_the_switch_counts_at_every_call(filled):
    failed, text = call("list_characters")
    assert not failed and "Catless" in text
    settings(ai_server=False)
    failed, text = call("list_characters")
    assert failed and "switched off" in text and "Catless" not in text
    assert config.defaults()["ai_server"] is False and config._sanitize({"ai_server": "yes"})["ai_server"] is False


def test_a_new_hiding_rule_counts_at_the_next_call(filled):
    assert "Dogmar" in call("list_characters")[1]
    settings(ai_server=True, char_rules={"_retail_": [{"type": "char", "value": "Dogmar-Realm", "for": ["page"]}]})
    assert "Dogmar" not in call("list_characters")[1]


def test_a_game_version_that_is_off_is_not_seen(filled):
    settings(ai_server=True, enabled_variants=["_forever_"])
    failed, text = call("list_characters")
    assert failed and "no data yet" in text


def test_broken_settings_are_refused_and_left_alone(filled):
    config.config_path().write_text("{broken", encoding="utf-8")
    failed, text = call("list_characters")
    assert failed and "cannot be read" in text
    assert config.config_path().read_text(encoding="utf-8") == "{broken"
    assert not config.config_path().with_name("config.json.broken").exists()


def test_without_any_data_nothing_is_created(instance):
    failed, _text = call("list_characters")
    assert failed and not paths.data_dir().exists()


def test_answering_changes_no_file(filled):
    def state():
        return {p: (p.stat().st_size, p.stat().st_mtime_ns) for p in filled.rglob("*") if p.is_file()}
    before = state()
    for name, arguments in EVERY_CALL:
        call(name, arguments)
    assert state() == before


def test_an_unexpected_failure_leaves_the_server_up():
    def broken():
        raise KeyError("x")
    first, second = talk(request(1, "tools/call", name="list_characters"), request(2, "ping"), sources=broken)
    assert first["result"]["isError"] and "KeyError" in first["result"]["content"][0]["text"]
    assert second["result"] == {}


def test_the_switch_of_the_exe_makes_no_window(monkeypatch):
    monkeypatch.setattr(sys, "argv", ["StatTracker.exe", "--mcp"])
    monkeypatch.setattr(server_entry, "run", lambda: 7)
    assert start.main() == 7


@pytest.mark.skipif(sys.platform != "win32", reason="a Windows mutex")
def test_the_flag_of_a_running_server(tmp_path):
    other = tmp_path / "other"
    assert not server_flag.running(tmp_path)
    first, second = server_flag.hold(tmp_path), server_flag.hold(tmp_path)
    assert server_flag.running(tmp_path) and not server_flag.running(other)
    server_flag.release(first)
    assert server_flag.running(tmp_path)                # a second server still holds it
    server_flag.release(second)
    assert not server_flag.running(tmp_path)


def test_no_update_is_applied_under_a_running_server(window, monkeypatch):
    shown, launched = [], []
    monkeypatch.setattr(dialogs, "error", lambda parent, text: shown.append(text))
    monkeypatch.setattr(updater, "launch_helper", lambda *a, **k: launched.append(a))
    monkeypatch.setattr(server_flag, "running", lambda base: True)
    window._update_open = True
    window._apply_update("payload")
    assert launched == [] and window._update_open is False and "AI program" in shown[0]


def test_saving_the_settings_waits_for_a_reader(instance, monkeypatch):
    real, tries = os.replace, []

    def busy(source, target):
        tries.append(target)
        if len(tries) < 3:
            raise PermissionError("open elsewhere")
        real(source, target)
    monkeypatch.setattr(os, "replace", busy)
    config.save(config.defaults())
    assert len(tries) == 3 and config.config_path().is_file()


def test_the_switch_in_the_chat_tab(window, qapp):
    tab = window.chat
    window.cfg["ai_server"] = False
    tab.chk_server.setChecked(False)
    assert tab.box_server.isHidden()
    tab.chk_server.setChecked(True)
    assert config.load()[0]["ai_server"] is True and not tab.box_server.isHidden()
    entry = json.loads(tab.ed_server.toPlainText())["mcpServers"]["stattracker"]
    assert entry["args"][-1] == "--mcp" and entry["command"] == sys.executable
    tab.btn_copy.click()
    assert "mcpServers" in qapp.clipboard().text()
    tab.chk_server.setChecked(False)
    assert config.load()[0]["ai_server"] is False and tab.box_server.isHidden()
