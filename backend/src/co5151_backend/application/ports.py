"""Interfaces the application needs from the outside world. Adapters in `infrastructure/` implement them.

Use cases and agents only see these: swapping SQLite for PostgreSQL, the MCP transport, or the LLM provider never
changes them.
"""

from collections.abc import Awaitable, Callable, Sequence
from dataclasses import dataclass
from typing import Any, Protocol

from co5151_contracts import ToolResult

from ..domain.conversation import ChatSettings, Conversation, ConversationPage, Feedback, Message
from ..domain.evidence import Action
from ..domain.principal import Account, Principal
from ..domain.prompts import PromptVersion
from ..domain.trace import SessionRecord, Span, Trace, TraceRecord
from .events import AnswerEvent

# Persistence ---------------------------------------------------------------------------------------------------


class ConversationRepository(Protocol):
    async def create(self, conversation: Conversation) -> Conversation:
        """Insert it, or return the stored one if a conversation with that id and owner already exists.

        Raises NotFound when the id belongs to another owner."""

    async def get(self, conversation_id: str, owner_id: str) -> Conversation | None:
        """With its messages, oldest first."""

    async def list_by_owner(
        self, owner_id: str, *, limit: int = 20, cursor: str | None = None, search: str | None = None
    ) -> ConversationPage:
        """Most recently active first; `cursor` is the `next_cursor` of the previous page."""

    async def update(
        self, conversation_id: str, owner_id: str, *, title: str | None = None, settings: ChatSettings | None = None
    ) -> Conversation | None: ...

    async def delete(self, conversation_id: str, owner_id: str) -> bool: ...

    async def add_message(self, message: Message) -> None:
        """Append a message to an existing conversation and mark the conversation active."""

    async def recent_messages(self, conversation_id: str, limit: int) -> list[Message]:
        """The last `limit` messages, oldest first."""

    async def set_feedback(self, message_id: str, owner_id: str, feedback: Feedback | None) -> bool:
        """Replace (or with None remove) the feedback on an assistant message of `owner_id`."""


class TraceRepository(Protocol):
    async def save(self, trace: Trace, spans: Sequence[Span] = ()) -> None:
        """The trace and its spans, together; saving a trace again replaces its spans."""

    async def get(self, trace_id: str, owner_id: str) -> Trace | None: ...

    async def spans(self, trace_id: str, owner_id: str) -> list[Span] | None:
        """In the order they started; None when `owner_id` has no such trace."""


class TraceLog(Protocol):
    """Every user's traces, for the operator console only (the admin API). Never used to answer a user."""

    async def recent(self, *, conversation_id: str | None = None, limit: int = 50) -> list[TraceRecord]:
        """Newest first, without spans; only the traces of `conversation_id` when it is given."""

    async def find(self, trace_id: str) -> TraceRecord | None:
        """With its spans."""

    async def sessions(self, *, limit: int = 50) -> list[SessionRecord]:
        """Every user's conversations, most recently active first, with their number of traces."""


class PromptStore(Protocol):
    """Saved versions of the prompts the operators tune on the console (`usecases/prompts.CATALOG`)."""

    async def active(self) -> list[PromptVersion]:
        """The active version of each key that has one."""

    async def versions(self, key: str) -> list[PromptVersion]:
        """Every saved version of `key`, newest first."""

    async def save(self, key: str, text: str, author: str) -> PromptVersion:
        """A new version, numbered after the last one, and made the active one."""

    async def activate(self, key: str, version: int | None) -> bool:
        """Make `version` the active one; None: no version active (the default in code). False: no such version."""


# Identity ------------------------------------------------------------------------------------------------------


class AccountDirectory(Protocol):
    """The identity provider (university SSO; here the demo account table)."""

    def authenticate(self, username: str, password: str) -> Account | None: ...

    def get(self, username: str) -> Account | None: ...


class AccessTokens(Protocol):
    """Tokens the backend gives its clients (the frontend)."""

    def issue(self, principal: Principal) -> tuple[str, int]:
        """The token and its lifetime in seconds."""

    def verify(self, token: str) -> Principal:
        """Raises Unauthenticated."""


class StudentTokenIssuer(Protocol):
    """Short-lived Student Record tokens, signed for one request and never sent to the client."""

    def issue(self, account: Account) -> str: ...


# Tools (MCP) ---------------------------------------------------------------------------------------------------


class StudentRecordGateway(Protocol):
    async def call(self, tool: str, token: str, args: dict[str, Any] | None = None) -> ToolResult:
        """Never raises: transport failures come back as an INTERNAL error result."""


class RegulationGateway(Protocol):
    async def call(self, tool: str, args: dict[str, Any]) -> ToolResult:
        """Never raises: transport failures come back as an INTERNAL error result."""


# LLM -----------------------------------------------------------------------------------------------------------


@dataclass(frozen=True)
class ChatTurn:
    role: str  # user | assistant
    content: str


@dataclass(frozen=True)
class Completion:
    text: str
    input_tokens: int = 0
    output_tokens: int = 0


class ChatModel(Protocol):
    provider: str
    model: str

    async def complete(
        self,
        prompt: str,
        *,
        system: str,
        history: Sequence[ChatTurn] = (),
        max_output_tokens: int,
        json_schema: dict[str, Any] | None = None,
    ) -> Completion:
        """One call. `json_schema` asks for structured output when the provider supports it. Raises LLMError."""


class ChatModels(Protocol):
    """The LLMs this server has keys for."""

    def providers(self) -> list[str]: ...

    def default_provider(self) -> str: ...

    def models(self, provider: str) -> list[str]:
        """The models users may pick for that provider, the default first; empty for an unknown provider."""

    def create(self, provider: str | None, model: str | None) -> ChatModel | None:
        """None when that provider has no key; raises InvalidRequest for an unknown provider. Any model name works:
        the list only limits what users pick (server settings such as VERIFIER_LLM_MODEL are not limited)."""


class ActionRouter(Protocol):
    """Picks the Advisor's next step when the rules cannot (an LLM or the Laya decision engine)."""

    name: str

    async def route(
        self, question: str, state: dict[str, bool], choices: list[Action], history: Sequence["ChatTurn"] = ()
    ) -> "Routed":
        """Never raises: a failed call comes back with `action=None` and `error` set. A router that reads the
        conversation (`history`) may also rewrite the question (`standalone_question`, `regulation_query`) and word
        a clarifying question; one that does not leaves them None."""


@dataclass(frozen=True)
class Routed:
    action: Action | None
    input_tokens: int = 0
    output_tokens: int = 0
    error: str | None = None
    standalone_question: str | None = None  # the question with what it refers to filled in from the conversation
    regulation_query: str | None = None  # a short search phrase for the regulations
    clarify_question: str | None = None  # with CLARIFY: what to ask the student


# Streaming -----------------------------------------------------------------------------------------------------

EventSink = Callable[[AnswerEvent], Awaitable[None]]
