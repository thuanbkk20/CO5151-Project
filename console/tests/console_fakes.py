"""A fake backend (admin API and the user API) on httpx.MockTransport, answering like the real one. No network,
no LLM. Also `signed_in`: a test client of the console, signed in as the operator."""

import json

import httpx
from fastapi.testclient import TestClient

TOKEN = "admin-token"
PASSWORD = "mat-khau-thu"  # CONSOLE_PASSWORD of the tests: Settings(password=PASSWORD)
SESSION = "6f1c1f0e-0000-4000-8000-000000000001"
SPANS = [
    {"node": "planner", "name": "rules", "input": {"question": "Điều kiện tốt nghiệp?"},
     "output": {"action": "SUMMARY", "by": "rule", "error": None}, "start_ms": 0, "duration_ms": 0,
     "input_tokens": 0, "output_tokens": 0, "error": None},
    {"node": "regulation", "name": "search_regulations", "input": {"args": {"query": "tốt nghiệp"}},
     "output": {"ok": True, "data": {"results": [{"id": "r", "evidence": {"provision_id": "QD-Đ22"}}]}},
     "start_ms": 1, "duration_ms": 80, "input_tokens": 0, "output_tokens": 0, "error": None},
    {"node": "writer", "name": "draft", "input": {"question": "Điều kiện tốt nghiệp?"},
     "output": {"text": "Theo Điều 22...", "by": "gemini/x"}, "start_ms": 82, "duration_ms": 1500,
     "input_tokens": 900, "output_tokens": 120, "error": None},
    {"node": "verifier", "name": "round 1", "input": {"draft": "Theo Điều 22..."},
     "output": {"status": "revise", "issues": [{"code": "UNGROUNDED_CLAIM", "message": "Sai số tín chỉ."}]},
     "start_ms": 1583, "duration_ms": 800, "input_tokens": 300, "output_tokens": 30, "error": None},
]  # fmt: skip
TRACE = {"trace_id": "t1", "conversation_id": SESSION, "user_message_id": "m1", "answer_message_id": "m2",
         "outcome": None, "steps": ["SUMMARY"], "tool_calls": ["search_regulations"], "citations": ["QD-Đ22"],
         "verifier_rounds": 1, "input_tokens": 1200, "output_tokens": 150, "latency_ms": 2500, "llm": "gemini/x",
         "llm_error": None, "error": None}  # fmt: skip
SESSION_ITEM = {"conversation_id": SESSION, "owner_id": "sv002", "title": "Điều kiện tốt nghiệp?", "turns": 1,
                "created_at": "2026-11-15T07:59:00Z", "updated_at": "2026-11-15T08:00:05Z"}  # fmt: skip
ITEM = {"trace": TRACE, "owner_id": "sv002", "question": "Điều kiện tốt nghiệp?", "answer": "Theo Điều 22...",
        "created_at": "2026-11-15T08:00:00Z", "spans": []}  # fmt: skip


PROMPT_DEFAULTS = {"advisor.system": "Bạn là Cố vấn học tập.\nViết gọn.", "verifier.system": "Bạn là Verifier."}


class FakeBackend:
    def __init__(self, admin_enabled: bool = True, answers: dict[str, str] | None = None,
                 fail_questions: tuple[str, ...] = ()):  # fmt: skip
        self.admin_enabled = admin_enabled
        self.answers = answers or {}
        self.fail_questions = fail_questions
        self.logins: list[str] = []
        self.requests: list[httpx.Request] = []
        self.prompt_versions: dict[str, list[dict]] = {}
        self.chats: dict[str, dict] = {}  # conversation id -> {"user", "title", "questions"}

    def handle(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(request)
        path = request.url.path
        if path.startswith("/admin/") and not self.admin_enabled:
            return httpx.Response(404, json={"detail": "not found"})
        if path.startswith("/admin/") and request.headers.get("authorization") != f"Bearer {TOKEN}":
            return httpx.Response(401, json={"detail": "not signed in"})
        if path == "/auth/login":
            body = json.loads(request.content)
            if body["password"] != "demo":
                return httpx.Response(401, json={"detail": "invalid credentials"})
            self.logins.append(body["username"])
            return httpx.Response(200, json={"access_token": f"user-{body['username']}", "expires_in": 60})
        if path == "/conversations":
            body = json.loads(request.content)
            user = request.headers["authorization"].removeprefix("Bearer user-")
            self.chats[body["id"]] = {"user": user, "title": body.get("title"), "questions": []}
            return httpx.Response(201, json={"id": body["id"]})
        if path.endswith("/messages"):
            question = json.loads(request.content)["content"]
            conversation = path.split("/")[2]
            self.chats.setdefault(conversation, {"questions": []})["questions"].append(question)
            if question in self.fail_questions:
                return httpx.Response(500, json={"detail": "answer failed", "trace_id": "t-failed"})
            answer = self.answers.get(question, "Theo Điều 22...")
            return httpx.Response(200, json={"message": {"id": "m2", "content": answer},
                                             "trace": {**TRACE, "conversation_id": conversation}})  # fmt: skip
        if path.startswith("/traces/") and path.endswith("/spans"):  # a user's own trace
            return httpx.Response(200, json={"trace_id": path.split("/")[2], "spans": SPANS})
        if path.startswith("/admin/prompts"):
            return self.prompt_api(request, path)
        if path == "/admin/sessions":
            return httpx.Response(200, json={"items": [SESSION_ITEM]})
        if path == "/admin/traces":
            session = request.url.params.get("conversation_id")
            return httpx.Response(200, json={"items": [ITEM] if session in (None, SESSION) else []})
        if path == "/admin/traces/t1":
            return httpx.Response(200, json={**ITEM, "spans": SPANS})
        if path.startswith("/admin/traces/"):
            return httpx.Response(404, json={"detail": "not found"})
        return httpx.Response(500)

    def prompt_api(self, request: httpx.Request, path: str) -> httpx.Response:
        """/admin/prompts like the backend: two prompts, versions kept in `self.prompt_versions`."""
        if path == "/admin/prompts":
            items = []
            for key, default in PROMPT_DEFAULTS.items():
                active = next((v for v in self.prompt_versions.get(key, []) if v["active"]), None)
                items.append({"key": key, "agent": key.split(".")[0].title(), "title": f"Prompt {key}",
                              "description": "mô tả", "default": default, "active": active})  # fmt: skip
            return httpx.Response(200, json={"items": items})
        key, rest = path.split("/")[3], path.split("/")[4:]
        if key not in PROMPT_DEFAULTS:
            return httpx.Response(404, json={"detail": "not found"})
        versions = self.prompt_versions.setdefault(key, [])
        if rest == ["versions"] and request.method == "GET":
            return httpx.Response(200, json={"items": sorted(versions, key=lambda v: -v["version"])})
        if rest == ["versions"]:
            body = json.loads(request.content)
            if "CANARY" in body["text"]:
                return httpx.Response(422, json={"detail": "the canary is added by code; leave it out of the prompt"})
            for v in versions:
                v["active"] = False
            saved = {"key": key, "version": len(versions) + 1, "text": body["text"], "author": body["author"],
                     "created_at": "2026-12-01T10:00:00Z", "active": True}  # fmt: skip
            versions.append(saved)
            return httpx.Response(201, json=saved)
        if rest == ["active"]:
            version = json.loads(request.content)["version"]
            if version is not None and all(v["version"] != version for v in versions):
                return httpx.Response(404, json={"detail": "not found"})
            for v in versions:
                v["active"] = v["version"] == version
            return httpx.Response(204)
        return httpx.Response(500)

    def transport(self) -> httpx.MockTransport:
        return httpx.MockTransport(self.handle)


def signed_in(app) -> TestClient:
    """A client of the console `app` (its Settings with password=PASSWORD) after signing in as `admin`."""
    client = TestClient(app)
    signed = client.post("/login", data={"username": "admin", "password": PASSWORD}, follow_redirects=False)
    assert signed.status_code == 303, signed.text
    return client
