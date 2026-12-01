"""Sign-in of the operator account (CONSOLE_USERNAME / CONSOLE_PASSWORD from `.env`): a session cookie signed with
HMAC-SHA256, required by every page except the sign-in page, static files and the health check.

On the VM the console is on the Internet (behind Caddy, `/console`), so failed sign-ins are throttled per client
address: after MAX_FAILURES in FAILURE_WINDOW seconds, that address waits until the oldest failure expires.
"""

import base64
import binascii
import hashlib
import hmac
import json
import secrets
import time
from collections import deque
from typing import Annotated
from urllib.parse import quote

from fastapi import APIRouter, FastAPI, Form, Query, Request
from fastapi.responses import HTMLResponse, RedirectResponse

from .render import base, redirect, render, route_path

COOKIE = "co5151_console_session"
SESSION_SECONDS = 12 * 3600
OPEN_PATHS = ("/login", "/healthz")
MAX_FAILURES = 5
FAILURE_WINDOW = 15 * 60
LOCAL = ("127.0.0.1", "::1")


def _b64(b: bytes) -> str:
    return base64.urlsafe_b64encode(b).decode().rstrip("=")


class Sessions:
    """Checks the operator's password and issues / reads session cookies.

    The signing key is random per process, so restarting the console signs everyone out. No password set = nobody
    can sign in (closed, not open).
    """

    def __init__(self, username: str, password: str | None, ttl: int = SESSION_SECONDS, key: bytes | None = None):
        self.username = username
        self._password = password or None
        self.ttl = ttl
        self._key = key or secrets.token_bytes(32)

    @property
    def enabled(self) -> bool:
        return self._password is not None

    def check(self, username: str, password: str) -> bool:
        if self._password is None:
            return False
        same_user = hmac.compare_digest(username.encode(), self.username.encode())
        same_password = hmac.compare_digest(password.encode(), self._password.encode())
        return same_user and same_password

    def _sign(self, payload: str) -> str:
        return _b64(hmac.new(self._key, payload.encode(), hashlib.sha256).digest())

    def issue(self, now: float | None = None) -> str:
        exp = int(time.time() if now is None else now) + self.ttl
        payload = _b64(json.dumps({"sub": self.username, "exp": exp}).encode())
        return f"{payload}.{self._sign(payload)}"

    def user(self, cookie: str | None, now: float | None = None) -> str | None:
        """The signed-in username, or None for a missing, forged or expired cookie."""
        if not cookie or cookie.count(".") != 1:
            return None
        payload, sig = cookie.split(".")
        if not hmac.compare_digest(self._sign(payload), sig):
            return None
        try:
            claims = json.loads(base64.urlsafe_b64decode(payload + "=" * (-len(payload) % 4)))
            sub, exp = claims["sub"], int(claims["exp"])
        except (binascii.Error, ValueError, TypeError, KeyError):
            return None
        return sub if exp > (time.time() if now is None else now) else None


class LoginThrottle:
    """Failed sign-ins per client address, in memory (one console process)."""

    def __init__(self, max_failures: int = MAX_FAILURES, window: int = FAILURE_WINDOW):
        self.max_failures = max_failures
        self.window = window
        self._failures: dict[str, deque[float]] = {}

    def _recent(self, client: str, now: float) -> deque[float]:
        failures = self._failures.setdefault(client, deque())
        while failures and failures[0] <= now - self.window:
            failures.popleft()
        return failures

    def wait(self, client: str, now: float | None = None) -> int:
        """Seconds `client` must wait before trying again; 0 = may try."""
        now = time.time() if now is None else now
        failures = self._recent(client, now)
        return int(failures[0] + self.window - now) + 1 if len(failures) >= self.max_failures else 0

    def failed(self, client: str, now: float | None = None) -> None:
        now = time.time() if now is None else now
        self._recent(client, now).append(now)

    def succeeded(self, client: str) -> None:
        self._failures.pop(client, None)


def client_address(request: Request) -> str:
    """The client's address; behind the local reverse proxy, the one it forwarded (Caddy sets X-Forwarded-For)."""
    peer = request.client.host if request.client else "?"
    forwarded = request.headers.get("x-forwarded-for", "")
    return forwarded.split(",")[-1].strip() or peer if peer in LOCAL and forwarded else peer


def safe_next(target: str) -> str:
    """Only a path of this console: never `//other.host` or a full URL (open redirect)."""
    return target if target.startswith("/") and not target.startswith(("//", "/\\")) else "/"


def install(app: FastAPI, sessions: Sessions, throttle: LoginThrottle | None = None) -> None:
    """Put every page behind the sign-in and add the /login and /logout routes."""
    app.state.sessions = sessions
    app.state.throttle = throttle or LoginThrottle()

    @app.middleware("http")
    async def require_sign_in(request: Request, call_next):
        path = route_path(request)
        if path in OPEN_PATHS or path.startswith("/static/"):
            return await call_next(request)
        user = sessions.user(request.cookies.get(COOKIE))
        if user is None:
            if request.query_params.get("panel"):  # content fetched into the side panel: no redirect to a page
                return HTMLResponse('<div class="notice error">Phiên đăng nhập đã hết. '
                                    f'<a href="{base(request)}/login">Đăng nhập lại</a></div>',
                                    status_code=401)  # fmt: skip
            target = path + (f"?{request.url.query}" if request.url.query else "")
            back = target if request.method == "GET" else "/"
            return RedirectResponse(f"{base(request)}/login?next={quote(back, safe='')}", status_code=303)
        request.state.user = user
        return await call_next(request)

    app.include_router(router)


router = APIRouter()


def _sessions(request: Request) -> Sessions:
    return request.app.state.sessions


@router.get("/login")
def login_page(request: Request, target: Annotated[str, Query(alias="next")] = "/"):
    return render(request, "login.html", target=safe_next(target), enabled=_sessions(request).enabled,
                  username="", error="")  # fmt: skip


@router.post("/login")
def login(
    request: Request,
    username: Annotated[str, Form()] = "",
    password: Annotated[str, Form()] = "",
    target: Annotated[str, Form(alias="next")] = "/",
):
    sessions, throttle, client = _sessions(request), request.app.state.throttle, client_address(request)
    page = {"target": safe_next(target), "enabled": sessions.enabled, "username": username}
    if wait := throttle.wait(client):
        minutes = -(-wait // 60)
        return render(request, "login.html", status_code=429, **page,
                      error=f"Sai quá {throttle.max_failures} lần. Thử lại sau khoảng {minutes} phút.")  # fmt: skip
    if not sessions.check(username, password):
        throttle.failed(client)
        return render(request, "login.html", status_code=401, **page, error="Sai tên đăng nhập hoặc mật khẩu.")
    throttle.succeeded(client)
    response = redirect(request, safe_next(target))
    response.set_cookie(COOKIE, sessions.issue(), max_age=sessions.ttl, path=base(request) or "/", httponly=True,
                        samesite="lax", secure=_https(request))  # fmt: skip
    return response


def _https(request: Request) -> bool:
    """Behind Caddy the console sees plain HTTP; the proxy says the browser used HTTPS."""
    return request.url.scheme == "https" or request.headers.get("x-forwarded-proto") == "https"


@router.post("/logout")
def logout(request: Request):
    response = redirect(request, "/login")
    response.delete_cookie(COOKIE, path=base(request) or "/")
    return response
