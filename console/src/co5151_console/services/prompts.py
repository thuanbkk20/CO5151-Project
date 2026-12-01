"""Prompts page: the prompts of the Advisor, the router and the Verifier, kept by the backend as versions.

Saving makes a new version and uses it at once: the next chat turn reads it. Every old version stays, to compare with
the default in code and to go back to.
"""

import difflib
from dataclasses import dataclass, field
from typing import Any

from ..models import InvalidInput
from ..ports import BackendAdmin

MAX_CHARS = 8000  # the backend's limit (MAX_PROMPT_CHARS)


@dataclass(frozen=True)
class DiffLine:
    kind: str  # add | del | same | hunk
    text: str


@dataclass(frozen=True)
class PromptVersionRow:
    version: int
    author: str
    saved_at: str
    active: bool
    text: str
    diff: list[DiffLine] = field(default_factory=list)  # against the default in code


@dataclass(frozen=True)
class PromptCard:
    key: str
    agent: str
    title: str
    description: str
    default: str
    text: str  # what the next turn uses: the active version, or the default
    version: int | None  # None: the default
    author: str | None
    saved_at: str | None

    @property
    def is_default(self) -> bool:
        return self.version is None


def _time(value: str | None) -> str:
    return (value or "")[:19].replace("T", " ")


def _card(item: dict[str, Any]) -> PromptCard:
    active = item.get("active") or None
    return PromptCard(
        key=item["key"],
        agent=item["agent"],
        title=item["title"],
        description=item["description"],
        default=item["default"],
        text=active["text"] if active else item["default"],
        version=active["version"] if active else None,
        author=active["author"] if active else None,
        saved_at=_time(active["created_at"]) if active else None,
    )


def diff(default: str, text: str) -> list[DiffLine]:
    """Line diff of `text` against the default; empty when they are the same."""
    lines = list(difflib.unified_diff(default.splitlines(), text.splitlines(), lineterm="", n=2))[2:]
    kinds = {"+": "add", "-": "del", "@": "hunk"}
    return [DiffLine(kinds.get(line[:1], "same"), line[1:] if line[:1] in "+- " else line) for line in lines]


class PromptEditor:
    def __init__(self, admin: BackendAdmin):
        self._admin = admin

    def all(self) -> list[PromptCard]:
        """Raises BackendError."""
        return [_card(item) for item in self._admin.prompts()]

    def detail(self, key: str) -> tuple[PromptCard, list[PromptVersionRow]] | None:
        """Raises BackendError."""
        card = next((c for c in self.all() if c.key == key), None)
        versions = self._admin.prompt_versions(key) if card else None
        if card is None or versions is None:
            return None
        rows = [PromptVersionRow(v["version"], v["author"], _time(v["created_at"]), v["active"], v["text"],
                                 diff(card.default, v["text"])) for v in versions]  # fmt: skip
        return card, rows

    def save(self, key: str, text: str, author: str) -> int:
        """The new version, now active. Raises InvalidInput, BackendError."""
        text = text.replace("\r\n", "\n").strip()
        if not text:
            raise InvalidInput("Prompt không được để trống.")
        if len(text) > MAX_CHARS:
            raise InvalidInput(f"Prompt dài {len(text)} ký tự, tối đa {MAX_CHARS}.")
        return self._admin.save_prompt(key, text, author)["version"]

    def activate(self, key: str, version: int | None) -> None:
        """Raises BackendError."""
        self._admin.activate_prompt(key, version)
