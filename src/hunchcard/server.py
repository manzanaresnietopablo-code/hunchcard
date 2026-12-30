"""Hunchcard over HTTP, for programs that are not written in Python: a website, n8n, Make, Zapier or your own chatbot.

    export AI_KEY=...
    hunchcard serve --needs shop --url https://example.com/v1 --model name-of-your-model

    POST /hear   {"conversation": "chat-7", "message": "three weeks and still nothing here"}
    ->           {"act": [], "ask": ["delivery"], "guide": "You are not sure. Ask if...", "note": "...", ...}
    POST /end    {"conversation": "chat-7"}   forgets it, and returns the note for whoever takes over
    GET  /stats  how many messages, questions, mistakes that people complained about, and messages that the dear model had to read

It keeps the conversations in memory and forgets them after an hour without messages. What it learns from the answers, which
is only numbers, goes to the file given in --experience.
"""
from __future__ import annotations

import hmac
import json
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, Callable

from .card import CardError
from .experience import Experience
from .reader import Listener
from .talk import step_dict

LOCAL = ("127.0.0.1", "localhost", "::1")
MAX_BODY, MAX_TEXT, MAX_TALKS, FORGET = 65536, 8000, 10000, 3600


class Desk:
    """The conversations that are open now."""

    def __init__(self, needs: dict[str, str], llm: Callable[[str], str], *, file: Path | None = None, how: dict[str, str] | None = None, **options):
        options["how"] = how
        self.needs, self.llm, self.file, self.options = needs, llm, file, options
        self.experience = Experience.from_dict(json.loads(file.read_text(encoding="utf-8"))) if file and file.exists() else Experience()
        self.talks: dict[str, list] = {}  # id: listener, last time, its lock
        self.lock = threading.Lock()
        self.stats = {"messages": 0, "read_by_the_expert": 0, "questions": 0, "attended": 0, "taken_back": 0, "passed_to_a_person": 0}

    def _find(self, id: str) -> list:
        now = time.monotonic()
        with self.lock:
            for k in [k for k, t in self.talks.items() if now - t[1] > FORGET]:
                del self.talks[k]
            if id not in self.talks:
                if len(self.talks) >= MAX_TALKS:
                    del self.talks[min(self.talks, key=lambda k: self.talks[k][1])]
                self.talks[id] = [Listener(self.needs, self.llm, experience=self.experience, **self.options), now, threading.Lock()]
            t = self.talks[id]
            t[1] = now
            return t

    def hear(self, id: str, message: str) -> dict[str, Any]:
        listener, _, lock = self._find(id)
        with lock:  # the messages of a conversation, one at a time
            reading = listener.read(message)  # without holding the others while the models think
            by = "expert" if listener.consults(reading) else None
            if by:
                reading = listener.read(message, listener.expert)
            with self.lock:  # what is learned is shared
                step = listener.take(message, reading, by)
                self._save()
                for k, n in (("messages", 1), ("read_by_the_expert", by is not None), ("questions", bool(step.ask)), ("attended", len(step.act)),
                             ("taken_back", len(step.undo)), ("passed_to_a_person", step.say == "person")):
                    self.stats[k] += int(n)
            return {"act": [], "ask": [], **step_dict(step), "guide": listener.guide(step), "attended": list(listener.talk.done), "note": listener.note()}

    def end(self, id: str) -> dict[str, Any]:
        with self.lock:
            t = self.talks.pop(id, None)
        return {"attended": list(t[0].talk.done), "note": t[0].note()} if t else {"attended": [], "note": "Nothing is clear yet."}

    def _save(self) -> None:
        if self.file:
            new = self.file.with_name(self.file.name + ".new")
            new.write_text(json.dumps(self.experience.to_dict()), encoding="utf-8")
            new.replace(self.file)


def serve(desk: Desk, host: str = "127.0.0.1", port: int = 8080, token: str | None = None) -> ThreadingHTTPServer:
    """Outside this computer it needs a token, which callers send as "Authorization: Bearer ...". Put HTTPS in front of it."""
    if host not in LOCAL and not token:
        raise ValueError("to listen outside this computer, set a token")

    class Handler(BaseHTTPRequestHandler):
        timeout = 30

        def _reply(self, code: int, body: dict) -> None:
            data = json.dumps(body, ensure_ascii=False).encode()
            self.send_response(code)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def _allowed(self) -> bool:
            return hmac.compare_digest(self.headers.get("Authorization", "").encode(), f"Bearer {token}".encode())

        def do_GET(self) -> None:
            if self.path == "/health":
                return self._reply(200, {"ok": True})
            if token and not self._allowed():
                return self._reply(401, {"error": "the token is missing or wrong"})
            self._reply(200, desk.stats) if self.path == "/stats" else self._reply(404, {"error": "use POST /hear"})

        def do_POST(self) -> None:
            if token and not self._allowed():
                return self._reply(401, {"error": "the token is missing or wrong"})
            if self.headers.get_content_type() != "application/json":  # also keeps other web pages from using it behind your back
                return self._reply(415, {"error": "send JSON"})
            try:
                size = int(self.headers.get("Content-Length", 0))
                if not 0 < size <= MAX_BODY:
                    return self._reply(413, {"error": "the body is empty or too long"})
                d = json.loads(self.rfile.read(size))
                id, message = d["conversation"], d.get("message", "")
                if not isinstance(id, str) or not 0 < len(id) <= 200 or not isinstance(message, str) or len(message) > MAX_TEXT:
                    raise ValueError
            except (ValueError, KeyError, TypeError, AttributeError):
                return self._reply(400, {"error": 'send {"conversation": "an id", "message": "what they wrote"}'})
            if self.path == "/end":
                return self._reply(200, desk.end(id))
            if self.path != "/hear" or not message.strip():
                return self._reply(404 if self.path != "/hear" else 400, {"error": "use POST /hear with a message"})
            try:
                self._reply(200, desk.hear(id, message))
            except (CardError, OSError, KeyError, ValueError) as e:  # nothing of the message goes to the log
                print(f"the model failed: {type(e).__name__}", file=sys.stderr)
                self._reply(502, {"error": "the language model did not answer as expected. Try again or call a person", "say": "person"})

        def log_message(self, *_: Any) -> None:
            pass

    return ThreadingHTTPServer((host, port), Handler)
