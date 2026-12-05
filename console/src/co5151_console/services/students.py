"""The demo accounts the test conversations sign in with, and each one's record as the Student Record MCP returns it,
summarised for the page: so a reviewer sees what a question is asked against. No LLM."""

from dataclasses import dataclass, field
from typing import Any

from co5151_eval.conversations import load_conversations, load_extra_conversations

from ..ports import BackendError, ConversationSetStore, StudentRecords


@dataclass(frozen=True)
class StudentCard:
    user: str
    tools: dict[str, Any] | None = None  # None: an account without a record (advisor), or `error`
    error: str = ""
    conversations: list[str] = field(default_factory=list)  # ids of the test conversations that sign in as `user`

    @property
    def advisor(self) -> bool:
        return self.tools is None and not self.error

    def _tool(self, name: str) -> dict[str, Any]:
        return (self.tools or {}).get(name) or {}

    @property
    def profile(self) -> dict[str, Any]:
        return self._tool("get_my_profile")

    @property
    def summary(self) -> dict[str, Any]:
        return self._tool("get_my_academic_summary")

    @property
    def semesters(self) -> list[dict[str, Any]]:
        return self._tool("get_my_semester_summary").get("semesters") or []

    @property
    def decisions(self) -> list[dict[str, Any]]:
        return self._tool("get_my_academic_decisions").get("decisions") or []

    @property
    def courses(self) -> list[dict[str, Any]]:
        return self._tool("get_my_transcript").get("courses") or []

    @property
    def failed(self) -> list[dict[str, Any]]:
        """Courses not passed (F, or GDTC "HT"), in transcript order."""
        return [c for c in self.courses if c.get("passed") is False]


class StudentProfiles:
    def __init__(self, records: StudentRecords, conversation_sets: ConversationSetStore):
        self._records = records
        self._sets = conversation_sets

    def usage(self) -> dict[str, list[str]]:
        """Account → ids of the conversations that use it: the bundled test sets and those imported on the console."""
        conversations = [*load_conversations(), *load_extra_conversations()]
        for summary in self._sets.list_conversation_sets():
            found = self._sets.get_conversation_set(summary.id)
            conversations += found.conversations if found else []
        used: dict[str, list[str]] = {}
        for c in conversations:
            if c.user and c.id not in used.setdefault(c.user, []):
                used[c.user].append(c.id)
        # students first (sv…), then advisors
        return {
            user: sorted(ids) for user, ids in sorted(used.items(), key=lambda kv: (not kv[0].startswith("sv"), kv[0]))
        }

    def card(self, user: str, conversations: list[str] | None = None) -> StudentCard:
        try:
            tools = self._records.record(user)
        except BackendError as e:
            return StudentCard(user, error=str(e), conversations=conversations or [])
        return StudentCard(user, tools=tools, conversations=conversations or [])

    def cards(self) -> list[StudentCard]:
        return [self.card(user, ids) for user, ids in self.usage().items()]
