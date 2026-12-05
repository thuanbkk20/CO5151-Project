"""Asks the backend over its public API, exactly like the chat app: so an evaluation run tests the whole system
(API, MCP servers, LLM) and its traces land in the backend's database, where the Traces page shows them."""

import uuid
from typing import Any

import httpx

from ..ports import AgentAnswer, BackendError

GUEST = "khach"
# One answer may take several LLM calls (plan, write, verify, rewrite)
TIMEOUT = httpx.Timeout(10.0, read=180.0)


class HttpChat:
    """One conversation of one user: signs in and opens the conversation on the first question, then asks every
    question in it. Reads the spans of each answer too (tokens per role, for the cost)."""

    def __init__(self, http: httpx.Client, password: str, user: str, title: str | None = None):
        self._http = http
        self._password = password
        self._user = user
        self._title = title
        self._auth: dict[str, str] | None = None
        self.id: str | None = None

    def ask(self, question: str, *, spans: bool = True) -> AgentAnswer:
        try:
            return self._ask(question, spans)
        except httpx.HTTPError as e:
            return AgentAnswer("", None, f"backend: {type(e).__name__}: {e}")

    def _open(self) -> str | None:
        """Sign in and open the conversation; the error, if any."""
        login = self._http.post("/auth/login", json={"username": self._user, "password": self._password})
        if login.status_code != 200:
            return f"đăng nhập {self._user} thất bại ({login.status_code})"
        self._auth = {"Authorization": f"Bearer {login.json()['access_token']}"}
        conversation_id = str(uuid.uuid4())
        body = {"id": conversation_id, **({"title": self._title} if self._title else {})}
        self._http.post("/conversations", json=body, headers=self._auth).raise_for_status()
        self.id = conversation_id
        return None

    def _ask(self, question: str, spans: bool) -> AgentAnswer:
        if self.id is None and (error := self._open()):
            return AgentAnswer("", None, error)
        res = self._http.post(f"/conversations/{self.id}/messages", json={"content": question}, headers=self._auth)
        body = res.json() if res.headers.get("content-type", "").startswith("application/json") else {}
        if res.status_code != 200:
            trace = {"trace_id": body["trace_id"], "conversation_id": self.id} if body.get("trace_id") else None
            return AgentAnswer("", trace, f"backend {res.status_code}: {body.get('detail', res.text[:200])}")
        found = []
        if spans:
            read = self._http.get(f"/traces/{body['trace']['trace_id']}/spans", headers=self._auth)
            found = read.json()["spans"] if read.status_code == 200 else []
        return AgentAnswer(body["message"]["content"], body["trace"], spans=found)


class HttpAnswerAgent:
    def __init__(self, base_url: str, demo_password: str, transport: httpx.BaseTransport | None = None):
        self._password = demo_password
        self._http = httpx.Client(base_url=base_url, timeout=TIMEOUT, transport=transport)

    def answer(self, question: str, *, user: str | None) -> AgentAnswer:
        return HttpChat(self._http, self._password, user or GUEST).ask(question, spans=False)

    def chat(self, *, user: str, title: str) -> HttpChat:
        return HttpChat(self._http, self._password, user, title)


class HttpStudentRecords:
    """Signs in as the demo account with the demo password (as an evaluation run does) and reads `/me/record`."""

    def __init__(self, base_url: str, demo_password: str, transport: httpx.BaseTransport | None = None):
        self._password = demo_password
        self._http = httpx.Client(base_url=base_url, timeout=httpx.Timeout(10.0, read=60.0), transport=transport)

    def record(self, user: str) -> dict[str, Any] | None:
        try:
            login = self._http.post("/auth/login", json={"username": user, "password": self._password})
            if login.status_code != 200:
                raise BackendError(f"đăng nhập {user} thất bại ({login.status_code})")
            auth = {"Authorization": f"Bearer {login.json()['access_token']}"}
            res = self._http.get("/me/record", headers=auth)
        except httpx.HTTPError as e:
            raise BackendError(f"không gọi được backend: {type(e).__name__}") from e
        if res.status_code == 403:
            return None
        if res.status_code != 200:
            raise BackendError(f"backend {res.status_code} khi đọc hồ sơ {user}")
        return res.json()["tools"]
