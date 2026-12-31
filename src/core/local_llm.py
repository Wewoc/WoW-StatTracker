#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Wewoc (github.com/wewoc)
# local_llm.py
# StatTracker - the connection to a language model server on this computer (Ollama or Magnitude). Leaf-Node: stdlib only.
# The hard rule: every request goes to 127.0.0.1 (only the port can be chosen), never through a system proxy, never along
# a redirect, and a model that Ollama would run in its cloud is refused before anything is sent to it.

import json
import socket
import urllib.error
import urllib.request

HOST = "127.0.0.1"
PORTS = {"ollama": 11434, "magnitude": 10100}       # provider -> its usual port
NUM_CTX = 16384                                     # context of an Ollama chat; its own default is too small for the tools
CONTEXT_FULL = 0.95                                 # an answer above this share of NUM_CTX was probably cut off at the start
LIST_TIMEOUT = 10
CHAT_TIMEOUT = 20 * 60
MAX_REPLY = 20 * 1024 * 1024


class LLMError(Exception):
    """Why nothing came back. reason: unreachable, timeout, redirect, http, bad_reply, unknown_model, cloud_model,
    context_full; detail is a short text for the log."""

    def __init__(self, reason, detail=""):
        super().__init__(f"{reason}: {detail}" if detail else reason)
        self.reason, self.detail = reason, detail


class _NoRedirects(urllib.request.HTTPRedirectHandler):
    """A redirect could name any computer, so none is followed."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise LLMError("redirect", f"HTTP {code}")


def _request(port, path, body=None, timeout=LIST_TIMEOUT):
    """The JSON object the server on this computer answers with."""
    if isinstance(port, bool) or not isinstance(port, int) or not 0 < port < 65536:
        raise LLMError("unreachable", "the port is not a number from 1 to 65535")
    # an empty ProxyHandler: without it urllib takes the proxy of the system or the environment
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), _NoRedirects)
    data = None if body is None else json.dumps(body).encode("utf-8")
    request = urllib.request.Request(f"http://{HOST}:{port}{path}", data, {"Content-Type": "application/json"})
    try:
        with opener.open(request, timeout=timeout) as reply:
            raw = reply.read(MAX_REPLY + 1)
    except urllib.error.HTTPError as exc:
        with exc:
            raise LLMError("http", f"HTTP {exc.code}: {exc.read(500).decode('utf-8', 'replace')}") from None
    except (socket.timeout, TimeoutError):
        raise LLMError("timeout", f"no answer in {timeout} s") from None
    except urllib.error.URLError as exc:
        reason = "timeout" if isinstance(exc.reason, (socket.timeout, TimeoutError)) else "unreachable"
        raise LLMError(reason, str(exc.reason)) from None
    except OSError as exc:
        raise LLMError("unreachable", str(exc)) from None
    if len(raw) > MAX_REPLY:
        raise LLMError("bad_reply", "the answer is too large")
    try:
        data = json.loads(raw.decode("utf-8"))
    except ValueError:
        raise LLMError("bad_reply", "not JSON") from None
    if not isinstance(data, dict):
        raise LLMError("bad_reply", "not a JSON object")
    return data


def _is_remote(entry, name):
    """True for a model that runs elsewhere: Ollama marks it with remote_model/remote_host, its names end in cloud."""
    return bool(entry.get("remote_model") or entry.get("remote_host")) or name.endswith((":cloud", "-cloud"))


def list_models(provider, port=None):
    """[{"name", "remote"}] of the models the server offers."""
    if provider not in PORTS:
        raise LLMError("unreachable", f"unknown provider {provider!r}")
    port = PORTS[provider] if port is None else port
    path, listed, key = ("/api/tags", "models", "name") if provider == "ollama" else ("/inference/v1/models", "data", "id")
    entries = _request(port, path).get(listed)
    if not isinstance(entries, list):
        raise LLMError("bad_reply", f"no list {listed!r}")
    return [{"name": entry[key], "remote": _is_remote(entry, entry[key])}
            for entry in entries if isinstance(entry, dict) and isinstance(entry.get(key), str)]


class Client:
    """One model of one server. It only exists for a model that the server lists as running on this computer."""

    def __init__(self, provider, model, port=None, timeout=CHAT_TIMEOUT):
        self.provider, self.timeout = provider, timeout
        offered = {entry["name"]: entry["remote"] for entry in list_models(provider, port)}
        self.port = PORTS[provider] if port is None else port
        if provider == "ollama" and ":" not in model:
            model += ":latest"
        if model not in offered:
            raise LLMError("unknown_model", model)
        if offered[model] or _is_remote({}, model):
            raise LLMError("cloud_model", model)
        self.model = model

    def send(self, messages, tools):
        """One turn: {"message" (to append to messages), "content", "calls": [{"id", "name", "arguments"}], "tokens"}."""
        body = {"model": self.model, "messages": messages, "tools": tools, "stream": False}
        if self.provider == "ollama":
            body["options"] = {"num_ctx": NUM_CTX, "temperature": 0}
            data = _request(self.port, "/api/chat", body, self.timeout)
            if _is_remote(data, self.model):
                raise LLMError("cloud_model", self.model)
            message = data.get("message")
            tokens = _count(data.get("prompt_eval_count")) + _count(data.get("eval_count"))
            if tokens >= NUM_CTX * CONTEXT_FULL:
                raise LLMError("context_full", f"{tokens} of {NUM_CTX} tokens")
        else:
            body["temperature"] = 0
            data = _request(self.port, "/inference/v1/chat/completions", body, self.timeout)
            choices = data.get("choices")
            message = choices[0].get("message") if isinstance(choices, list) and choices and isinstance(choices[0], dict) else None
            usage = data.get("usage")
            tokens = _count(usage.get("total_tokens")) if isinstance(usage, dict) else 0
        if not isinstance(message, dict):
            raise LLMError("bad_reply", "no message")
        calls = []
        for call in message.get("tool_calls") or []:
            function = call.get("function") if isinstance(call, dict) else None
            if not isinstance(function, dict) or not isinstance(function.get("name"), str):
                raise LLMError("bad_reply", "a tool call without a name")
            arguments = function.get("arguments")
            if isinstance(arguments, str):
                try:
                    arguments = json.loads(arguments or "{}")
                except ValueError:
                    pass                            # the tool says what is wrong with it
            calls.append({"id": call.get("id"), "name": function["name"], "arguments": arguments})
        content = message.get("content")
        return {"message": message, "content": content.strip() if isinstance(content, str) else "", "calls": calls,
                "tokens": tokens}

    def tool_message(self, call, text):
        """The message that gives the model the result of one of its calls."""
        if self.provider == "ollama":
            return {"role": "tool", "tool_name": call["name"], "content": text}
        return {"role": "tool", "tool_call_id": call["id"], "content": text}


def _count(value):
    return value if isinstance(value, int) else 0
