"""Prompts the operators tune on the console: saved versions, and the texts one answer is written with."""

from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import datetime


@dataclass(frozen=True)
class PromptVersion:
    """One saved text of a prompt. At most one version of a key is active; none active means the default in code."""

    key: str
    version: int
    text: str
    author: str
    created_at: datetime
    active: bool = False


@dataclass(frozen=True)
class PromptSet:
    """The prompt texts of one answer: the active versions, read once when the turn starts. A key without a saved
    version uses the default its agent passes to `get`, so an empty set is the prompts in code."""

    texts: Mapping[str, str] = field(default_factory=dict)
    versions: Mapping[str, int] = field(default_factory=dict)

    @classmethod
    def of(cls, active: list[PromptVersion]) -> "PromptSet":
        return cls({p.key: p.text for p in active}, {p.key: p.version for p in active})

    def get(self, key: str, default: str) -> str:
        return self.texts.get(key) or default

    def label(self, *keys: str) -> dict[str, str]:
        """Which version each key used, for the spans: `v3`, or `default` for the text in code."""
        return {key: f"v{self.versions[key]}" if key in self.versions else "default" for key in keys}


DEFAULT_PROMPTS = PromptSet()
