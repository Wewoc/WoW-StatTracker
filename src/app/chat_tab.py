#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Wewoc (github.com/wewoc)
# chat_tab.py
# StatTracker - the Chat tab: one question to a model on this computer (core/local_llm), which may look into the stored
# statistics through the read-only tools (ask/loop). Off until the player switches it on; while it is off nothing is sent.
# Every question stands on its own, nothing is kept. Network and database work runs in threads; results come back through
# MainWindow.dispatch, and a result that is no longer wanted (cancelled, window closed) is dropped.

import json
import sys
import threading

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import QApplication, QCheckBox, QComboBox, QHBoxLayout, QLabel, QPlainTextEdit, QPushButton, QVBoxLayout, QWidget

from app import ask_sources
from app.ask_sources import version_name
from ask import loop
from core import config, local_llm, paths
from core.i18n import t

PROVIDERS = (("ollama", "Ollama"), ("magnitude", "Magnitude"))
BOTH = "both"
# the reasons of local_llm.LLMError and the ways a question stops without an answer (ask/loop), each with its text
ERRORS = {"unreachable": "chat_err_unreachable", "timeout": "chat_err_timeout", "redirect": "chat_err_redirect",
          "http": "chat_err_http", "bad_reply": "chat_err_bad_reply", "unknown_model": "chat_err_unknown_model",
          "cloud_model": "chat_err_cloud_model", "context_full": "chat_err_context_full"}
STOPPED = {"rounds": "chat_stopped_rounds", "empty": "chat_stopped_empty"}


def server_entry_text():
    """The entry an AI program needs to start StatTracker as its server, as the usual JSON of MCP settings."""
    if paths.is_frozen():
        command, args = sys.executable, ["--mcp"]
    else:
        command, args = sys.executable, [str(paths.resource_dir() / "start.py"), "--mcp"]
    return json.dumps({"mcpServers": {"stattracker": {"command": command, "args": args}}}, indent=2, ensure_ascii=False)


def model_name(provider, model):
    """A Magnitude id is a long path on Hugging Face: only the file name is shown."""
    if provider != "magnitude":
        return model
    return model.rsplit("/", 1)[-1].removesuffix(".gguf").removesuffix("-00001-of-00002")


class ChatTab(QWidget):
    def __init__(self, window):
        super().__init__(window)
        self.window_ = window
        self.cfg = window.cfg
        self._models = []               # [(provider, name, remote)] as the servers listed them
        self._missing = []              # providers that did not answer
        self._listed = False            # the servers were asked since the chat was switched on
        self._asking = False
        self._generation = 0            # an answer of an older number is not wanted any more

        lay = QVBoxLayout(self)
        lay.setContentsMargins(12, 10, 12, 8)
        self.chk_on = window._text(QCheckBox(), "setText", "chat_enable")
        self.chk_on.setChecked(self.cfg["ai_chat"])
        self.chk_on.toggled.connect(self._switched)
        lay.addWidget(self.chk_on)
        self.lbl_intro = self._hint(window, "chat_intro", lay)

        row = QHBoxLayout()
        row.addWidget(window._text(QLabel(), "setText", "chat_model"))
        self.cmb_model = QComboBox()
        self.cmb_model.setMinimumContentsLength(34)
        self.cmb_model.activated.connect(lambda _i: self._model_chosen())
        row.addWidget(self.cmb_model, 1)
        self.btn_refresh = window._text(QPushButton(), "setText", "chat_refresh")
        self.btn_refresh.clicked.connect(self.refresh_models)
        row.addWidget(self.btn_refresh)
        row.addWidget(window._text(QLabel(), "setText", "lbl_game_version"))
        self.cmb_scope = QComboBox()
        self.cmb_scope.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToContents)
        self.cmb_scope.activated.connect(lambda _i: self._scope_chosen())
        row.addWidget(self.cmb_scope)
        lay.addLayout(row)

        self.lbl_warning = window._text(QLabel(), "setText", "chat_warning")
        self.lbl_warning.setObjectName("notice")
        self.lbl_warning.setWordWrap(True)
        lay.addWidget(self.lbl_warning)
        self.lbl_tested = self._hint(window, "chat_tested", lay)

        self.ed_question = QPlainTextEdit()
        self.ed_question.setFixedHeight(64)
        self.ed_question.textChanged.connect(self._enable)
        window._text(self.ed_question, "setPlaceholderText", "chat_question")
        lay.addWidget(self.ed_question)
        buttons = QHBoxLayout()
        self.btn_ask = window._text(QPushButton(), "setText", "chat_ask")
        self.btn_ask.setObjectName("primary")
        self.btn_ask.clicked.connect(self.ask)
        buttons.addWidget(self.btn_ask)
        self.btn_cancel = window._text(QPushButton(), "setText", "chat_cancel")
        self.btn_cancel.clicked.connect(self.cancel)
        buttons.addWidget(self.btn_cancel)
        self.lbl_state = QLabel()
        self.lbl_state.setObjectName("hint")
        self.lbl_state.setTextFormat(Qt.TextFormat.PlainText)
        self.lbl_state.setWordWrap(True)
        buttons.addWidget(self.lbl_state, 1)
        lay.addLayout(buttons)

        self.ed_answer = QPlainTextEdit()                   # plain text: what a model writes is never read as HTML
        self.ed_answer.setReadOnly(True)
        lay.addWidget(self.ed_answer, 1)
        self.lbl_calls = QLabel()
        self.lbl_calls.setObjectName("hint")
        self.lbl_calls.setTextFormat(Qt.TextFormat.PlainText)
        self.lbl_calls.setWordWrap(True)
        self.lbl_calls.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        lay.addWidget(self.lbl_calls)

        lay.addWidget(window._text(QLabel(), "setText", "chat_server_title"))
        self.chk_server = window._text(QCheckBox(), "setText", "chat_server_enable")
        self.chk_server.setChecked(self.cfg["ai_server"])
        self.chk_server.toggled.connect(self._server_switched)
        lay.addWidget(self.chk_server)
        self.box_server = QWidget()                       # only shown while the access is on
        server_lay = QVBoxLayout(self.box_server)
        server_lay.setContentsMargins(0, 0, 0, 0)
        self._hint(window, "chat_server_hint", server_lay)
        self.ed_server = QPlainTextEdit(server_entry_text())
        self.ed_server.setReadOnly(True)
        self.ed_server.setFixedHeight(180)
        server_lay.addWidget(self.ed_server)
        self.btn_copy = window._text(QPushButton(), "setText", "chat_server_copy")
        self.btn_copy.clicked.connect(lambda: QApplication.clipboard().setText(self.ed_server.toPlainText()))
        server_lay.addWidget(self.btn_copy, 0, Qt.AlignmentFlag.AlignLeft)
        self.box_server.setVisible(self.cfg["ai_server"])
        lay.addWidget(self.box_server)
        self.retranslate()

    def _hint(self, window, key, lay):
        label = window._text(QLabel(), "setText", key)
        label.setObjectName("hint")
        label.setWordWrap(True)
        lay.addWidget(label)
        return label

    # ----------------------------------------------------------------- what is offered
    def retranslate(self):
        """Fills the choices again (their words follow the language); the fixed texts are set by the window."""
        self._fill_models()
        self.fill_scopes()

    def shown(self):
        """The tab came into view: the game versions may have changed, and the servers are asked once."""
        self.fill_scopes()
        if self.cfg["ai_chat"] and not self._listed:
            self.refresh_models()
        self._enable()

    def fill_scopes(self):
        variants = self.window_._chars_variants()
        self.cmb_scope.clear()
        for variant in variants:
            self.cmb_scope.addItem(version_name(variant), variant)
        if len(variants) > 1:
            self.cmb_scope.addItem(t("chat_both"), BOTH)
        wanted = self.cfg["ai_scope"] or self.window_._version
        index = self.cmb_scope.findData(wanted)
        self.cmb_scope.setCurrentIndex(index if index >= 0 else 0)

    def _fill_models(self):
        self.cmb_model.clear()
        items = self.cmb_model.model()

        def dim(tip):
            item = items.item(items.rowCount() - 1)
            item.setEnabled(False)
            item.setToolTip(tip)

        for provider, name, remote in self._models:
            label = f"{dict(PROVIDERS)[provider]} · {model_name(provider, name)}"
            self.cmb_model.addItem(label, [provider, name])
            if remote:
                dim(t("chat_cloud_model"))
        for provider, title in PROVIDERS:
            if provider in self._missing:
                self.cmb_model.addItem(title + " · " + t("chat_not_running"), None)
                dim(t("chat_not_running_tip", name=title))
        saved = self.cfg["ai_model"]
        chosen = -1
        for index in range(self.cmb_model.count()):
            if not items.item(index).isEnabled():
                continue
            if chosen < 0 or self.cmb_model.itemData(index) == [saved.get("provider"), saved.get("name")]:
                chosen = index
        self.cmb_model.setCurrentIndex(chosen)
        self._enable()

    def refresh_models(self):
        if not self.cfg["ai_chat"]:
            return
        self._listed = True
        ports = dict(self.cfg["ai_ports"])
        self.lbl_state.setText(t("chat_searching"))

        def work():
            models, missing = [], []
            for provider, _title in PROVIDERS:
                try:
                    listed = local_llm.list_models(provider, ports.get(provider))
                except local_llm.LLMError:
                    missing.append(provider)
                    continue
                models += [(provider, entry["name"], entry["remote"]) for entry in listed]
            self._back(lambda: self._models_listed(models, missing))
        threading.Thread(target=work, daemon=True).start()

    def _models_listed(self, models, missing):
        if not self.cfg["ai_chat"]:
            return
        self._models, self._missing = models, missing
        if not self._asking:
            self.lbl_state.setText("" if models else t("chat_no_models"))
        self._fill_models()

    # ----------------------------------------------------------------- choices
    def _switched(self, on):
        if not on:
            self.cancel()
            self._models, self._missing, self._listed = [], [], False
        self.cfg["ai_chat"] = on
        self._save()
        self.lbl_state.setText("")
        self._fill_models()
        if on:
            self.refresh_models()

    def _server_switched(self, on):
        self.cfg["ai_server"] = on
        self._save()
        self.box_server.setVisible(on)

    def _model_chosen(self):
        data = self.cmb_model.currentData()
        if data:
            self.cfg["ai_model"] = {"provider": data[0], "name": data[1]}
            self._save()
        self._enable()

    def _scope_chosen(self):
        self.cfg["ai_scope"] = self.cmb_scope.currentData() or ""
        self._save()

    def _save(self):
        try:
            config.save(self.cfg)
        except OSError as exc:
            self.window_.write(t("err_config_save", error=exc), "err")

    def _enable(self):
        on, busy = self.cfg["ai_chat"], self.window_._busy
        for widget in (self.cmb_model, self.cmb_scope, self.ed_question):
            widget.setEnabled(on and not self._asking)
        self.btn_refresh.setEnabled(on and not self._asking)
        self.btn_ask.setEnabled(on and not busy and not self._asking and bool(self.cmb_model.currentData())
                                and bool(self.ed_question.toPlainText().strip()))
        self.btn_cancel.setEnabled(self._asking)

    def busy_changed(self):
        """The window reads or writes the data: no new question meanwhile."""
        self._enable()

    # ----------------------------------------------------------------- one question
    def _sources(self):
        scope = self.cmb_scope.currentData()
        variants = self.window_._chars_variants()
        if scope != BOTH:
            variants = [variant for variant in variants if variant == scope]
        return ask_sources.build(self.cfg, variants)

    def ask(self):
        data, question = self.cmb_model.currentData(), self.ed_question.toPlainText().strip()
        if not (self.cfg["ai_chat"] and data and question) or self.window_._busy or self._asking:
            return
        sources = self._sources()
        if not sources:
            self.lbl_state.setText(t("chat_no_data"))
            return
        provider, model = data
        port = self.cfg["ai_ports"].get(provider)
        self._generation += 1
        number = self._generation
        self._asking = True
        self.ed_answer.clear()
        self.lbl_calls.setText("")
        self.lbl_state.setText(t("chat_thinking"))
        self._enable()

        def work():
            try:
                client = local_llm.Client(provider, model, port)
                result = loop.run(client, sources, question, cancelled=lambda: number != self._generation)
            except Exception as exc:                    # whatever fails: say it and free the buttons
                result = exc
            self._back(lambda: self._answered(number, result, provider))
        threading.Thread(target=work, daemon=True).start()

    def _back(self, call):
        try:
            self.window_.dispatch.emit(call)
        except RuntimeError:                            # the window is gone
            pass

    def _answered(self, number, result, provider):
        if number != self._generation:
            return
        self._asking = False
        title = dict(PROVIDERS)[provider]
        if isinstance(result, local_llm.LLMError):
            self.lbl_state.setText(t(ERRORS.get(result.reason, "chat_err_http"), name=title))
            self.window_.write(f"Chat: {title}: {result}", "err")
        elif isinstance(result, Exception):
            self.lbl_state.setText(t("chat_err_other", error=type(result).__name__))
            self.window_.write(f"Chat: {type(result).__name__}: {result}", "err")
        else:
            stopped = result["stopped"]
            self.lbl_state.setText(t(STOPPED[stopped]) if stopped in STOPPED else "")
            self.ed_answer.setPlainText(result["text"])
            self.lbl_calls.setText("\n".join(self._call_line(call) for call in result["calls"]))
        self._enable()

    @staticmethod
    def _call_line(call):
        arguments = call["arguments"]
        if isinstance(arguments, dict):
            arguments = ", ".join(f"{key}={value}" for key, value in arguments.items())
        line = f"{call['tool']}({arguments or ''})"
        return line + " – " + t("chat_call_failed") if call["error"] else line

    def cancel(self):
        """The running question is no longer wanted. The request itself ends when the server answers; its result is dropped."""
        if self._asking:
            self._generation += 1
            self._asking = False
            self.lbl_state.setText(t("chat_cancelled"))
            self._enable()

    def shut_down(self):
        self._generation += 1
