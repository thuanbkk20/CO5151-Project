from typing import Protocol, runtime_checkable

from pydantic import BaseModel, ConfigDict, Field

from .tasks import Outcome


class Usage(BaseModel):
    model_config = ConfigDict(extra="forbid")

    input_tokens: int = 0
    output_tokens: int = 0

    @property
    def total(self) -> int:
        return self.input_tokens + self.output_tokens


class RoleUsage(BaseModel):
    """Tokens of the LLM calls of one role (router, writer, judge) on one model, in one answer."""

    model_config = ConfigDict(extra="forbid")

    role: str
    model: str  # provider/model
    input_tokens: int = 0
    output_tokens: int = 0


class AgentResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    text: str
    outcome: Outcome | None = None
    citations: list[str] = Field(default_factory=list)
    tool_calls: list[str] = Field(default_factory=list)
    usage: Usage = Field(default_factory=Usage)
    usage_by_role: list[RoleUsage] = Field(default_factory=list)  # empty: the agent does not report it
    verifier_rounds: int | None = None
    # An LLM call of the answer failed and the agent fell back (rules, a template): the answer is not the system's
    # normal one, e.g. after a rate limit (429). The backend reports it in the trace, not as an error.
    llm_error: str | None = None


@runtime_checkable
class Agent(Protocol):
    name: str

    def answer(self, question: str, *, session_token: str | None, history: list[dict[str, str]]) -> AgentResponse: ...
