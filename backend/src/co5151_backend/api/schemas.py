"""Request and response bodies of the API, and their mapping from the domain objects."""

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

from ..application.usecases.ask import Answer
from ..application.usecases.auth import Session
from ..application.usecases.my_record import Record
from ..application.usecases.prompts import MAX_AUTHOR_CHARS, MAX_PROMPT_CHARS, PromptView
from ..domain.conversation import ChatSettings, Conversation, ConversationPage, Message
from ..domain.evidence import Provision
from ..domain.principal import Principal
from ..domain.prompts import PromptVersion
from ..domain.trace import SessionRecord, Span, Trace, TraceRecord


class _In(BaseModel):
    model_config = ConfigDict(extra="forbid")


class LoginIn(_In):
    username: str = Field(min_length=1, max_length=64)
    password: str = Field(default="", max_length=256)


class UserOut(BaseModel):
    id: str
    role: str
    display_name: str

    @classmethod
    def of(cls, p: Principal) -> "UserOut":
        return cls(id=p.user_id, role=p.role.value, display_name=p.display_name)


class SessionOut(BaseModel):
    access_token: str
    token_type: Literal["bearer"] = "bearer"
    expires_in: int
    user: UserOut

    @classmethod
    def of(cls, s: Session) -> "SessionOut":
        return cls(access_token=s.access_token, expires_in=s.expires_in, user=UserOut.of(s.principal))


class LLMChoicesOut(BaseModel):
    providers: list[str]
    default: str
    models: dict[str, list[str]] = Field(description="Models to pick from per provider, the default first")


class SettingsBody(BaseModel):
    provider: str | None = Field(default=None, max_length=32)
    model: str | None = Field(default=None, max_length=100)

    def domain(self) -> ChatSettings:
        return ChatSettings(self.provider, self.model)


class ConversationIn(_In):
    id: str | None = Field(default=None, description="UUID chosen by the client; omit to let the server pick one")
    title: str | None = Field(default=None, max_length=255)
    settings: SettingsBody | None = None


class ConversationPatch(_In):
    title: str | None = Field(default=None, max_length=255)
    settings: SettingsBody | None = None


class FeedbackOut(BaseModel):
    value: int
    comment: str | None = None


class MessageOut(BaseModel):
    id: str
    role: str
    content: str
    created_at: datetime
    trace_id: str | None = None
    feedback: FeedbackOut | None = None

    @classmethod
    def of(cls, m: Message) -> "MessageOut":
        feedback = FeedbackOut(value=m.feedback.value, comment=m.feedback.comment) if m.feedback else None
        return cls(id=m.id, role=m.role.value, content=m.content, created_at=m.created_at, trace_id=m.trace_id,
                   feedback=feedback)  # fmt: skip


class ConversationOut(BaseModel):
    id: str
    title: str | None
    settings: SettingsBody
    created_at: datetime
    updated_at: datetime

    @classmethod
    def of(cls, c: Conversation) -> "ConversationOut":
        return cls(id=c.id, title=c.title, settings=SettingsBody(provider=c.settings.provider, model=c.settings.model),
                   created_at=c.created_at, updated_at=c.updated_at)  # fmt: skip


class ConversationDetailOut(ConversationOut):
    messages: list[MessageOut]
    questions_left: int = Field(description="Questions this conversation still accepts; 0: open a new one")

    @classmethod
    def of(cls, c: Conversation, questions_left: int) -> "ConversationDetailOut":
        return cls(**ConversationOut.of(c).model_dump(), messages=[MessageOut.of(m) for m in c.messages],
                   questions_left=questions_left)  # fmt: skip


class ConversationPageOut(BaseModel):
    items: list[ConversationOut]
    next_cursor: str | None

    @classmethod
    def of(cls, p: ConversationPage) -> "ConversationPageOut":
        return cls(items=[ConversationOut.of(c) for c in p.items], next_cursor=p.next_cursor)


class MessageIn(_In):
    content: str = Field(min_length=1, max_length=4000)


class RecordOut(BaseModel):
    """The caller's own record: what each Student Record tool returned, keyed by tool name."""

    user_id: str
    tools: dict[str, Any]

    @classmethod
    def of(cls, r: Record) -> "RecordOut":
        return cls(user_id=r.user_id, tools=r.data)


class ProvisionOut(BaseModel):
    """A provision a citation points to: source text, document, PDF pages, review state."""

    id: str
    title: str
    source: str
    pages: list[int]
    text: str
    verified: bool
    note: str | None

    @classmethod
    def of(cls, p: Provision) -> "ProvisionOut":
        return cls(**p.model_dump())


class TraceOut(BaseModel):
    trace_id: str
    conversation_id: str
    user_message_id: str | None
    answer_message_id: str | None
    outcome: str | None = Field(description="answer | clarify | refuse; null when the LLM wrote the answer")
    steps: list[str]
    tool_calls: list[str]
    citations: list[str]
    verifier_rounds: int | None
    input_tokens: int
    output_tokens: int
    latency_ms: int
    llm: str | None
    llm_error: str | None
    error: str | None

    @classmethod
    def of(cls, t: Trace) -> "TraceOut":
        return cls(trace_id=t.trace_id, conversation_id=t.conversation_id, user_message_id=t.user_message_id,
                   answer_message_id=t.answer_message_id, outcome=t.outcome.value if t.outcome else None,
                   steps=t.steps, tool_calls=t.tool_calls, citations=t.citations, verifier_rounds=t.verifier_rounds,
                   input_tokens=t.usage.input_tokens, output_tokens=t.usage.output_tokens, latency_ms=t.latency_ms,
                   llm=t.llm, llm_error=t.llm_error, error=t.error)  # fmt: skip


class SpanOut(BaseModel):
    node: str = Field(description="planner | student_record | regulation | writer | verifier")
    name: str
    input: dict[str, Any]
    output: dict[str, Any]
    start_ms: int = Field(description="from the start of the answer")
    duration_ms: int
    input_tokens: int
    output_tokens: int
    error: str | None

    @classmethod
    def of(cls, s: Span) -> "SpanOut":
        return cls(node=s.node, name=s.name, input=s.input, output=s.output, start_ms=s.start_ms,
                   duration_ms=s.duration_ms, input_tokens=s.usage.input_tokens, output_tokens=s.usage.output_tokens,
                   error=s.error)  # fmt: skip


class SpansOut(BaseModel):
    trace_id: str
    spans: list[SpanOut]


class TraceRecordOut(BaseModel):
    """A trace for the operator console: whose conversation, the question, the answer, and (detail only) spans."""

    trace: TraceOut
    owner_id: str
    question: str | None
    answer: str | None
    created_at: datetime | None
    spans: list[SpanOut]

    @classmethod
    def of(cls, r: TraceRecord) -> "TraceRecordOut":
        return cls(trace=TraceOut.of(r.trace), owner_id=r.owner_id, question=r.question, answer=r.answer,
                   created_at=r.trace.created_at, spans=[SpanOut.of(s) for s in r.spans])  # fmt: skip


class TraceListOut(BaseModel):
    items: list[TraceRecordOut]


class AdminSessionOut(BaseModel):
    """A conversation (session) for the operator console."""

    conversation_id: str
    owner_id: str
    title: str | None
    turns: int = Field(description="answers (traces) in the conversation")
    created_at: datetime
    updated_at: datetime

    @classmethod
    def of(cls, r: SessionRecord) -> "AdminSessionOut":
        return cls(conversation_id=r.conversation_id, owner_id=r.owner_id, title=r.title, turns=r.turns,
                   created_at=r.created_at, updated_at=r.updated_at)  # fmt: skip


class AdminSessionListOut(BaseModel):
    items: list[AdminSessionOut]


class PromptVersionOut(BaseModel):
    key: str
    version: int
    text: str
    author: str
    created_at: datetime
    active: bool

    @classmethod
    def of(cls, p: PromptVersion) -> "PromptVersionOut":
        return cls(key=p.key, version=p.version, text=p.text, author=p.author, created_at=p.created_at,
                   active=p.active)  # fmt: skip


class PromptOut(BaseModel):
    """A prompt operators may tune: its default in code and the active saved version (None: the default is used)."""

    key: str
    agent: str
    title: str
    description: str
    default: str
    active: PromptVersionOut | None

    @classmethod
    def of(cls, v: PromptView) -> "PromptOut":
        active = PromptVersionOut.of(v.active) if v.active else None
        return cls(key=v.spec.key, agent=v.spec.agent, title=v.spec.title, description=v.spec.description,
                   default=v.spec.default, active=active)  # fmt: skip


class PromptListOut(BaseModel):
    items: list[PromptOut]


class PromptVersionListOut(BaseModel):
    items: list[PromptVersionOut]


class PromptIn(_In):
    text: str = Field(min_length=1, max_length=MAX_PROMPT_CHARS)
    author: str = Field(default="operator", max_length=MAX_AUTHOR_CHARS)


class ActivePromptIn(_In):
    version: int | None = Field(description="the version to use; null: back to the default in code")


class AnswerOut(BaseModel):
    message: MessageOut
    trace: TraceOut
    questions_left: int = Field(description="Questions this conversation still accepts after this one")

    @classmethod
    def of(cls, a: Answer) -> "AnswerOut":
        return cls(message=MessageOut.of(a.message), trace=TraceOut.of(a.trace), questions_left=a.questions_left)


class FeedbackIn(_In):
    value: Literal[0, 1]
    comment: str | None = Field(default=None, max_length=2000)


class ErrorOut(BaseModel):
    detail: str
    trace_id: str | None = None
