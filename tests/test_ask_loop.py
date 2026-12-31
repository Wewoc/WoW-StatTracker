# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Wewoc (github.com/wewoc)
# ask/loop: the tool rounds of one question, with a scripted model in place of a server.

import json
from datetime import date

import pytest

from ask import access, catalog, loop
from test_ask import make_database

TODAY = date(2026, 12, 31)


class Model:
    """Gives one scripted reply per turn; the last one repeats."""

    def __init__(self, *replies):
        self.replies, self.seen = list(replies), []

    def send(self, messages, tools):
        self.seen.append([dict(message) for message in messages])
        content, calls = self.replies.pop(0) if len(self.replies) > 1 else self.replies[0]
        calls = [{"id": str(n), "name": name, "arguments": arguments} for n, (name, arguments) in enumerate(calls)]
        return {"message": {"role": "assistant", "content": content}, "content": content, "calls": calls, "tokens": 0}

    def tool_message(self, call, text):
        return {"role": "tool", "tool_name": call["name"], "content": text}


@pytest.fixture
def sources(tmp_path):
    path = tmp_path / "wow_stats.db"
    make_database(path)
    return [access.Source("Retail", path, ({"type": "char", "value": "Secret-Realm"},), ("Gone-Realm",))]


def tool_results(model):
    return [json.loads(m["content"]) for m in model.seen[-1] if m["role"] == "tool"]


def test_the_model_gets_the_tool_result_and_answers(sources):
    model = Model(("", [("list_characters", {})]), ("Two characters.", []))
    answer = loop.run(model, sources, "Which characters?", TODAY)
    assert answer == {"text": "Two characters.", "stopped": None,
                      "calls": [{"tool": "list_characters", "arguments": {}, "error": None}]}
    text = json.dumps(tool_results(model))
    assert "Catless" in text and "Secret" not in text and "Gone" not in text


def test_the_model_is_told_the_date_with_its_year_and_gets_the_question_as_asked(sources):
    model = Model(("ok", []))
    loop.run(model, sources, "What changed since 1 December?", TODAY)
    system, user = model.seen[0]
    assert "Today is 2026-12-31." in system["content"]
    assert user == {"role": "user", "content": "What changed since 1 December?"}


def test_only_the_sources_passed_in_exist(sources, tmp_path):
    forever = tmp_path / "forever.db"
    make_database(forever)
    both = sources + [access.Source("Forever", forever)]
    for chosen, expected in ((both[:1], {"Retail"}), (both[1:], {"Forever"}), (both, {"Retail", "Forever"})):
        model = Model(("", [("list_characters", {})]), ("ok", []))
        loop.run(model, chosen, "q", TODAY)
        assert {c["version"] for c in tool_results(model)[0]["characters"]} == expected


def test_a_wrong_call_goes_to_the_model_as_text(sources):
    model = Model(("", [("nonsense", {}), ("stat_history", "not an object")]), ("ok", []))
    answer = loop.run(model, sources, "q", TODAY)
    assert [bool(call["error"]) for call in answer["calls"]] == [True, True] and answer["text"] == "ok"


def test_a_tool_that_breaks_does_not_end_the_question(sources, monkeypatch):
    monkeypatch.setattr(catalog, "call", lambda *args: 1 / 0)
    model = Model(("", [("list_characters", {})]), ("sorry", []))
    assert loop.run(model, sources, "q", TODAY)["calls"][0]["error"] == "the tool failed (ZeroDivisionError)"


def test_the_rounds_end_and_the_same_call_is_not_run_again(sources, monkeypatch):
    runs = []
    monkeypatch.setattr(catalog, "call", lambda *args: runs.append(args) or {})
    answer = loop.run(Model(("", [("list_characters", {})])), sources, "q", TODAY)
    assert answer["stopped"] == "rounds" and answer["text"] == ""
    assert len(answer["calls"]) == loop.MAX_ROUNDS and len(runs) == 1
    assert "before" in answer["calls"][-1]["error"]


@pytest.mark.parametrize("written", ['{"name": "list_characters", "arguments": {}}',
                                     '<tool_call>{"name": "list_characters", "parameters": {}}</tool_call>',
                                     '```json\n{"name": "list_characters"}\n```'])
def test_a_call_written_as_text_is_made(sources, written):
    model = Model((written, []), ("ok", []))
    answer = loop.run(model, sources, "q", TODAY)
    assert answer["text"] == "ok" and answer["calls"][0]["tool"] == "list_characters"
    assert model.seen[-1][-1]["content"].startswith("Result of the tool list_characters: ")


@pytest.mark.parametrize("text", ['{"name": "delete_everything"}', '{"level": 5}', '{broken', "plain words"])
def test_other_text_is_an_answer(sources, text):
    assert loop.run(Model((text, [])), sources, "q", TODAY) == {"text": text, "calls": [], "stopped": None}


def test_no_text_and_cancel_are_said(sources):
    assert loop.run(Model(("", [])), sources, "q", TODAY)["stopped"] == "empty"
    model = Model(("never", []))
    assert loop.run(model, sources, "q", TODAY, cancelled=lambda: True)["stopped"] == "cancelled" and model.seen == []


def test_the_specs_carry_every_tool_without_its_function():
    specs = loop.tool_specs()
    assert [spec["function"]["name"] for spec in specs] == list(catalog.BY_NAME)
    json.dumps(specs)
