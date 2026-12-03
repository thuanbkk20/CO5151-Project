"""What the console keeps: question sets of evaluation tasks (the `co5151_eval` Task model), conversation sets (the
`co5151_eval` Conversation model: multi-turn, scored turn by turn) and evaluation runs (one `co5151_eval` Record per
task, or one TurnRecord per turn, so the metrics are the same as `co5151-eval run`)."""

from dataclasses import dataclass, field

from co5151_eval.conversation_runner import TurnRecord
from co5151_eval.conversations import Conversation
from co5151_eval.runner import Record
from co5151_eval.tasks import Task


class InvalidInput(ValueError):
    """A form value the console cannot accept; `str(e)` is shown next to the form."""


@dataclass(frozen=True)
class QuestionSetSummary:
    id: int
    name: str
    size: int
    created_at: str


@dataclass(frozen=True)
class QuestionSet:
    id: int
    name: str
    created_at: str
    tasks: list[Task] = field(default_factory=list)

    def task(self, task_id: str) -> Task | None:
        return next((t for t in self.tasks if t.id == task_id), None)


@dataclass(frozen=True)
class ConversationSetSummary:
    id: int
    name: str
    conversations: int
    turns: int  # scored turns (prefilled turns are not scored)
    created_at: str


@dataclass(frozen=True)
class ConversationSet:
    id: int
    name: str
    created_at: str
    conversations: list[Conversation] = field(default_factory=list)

    @property
    def turns(self) -> int:
        return sum(len(c.turns) for c in self.conversations)


@dataclass(frozen=True)
class Run:
    id: int
    set_name: str
    status: str  # running | done | failed | interrupted
    total: int
    done: int
    created_at: str
    finished_at: str | None = None
    error: str | None = None
    kind: str = "tasks"  # tasks | conversations
    repeats: int = 1  # conversations: each conversation is run this many times (seed 0, 1, ...)
    commit: str | None = None  # conversations: the console's code (git), recorded when the run starts


@dataclass(frozen=True)
class RunResult:
    task_id: str
    question: str
    trace_id: str | None
    record: Record


@dataclass(frozen=True)
class TurnResult:
    """One scored turn of a conversation run: the TurnRecord of `co5151_eval`, its trace and the backend
    conversation it was asked in (the console's Sessions page shows that conversation)."""

    question: str
    trace_id: str | None
    chat_id: str | None
    record: TurnRecord
