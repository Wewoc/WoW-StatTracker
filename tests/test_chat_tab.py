# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Wewoc (github.com/wewoc)
# The Chat tab in the real window (shared with test_main_window): off means no request, what it offers, one question through
# to the answer. The model server is replaced; core/local_llm has its own tests.

import threading
import time

import pytest

from app import chat_tab, main_window
from ask import loop
from core import config, local_llm
from game import wow_install
from test_ask import make_database
from test_main_window import env, window  # noqa: F401  (fixtures)

LISTED = {"ollama": [{"name": "small:4b", "remote": False}, {"name": "big:cloud", "remote": True}],
          "magnitude": [{"name": "hf:a/b/Big-35B-00001-of-00002.gguf", "remote": False}]}


def wait(qapp, ready):
    end = time.time() + 10
    while not ready():
        assert time.time() < end, "timed out"
        qapp.processEvents()
        time.sleep(0.01)


@pytest.fixture
def asked(monkeypatch):
    """Every request to a model server goes here instead; asked.listed/asked.questions record them."""
    class Asked:
        listed, questions, servers = [], [], dict(LISTED)

        def client(self, provider, model, port=None):
            return (provider, model, port)

    record = Asked()
    record.listed, record.questions, record.servers = [], [], dict(LISTED)

    def list_models(provider, port=None):
        record.listed.append(provider)
        if provider not in record.servers:
            raise local_llm.LLMError("unreachable")
        return record.servers[provider]
    monkeypatch.setattr(local_llm, "list_models", list_models)
    monkeypatch.setattr(local_llm, "Client", record.client)
    return record


@pytest.fixture
def chat(window, asked, monkeypatch, tmp_path):
    window.cfg.update(ai_chat=False, ai_server=False, ai_model={}, ai_scope="", ai_ports={})
    tab = window.chat
    tab._models, tab._missing, tab._listed = [], [], False
    tab.chk_on.blockSignals(True)
    tab.chk_on.setChecked(False)
    tab.chk_on.blockSignals(False)
    tab.ed_question.clear()
    tab.ed_answer.clear()
    tab.lbl_calls.setText("")
    tab.lbl_state.setText("")
    tab._fill_models()
    databases = tmp_path                                 # its own files: the window reads the ones of its instance in threads
    monkeypatch.setattr(wow_install, "out_files", lambda variant: (databases / f"{variant}.db", databases / f"{variant}.html"))
    make_database(databases / "_retail_.db")
    yield tab
    tab.cancel()
    window.tabs.setCurrentIndex(main_window.TAB_SETTINGS)


def entries(tab):
    model = tab.cmb_model.model()
    return [(tab.cmb_model.itemText(i), model.item(i).isEnabled()) for i in range(tab.cmb_model.count())]


def switch_on(window, qapp, tab):
    window.tabs.setCurrentIndex(main_window.TAB_CHAT)
    tab.chk_on.setChecked(True)
    wait(qapp, lambda: tab._models or tab._missing)


def test_switched_off_nothing_is_sent_and_nothing_can_be_asked(window, qapp, asked, chat):
    window.tabs.setCurrentIndex(main_window.TAB_CHAT)
    chat.ed_question.setPlainText("How many?")
    chat.ask()
    chat.refresh_models()
    qapp.processEvents()
    assert asked.listed == [] and asked.questions == []
    assert not chat.btn_ask.isEnabled() and not chat.ed_question.isEnabled() and not chat.cmb_model.isEnabled()
    assert config.defaults()["ai_chat"] is False


def test_what_is_offered(window, qapp, asked, chat):
    switch_on(window, qapp, chat)
    assert config.load()[0]["ai_chat"] is True
    assert entries(chat) == [("Ollama · small:4b", True), ("Ollama · big:cloud", False), ("Magnitude · Big-35B", True)]
    assert chat.cmb_model.currentText() == "Ollama · small:4b"
    assert [chat.cmb_scope.itemText(i) for i in range(chat.cmb_scope.count())] == ["Retail"]
    assert "1 December 2026" in chat.lbl_warning.text()


def test_a_server_that_does_not_answer_is_shown_dimmed(window, qapp, asked, chat):
    del asked.servers["ollama"]
    switch_on(window, qapp, chat)
    assert ("Ollama · not reachable", False) in entries(chat)
    assert chat.cmb_model.currentText() == "Magnitude · Big-35B"


def test_the_chosen_model_and_version_are_kept(window, qapp, asked, chat):
    window.cfg["enabled_variants"] = ["_retail_", "_forever_"]
    switch_on(window, qapp, chat)
    chat.cmb_model.setCurrentIndex(2)
    chat.cmb_model.activated.emit(2)
    both = chat.cmb_scope.findData("both")
    chat.cmb_scope.setCurrentIndex(both)
    chat.cmb_scope.activated.emit(both)
    cfg = config.load()[0]
    assert cfg["ai_model"] == {"provider": "magnitude", "name": "hf:a/b/Big-35B-00001-of-00002.gguf"} and cfg["ai_scope"] == "both"


def test_a_question_and_its_answer(window, qapp, asked, chat, monkeypatch):
    seen = {}

    def run(client, sources, question, cancelled):
        seen.update(client=client, sources=sources, question=question)
        return {"text": "<b>two</b>", "stopped": None, "calls": [{"tool": "list_characters", "arguments": {"version": "Retail"}, "error": None},
                                                              {"tool": "sessions", "arguments": {}, "error": "x"}]}
    monkeypatch.setattr(loop, "run", run)
    window.cfg["char_rules"] = {"_retail_": [{"type": "char", "value": "Secret-Realm"}]}
    window.cfg["char_blacklist"] = {"_retail_": ["Gone-Realm"]}
    window.cfg["ai_ports"] = {"ollama": 1234}
    switch_on(window, qapp, chat)
    chat.ed_question.setPlainText("  How many?  ")
    assert chat.btn_ask.isEnabled()
    chat.ask()
    wait(qapp, lambda: not chat._asking)
    assert chat.ed_answer.toPlainText() == "<b>two</b>"
    assert chat.lbl_calls.text() == "list_characters(version=Retail)\nsessions() – no result"
    assert seen["client"] == ("ollama", "small:4b", 1234) and seen["question"] == "How many?"
    source, = seen["sources"]
    assert source.version == "Retail" and source.blacklist == ("Gone-Realm",) and source.rules[0]["value"] == "Secret-Realm"
    assert chat.btn_ask.isEnabled() and not chat.btn_cancel.isEnabled()


def test_an_error_is_said_and_frees_the_buttons(window, qapp, asked, chat, monkeypatch):
    def run(*args, **kwargs):
        raise local_llm.LLMError("unreachable", "refused")
    monkeypatch.setattr(loop, "run", run)
    switch_on(window, qapp, chat)
    chat.ed_question.setPlainText("q")
    chat.ask()
    wait(qapp, lambda: not chat._asking)
    assert chat.lbl_state.text() == "Ollama cannot be reached. Is it running?" and chat.btn_ask.isEnabled()


def test_a_cancelled_answer_is_dropped(window, qapp, asked, chat, monkeypatch):
    release, done = threading.Event(), threading.Event()

    def run(client, sources, question, cancelled):
        release.wait(5)
        done.set()
        return {"text": "late", "stopped": None, "calls": []}
    monkeypatch.setattr(loop, "run", run)
    switch_on(window, qapp, chat)
    chat.ed_question.setPlainText("q")
    chat.ask()
    assert chat.btn_cancel.isEnabled() and not chat.btn_ask.isEnabled()
    chat.cancel()
    release.set()
    assert done.wait(5)
    for _ in range(20):
        qapp.processEvents()
        time.sleep(0.01)
    assert chat.ed_answer.toPlainText() == "" and chat.lbl_state.text() == "Cancelled." and chat.btn_ask.isEnabled()


def test_no_question_while_the_window_reads_data(window, qapp, asked, chat):
    switch_on(window, qapp, chat)
    chat.ed_question.setPlainText("q")
    window.set_busy(True, "reading")
    assert not chat.btn_ask.isEnabled()
    window.set_busy(False)
    assert chat.btn_ask.isEnabled()


def test_every_error_of_the_client_has_its_text():
    from core import i18n
    for key in [*chat_tab.ERRORS.values(), *chat_tab.STOPPED.values()]:
        assert not i18n.raw(key).startswith("[")


@pytest.mark.parametrize("raw, expected", [
    ({"ai_chat": "yes", "ai_model": {"provider": "cloud", "name": "x"}, "ai_scope": "all", "ai_ports": {"ollama": "1", "other": 5}},
     (False, {}, "", {})),
    ({"ai_chat": True, "ai_model": {"provider": "ollama", "name": "m", "x": 1}, "ai_scope": "_forever_", "ai_ports": {"magnitude": 10200, "ollama": 0}},
     (True, {"provider": "ollama", "name": "m"}, "_forever_", {"magnitude": 10200}))])
def test_the_settings_of_the_chat_are_cleaned(raw, expected):
    cfg = config._sanitize(raw)
    assert (cfg["ai_chat"], cfg["ai_model"], cfg["ai_scope"], cfg["ai_ports"]) == expected
