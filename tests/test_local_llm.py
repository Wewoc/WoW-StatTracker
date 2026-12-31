# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Wewoc (github.com/wewoc)
# core/local_llm against a stand-in server on this computer: what it sends and, above all, what it refuses.

import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

from core import local_llm

TAGS = {"models": [{"name": "small:4b"}, {"name": "plain:latest"}, {"name": "big:cloud"}, {"name": "gpt:120b-cloud"},
                   {"name": "sly:7b", "remote_host": "https://ollama.example"}, {"name": "sly2:7b", "remote_model": "x"}]}


class Server:
    """Answers each path with what the test put there and remembers the requests."""

    def __init__(self):
        self.replies, self.requests = {"/api/tags": TAGS}, []
        server = self

        class Handler(BaseHTTPRequestHandler):
            def do_GET(self):
                self.answer(None)

            def do_POST(self):
                self.answer(json.loads(self.rfile.read(int(self.headers["Content-Length"]))))

            def answer(self, body):
                server.requests.append((self.command, self.path, body))
                reply = server.replies.get(self.path, (404, "not found"))
                status, reply = reply if isinstance(reply, tuple) else (200, reply)
                self.send_response(status)
                if status in (301, 302, 307, 308):
                    self.send_header("Location", reply)
                    reply = ""
                data = reply.encode() if isinstance(reply, str) else json.dumps(reply).encode()
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)

            def log_message(self, *args):
                pass

        self.httpd = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.port = self.httpd.server_address[1]
        threading.Thread(target=self.httpd.serve_forever, daemon=True).start()

    def close(self):
        self.httpd.shutdown()
        self.httpd.server_close()


@pytest.fixture
def server():
    made = Server()
    yield made
    made.close()


@pytest.fixture
def other():
    made = Server()
    yield made
    made.close()


def reason(call):
    with pytest.raises(local_llm.LLMError) as caught:
        call()
    return caught.value.reason


def test_the_address_is_this_computer():
    assert local_llm.HOST == "127.0.0.1"


@pytest.mark.parametrize("port", ["80@example.com", "11434", 0, 70000, True, 1.5])
def test_the_port_cannot_carry_an_address(port):
    assert reason(lambda: local_llm.list_models("ollama", port)) == "unreachable"


def test_the_list_says_which_models_run_elsewhere(server):
    remote = {entry["name"]: entry["remote"] for entry in local_llm.list_models("ollama", server.port)}
    assert remote == {"small:4b": False, "plain:latest": False, "big:cloud": True, "gpt:120b-cloud": True, "sly:7b": True,
                      "sly2:7b": True}


@pytest.mark.parametrize("model", ["big:cloud", "gpt:120b-cloud", "sly:7b", "sly2:7b"])
def test_a_cloud_model_is_refused_before_anything_is_sent(server, model):
    assert reason(lambda: local_llm.Client("ollama", model, server.port)) == "cloud_model"
    assert [path for _, path, _ in server.requests] == ["/api/tags"]


def test_a_model_the_server_does_not_list_is_refused(server):
    assert reason(lambda: local_llm.Client("ollama", "other:1b", server.port)) == "unknown_model"
    server.replies["/api/tags"] = (500, "broken")
    assert reason(lambda: local_llm.Client("ollama", "small:4b", server.port)) == "http"
    server.replies["/api/tags"] = {"something": "else"}
    assert reason(lambda: local_llm.Client("ollama", "small:4b", server.port)) == "bad_reply"


def test_an_answer_from_the_cloud_is_thrown_away(server):
    client = local_llm.Client("ollama", "small:4b", server.port)
    server.replies["/api/chat"] = {"message": {"content": "hi"}, "remote_host": "https://ollama.example"}
    assert reason(lambda: client.send([], [])) == "cloud_model"


def test_a_redirect_is_not_followed(server, other):
    server.replies["/api/tags"] = (302, f"http://127.0.0.1:{other.port}/api/tags")
    assert reason(lambda: local_llm.list_models("ollama", server.port)) == "redirect"
    server.replies["/api/tags"] = TAGS
    client = local_llm.Client("ollama", "small:4b", server.port)
    server.replies["/api/chat"] = (307, f"http://127.0.0.1:{other.port}/api/chat")
    assert reason(lambda: client.send([{"role": "user", "content": "q"}], [])) == "redirect"
    assert other.requests == []


def test_no_system_proxy_is_used(server, other, monkeypatch):
    """`other` plays the proxy: with one in the environment urllib would send the request there."""
    for name in ("HTTP_PROXY", "http_proxy", "ALL_PROXY"):
        monkeypatch.setenv(name, f"http://127.0.0.1:{other.port}")
    for name in ("NO_PROXY", "no_proxy"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setattr("urllib.request.proxy_bypass", lambda host: False)
    assert local_llm.list_models("ollama", server.port)
    assert other.requests == []


def test_an_ollama_turn(server):
    client = local_llm.Client("ollama", "plain", server.port)
    server.replies["/api/chat"] = {"message": {"role": "assistant", "content": " ", "tool_calls": [
        {"function": {"name": "list_characters", "arguments": {"version": "Retail"}}}]}, "prompt_eval_count": 100, "eval_count": 5}
    reply = client.send([{"role": "user", "content": "q"}], [{"type": "function"}])
    assert reply["calls"] == [{"id": None, "name": "list_characters", "arguments": {"version": "Retail"}}]
    assert reply["content"] == "" and reply["tokens"] == 105
    body = server.requests[-1][2]
    assert body["model"] == "plain:latest" and body["stream"] is False
    assert body["options"] == {"num_ctx": local_llm.NUM_CTX, "temperature": 0}
    assert client.tool_message(reply["calls"][0], "{}") == {"role": "tool", "tool_name": "list_characters", "content": "{}"}


def test_a_full_context_is_an_error_not_an_answer(server):
    client = local_llm.Client("ollama", "small:4b", server.port)
    server.replies["/api/chat"] = {"message": {"content": "hi"}, "prompt_eval_count": local_llm.NUM_CTX}
    assert reason(lambda: client.send([], [])) == "context_full"


def test_a_magnitude_turn(server):
    server.replies["/inference/v1/models"] = {"data": [{"id": "hf:some/model.gguf"}]}
    client = local_llm.Client("magnitude", "hf:some/model.gguf", server.port)
    server.replies["/inference/v1/chat/completions"] = {"choices": [{"message": {"role": "assistant", "content": None, "tool_calls": [
        {"id": "c1", "function": {"name": "sessions", "arguments": '{"since": "2026-01-01"}'}}]}}], "usage": {"total_tokens": 7}}
    reply = client.send([], [])
    assert reply["calls"] == [{"id": "c1", "name": "sessions", "arguments": {"since": "2026-01-01"}}] and reply["tokens"] == 7
    assert client.tool_message(reply["calls"][0], "x") == {"role": "tool", "tool_call_id": "c1", "content": "x"}


@pytest.mark.parametrize("answer, expected", [("not json", "bad_reply"), ([1], "bad_reply"), ({"message": "text"}, "bad_reply"),
                                              ({"message": {"tool_calls": [{}]}}, "bad_reply"), ((500, "out of memory"), "http")])
def test_a_broken_answer_is_an_error(server, answer, expected):
    client = local_llm.Client("ollama", "small:4b", server.port)
    server.replies["/api/chat"] = answer
    assert reason(lambda: client.send([], [])) == expected


def test_nothing_listening_is_unreachable():
    made = Server()
    made.close()
    assert reason(lambda: local_llm.list_models("ollama", made.port)) == "unreachable"
