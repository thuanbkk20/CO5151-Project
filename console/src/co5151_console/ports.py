"""Interfaces the console's services need from the outside world. Adapters in `adapters/` implement them.

Services only see these: the backend's HTTP API or the SQLite file can change without touching a service.
"""

from dataclasses import dataclass, field
from typing import Any, Protocol

from co5151_eval.conversations import Conversation
from co5151_eval.runner import Record
from co5151_eval.tasks import Task

from .models import (
    ConversationSet,
    ConversationSetSummary,
    QuestionSet,
    QuestionSetSummary,
    Run,
    RunResult,
    TurnResult,
    TurnReview,
)


class BackendError(Exception):
    """The backend could not be reached or refused the request; `str(e)` is safe to show on a page."""


class BackendAdmin(Protocol):
    """The backend's admin API (`/admin/*`), signed with BACKEND_ADMIN_TOKEN. Values are the API's JSON."""

    def traces(self, *, conversation_id: str | None = None, limit: int = 50) -> list[dict[str, Any]]:
        """Newest first: `{trace, owner_id, question, answer, created_at, spans: []}`. Raises BackendError."""

    def trace(self, trace_id: str) -> dict[str, Any] | None:
        """The same item with its spans, or None when there is no such trace. Raises BackendError."""

    def sessions(self, *, limit: int = 50) -> list[dict[str, Any]]:
        """Conversations, most recently active first: `{conversation_id, owner_id, title, turns, created_at,
        updated_at}`. Raises BackendError."""

    def prompts(self) -> list[dict[str, Any]]:
        """The prompts operators may tune: `{key, agent, title, description, default, active: {version, text, author,
        created_at, active} | None}`. Raises BackendError."""

    def prompt_versions(self, key: str) -> list[dict[str, Any]] | None:
        """Every saved version of `key`, newest first; None for an unknown key. Raises BackendError."""

    def save_prompt(self, key: str, text: str, author: str) -> dict[str, Any]:
        """The new active version. Raises BackendError (a refused text: its reason)."""

    def activate_prompt(self, key: str, version: int | None) -> None:
        """`version` None: back to the default in code. Raises BackendError."""


class StudentRecords(Protocol):
    """A demo account's own academic record, read through the backend signed in as that account (`GET /me/record`),
    so the Student Record MCP decides what is shown, as in the chat."""

    def record(self, user: str) -> dict[str, Any] | None:
        """What each Student Record tool returned, keyed by tool name; None for an account without a record (an
        advisor). Raises BackendError."""


class QuestionSetStore(Protocol):
    def list_sets(self) -> list[QuestionSetSummary]:
        """Newest first."""

    def get_set(self, set_id: int) -> QuestionSet | None:
        """With its tasks in the order they were added."""

    def create_set(self, name: str, tasks: list[Task] = ()) -> int:
        """Raises InvalidInput when the name is taken."""

    def delete_set(self, set_id: int) -> None: ...

    def save_task(self, set_id: int, task: Task) -> None:
        """Add the task, or replace the task with the same id."""

    def delete_task(self, set_id: int, task_id: str) -> None: ...


class ConversationSetStore(Protocol):
    def list_conversation_sets(self) -> list[ConversationSetSummary]:
        """Newest first."""

    def get_conversation_set(self, set_id: int) -> ConversationSet | None:
        """With its conversations in the order they were imported."""

    def create_conversation_set(self, name: str, conversations: list[Conversation]) -> int:
        """Raises InvalidInput when the name is taken."""

    def delete_conversation_set(self, set_id: int) -> None: ...

    def replace_conversations(self, set_id: int, conversations: list[Conversation]) -> None:
        """The set's conversations become `conversations` (name and id kept)."""


@dataclass(frozen=True)
class AgentAnswer:
    """One answer of the backend: the text, its trace (the API's TraceOut JSON) and spans (SpanOut JSON, empty when
    not read), or the error."""

    text: str
    trace: dict[str, Any] | None
    error: str | None = None
    spans: list[dict[str, Any]] = field(default_factory=list)


class Chat(Protocol):
    """One conversation of one user on the backend; every question goes into it, after the earlier ones."""

    id: str | None  # the backend's conversation id once it is open

    def ask(self, question: str) -> AgentAnswer:
        """Never raises: failures (sign-in, opening the conversation, the answer) come back in `error`."""


class AnswerAgent(Protocol):
    """Asks the backend as a user would: sign in, open a conversation, ask."""

    def answer(self, question: str, *, user: str | None) -> AgentAnswer:
        """One question in a new conversation. `user`: a demo account, or None for a guest. Never raises: failures
        come back in `error`."""

    def chat(self, *, user: str, title: str) -> Chat:
        """A new conversation titled `title` (the Sessions page shows it), opened on the first question."""


class RunStore(Protocol):
    def create_run(self, set_name: str, total: int) -> int: ...

    def add_result(self, run_id: int, task_id: str, question: str, trace_id: str | None, record: Record) -> None: ...

    def finish_run(self, run_id: int, status: str, error: str | None = None) -> None: ...

    def interrupt_running(self) -> None:
        """Runs left `running` by a console that stopped: mark them `interrupted`."""

    def list_runs(self) -> list[Run]:
        """Newest first."""

    def get_run(self, run_id: int) -> Run | None: ...

    def results(self, run_id: int) -> list[RunResult]:
        """In the order the tasks ran."""

    def create_conversation_run(self, set_name: str, total: int, repeats: int, commit: str | None) -> int:
        """`total`: scored turns of every repeat."""

    def add_turn_result(self, run_id: int, result: TurnResult) -> None: ...

    def turn_results(self, run_id: int) -> list[TurnResult]:
        """In the order the turns ran."""

    def create_rescored_run(self, source: Run, results: list[TurnResult]) -> int:
        """A finished conversation run holding `results` (the turns of `source` graded again, same positions), with
        the reviews of `source` copied."""

    def reviews(self, run_id: int) -> dict[int, TurnReview]:
        """By position."""

    def save_review(self, review: TurnReview) -> None:
        """Add, or replace the review of the same turn."""

    def delete_review(self, run_id: int, position: int) -> None: ...
