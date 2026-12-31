#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Wewoc (github.com/wewoc)
# loop.py
# StatTracker - one question to a language model: it may call the tools of catalog, gets their answers and writes its own.
# No network here: the caller hands in the client (core/local_llm.Client). The caller also chooses what the model can see:
# only the sources it passes in (one game version or both) exist for the tools.

import json
from datetime import date

from ask import catalog

MAX_ROUNDS = 8
# Tried with the models word for word: a small model answered worse when the same sentences stood in another order, so a
# change here needs a new trial.
SYSTEM = ("You answer questions about the player's own World of Warcraft statistics. Today is {today}. "
          "Use the tools for every fact and never invent numbers. If the tools give no data, say so. "
          "Answer briefly, in the language of the question.")


def tool_specs():
    return [{"type": "function", "function": {key: tool[key] for key in ("name", "description", "parameters")}}
            for tool in catalog.TOOLS]


def _messages(question, today):
    return [{"role": "system", "content": SYSTEM.format(today=today.isoformat())}, {"role": "user", "content": question}]


def _call_in_text(content):
    """Some small models write a call as text instead of making it: {"name": ..., "arguments": {...}}."""
    text = content.strip()
    for start, end in (("<tool_call>", "</tool_call>"), ("```json", "```"), ("```", "```")):
        if text.startswith(start) and text.endswith(end):
            text = text[len(start):-len(end)].strip()
    if not text.startswith("{"):
        return None
    try:
        data = json.loads(text)
    except ValueError:
        return None
    if not isinstance(data, dict) or data.get("name") not in catalog.BY_NAME:
        return None
    return {"id": None, "name": data["name"], "arguments": data.get("arguments", data.get("parameters"))}


def _run_tool(sources, call, seen):
    key = (call["name"], json.dumps(call["arguments"], sort_keys=True, default=str))
    if key in seen:
        return {"error": "you made exactly this call before; use that result or ask differently"}
    seen.add(key)
    try:
        return catalog.call(sources, call["name"], call["arguments"])
    except Exception as exc:                        # a broken tool is one answer for the model, not the end of the chat
        return {"error": f"the tool failed ({type(exc).__name__})"}


def run(client, sources, question, today=None, cancelled=lambda: False):
    """{"text", "calls": [{"tool", "arguments", "error"}], "stopped"}; stopped is None for an answer, else "rounds"
    (still calling tools after MAX_ROUNDS), "empty" or "cancelled". Raises local_llm.LLMError."""
    messages = _messages(question, today or date.today())
    tools, made, seen = tool_specs(), [], set()
    for _round in range(MAX_ROUNDS):
        if cancelled():
            return {"text": "", "calls": made, "stopped": "cancelled"}
        reply = client.send(messages, tools)
        written = None if reply["calls"] else _call_in_text(reply["content"])
        calls = reply["calls"] or ([written] if written else [])
        if not calls:
            return {"text": reply["content"], "calls": made, "stopped": None if reply["content"] else "empty"}
        messages.append(reply["message"])
        for call in calls:
            result = _run_tool(sources, call, seen)
            made.append({"tool": call["name"], "arguments": call["arguments"], "error": result.get("error")})
            text = json.dumps(result, ensure_ascii=False)
            if written:                             # there is no call in the message a tool answer could belong to
                messages.append({"role": "user", "content": f"Result of the tool {call['name']}: {text}"})
            else:
                messages.append(client.tool_message(call, text))
    return {"text": "", "calls": made, "stopped": "rounds"}
