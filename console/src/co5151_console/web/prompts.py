"""Prompt pages: every prompt the backend lets operators tune, and one prompt with its editor and its versions."""

from fastapi import APIRouter, Form, Request

from ..models import InvalidInput
from ..ports import BackendError
from ..services.prompts import MAX_CHARS
from .render import container, redirect, render

router = APIRouter(prefix="/prompts")
AGENTS = ("Advisor", "Router", "Verifier")


@router.get("")
def prompts(request: Request):
    cards, error = [], None
    try:
        cards = container(request).prompts.all()
    except BackendError as e:
        error = str(e)
    groups = [(agent, [c for c in cards if c.agent == agent]) for agent in AGENTS]
    groups += [(c.agent, [c]) for c in cards if c.agent not in AGENTS]
    return render(request, "prompts.html", groups=[g for g in groups if g[1]], error=error)


def _page(request: Request, key: str, status_code: int = 200, error: str | None = None, draft: str | None = None,
          saved: str | None = None):  # fmt: skip
    try:
        found = container(request).prompts.detail(key)
    except BackendError as e:
        return render(request, "message.html", status_code=502, title="Không đọc được prompt", detail=str(e),
                      back="/prompts")  # fmt: skip
    if found is None:
        return render(request, "message.html", status_code=404, title="Không có prompt này", back="/prompts")
    card, versions = found
    return render(request, "prompt.html", status_code=status_code, card=card, versions=versions, error=error,
                  draft=card.text if draft is None else draft, saved=saved, max_chars=MAX_CHARS)  # fmt: skip


@router.get("/{key}")
def prompt(request: Request, key: str, saved: str = ""):
    return _page(request, key, saved=saved or None)


@router.post("/{key}")
def save(request: Request, key: str, text: str = Form("")):
    author = getattr(request.state, "user", None) or "operator"
    try:
        version = container(request).prompts.save(key, text, author)
    except (InvalidInput, BackendError) as e:
        return _page(request, key, status_code=422, error=str(e), draft=text)
    return redirect(request, f"/prompts/{key}?saved=v{version}")


@router.post("/{key}/active")
def activate(request: Request, key: str, version: str = Form("default")):
    """`version`: a saved version number, or `default` for the text in code."""
    try:
        chosen = None if version == "default" else int(version)
        container(request).prompts.activate(key, chosen)
    except (ValueError, BackendError) as e:
        return _page(request, key, status_code=422, error=f"Không đổi được phiên bản: {e}")
    return redirect(request, f"/prompts/{key}?saved={'default' if chosen is None else f'v{chosen}'}")
