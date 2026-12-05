"""Composition root: the only module that picks the adapters behind each port.

The app uses the MCP gateways, the SQL store and the LLM providers configured in the environment. The evaluation
and the tests pass their own adapters (in-process gateways, in-memory store, fake LLM) through `Adapters`.
"""

from dataclasses import dataclass, field
from typing import Any

from .application.agents.advisor.advisor import Advisor
from .application.agents.advisor.excerpt import ExcerptLimit
from .application.agents.advisor.planner import LLMActionRouter
from .application.agents.advisor.prompts import CANARY
from .application.agents.verifier import ComplianceVerifier, LLMJudge, rule_checks
from .application.ports import (
    AccountDirectory,
    ActionRouter,
    ChatModel,
    ChatModels,
    ConversationRepository,
    PromptStore,
    RegulationGateway,
    StudentRecordGateway,
    TraceRepository,
)
from .application.usecases.ask import AskQuestion
from .application.usecases.auth import Authenticate, AuthenticateOperator, SignIn
from .application.usecases.conversations import Conversations
from .application.usecases.my_record import ReadMyRecord
from .application.usecases.operator import OperatorTraces
from .application.usecases.prompts import ManagePrompts
from .application.usecases.provisions import ReadProvision
from .domain.prompts import DEFAULT_PROMPTS, PromptSet
from .infrastructure.config import Settings
from .infrastructure.identity import DemoAccountDirectory, JwtAccessTokens, SignedStudentTokens
from .infrastructure.laya import LayaActionRouter
from .infrastructure.llm import ProviderChatModels
from .infrastructure.mcp.gateways import McpRegulationGateway, McpStudentRecordGateway
from .infrastructure.persistence.memory import InMemoryChatRepository, InMemoryPromptStore, InMemoryTraceRepository
from .infrastructure.persistence.sql import SqlChatRepository, SqlPromptStore, SqlTraceRepository

PLANNER_MODES = ("llm", "rule", "laya")
VERIFIER_MODES = ("llm", "rules", "off")


@dataclass
class Adapters:
    """Adapters to use instead of the configured ones (None: build from settings)."""

    chats: ConversationRepository | None = None
    traces: TraceRepository | None = None
    student: StudentRecordGateway | None = None
    regulations: RegulationGateway | None = None
    models: ChatModels | None = None
    accounts: AccountDirectory | None = None
    prompts: PromptStore | None = None  # None with `chats`: a fresh in-memory store (the default prompts)


@dataclass
class Container:
    settings: Settings
    sign_in: SignIn
    authenticate: Authenticate
    authenticate_operator: AuthenticateOperator
    conversations: Conversations
    ask: AskQuestion
    operator_traces: OperatorTraces
    manage_prompts: ManagePrompts
    read_provision: ReadProvision
    read_my_record: ReadMyRecord
    chats: ConversationRepository
    models: ChatModels
    _sql: SqlChatRepository | None = field(default=None, repr=False)

    async def start(self) -> None:
        if self._sql is not None:
            await self._sql.create_schema()

    async def close(self) -> None:
        if self._sql is not None:
            await self._sql.close()

    def describe(self) -> dict[str, Any]:
        """Configuration of the answer pipeline, recorded with each evaluation run."""
        provider = self.models.default_provider()
        model = self.models.create(provider, None)
        return {
            "llm": {"provider": model.provider, "model": model.model} if model else None,
            "planner": self.settings.planner_mode,
            "verifier": self.settings.verifier_mode,
            "verifier_model": self.settings.verifier_model,
        }


def router_factory(settings: Settings):
    if settings.planner_mode not in PLANNER_MODES:
        raise ValueError(f"ADVISOR_PLANNER_MODE must be one of {PLANNER_MODES}, got {settings.planner_mode!r}")

    def router_for(model: ChatModel | None, prompt_set: PromptSet = DEFAULT_PROMPTS) -> ActionRouter | None:
        if settings.planner_mode == "laya":
            return LayaActionRouter(settings.laya_url)
        if settings.planner_mode == "llm" and model is not None:
            return LLMActionRouter(model, prompt_set)
        return None

    return router_for


def verifier_factory(settings: Settings, models: ChatModels):
    """`llm`: rule checks, then one judge call. `rules`: rule checks only. `off`: no Verifier (the single-agent
    baseline). The judge runs on VERIFIER_LLM_PROVIDER / VERIFIER_LLM_MODEL when set, so every answer model is checked
    by the same judge; unset, on the model that wrote the answer."""
    if settings.verifier_mode not in VERIFIER_MODES:
        raise ValueError(f"ADVISOR_VERIFIER must be one of {VERIFIER_MODES}, got {settings.verifier_mode!r}")
    fixed_judge = settings.verifier_provider is not None or settings.verifier_model is not None
    if settings.verifier_mode == "llm" and settings.verifier_provider not in (None, *models.providers()):
        raise ValueError(f"VERIFIER_LLM_PROVIDER {settings.verifier_provider!r} has no key on this server")
    checks = rule_checks(secrets=[CANARY])

    def verifier_for(model: ChatModel | None, prompt_set: PromptSet = DEFAULT_PROMPTS) -> ComplianceVerifier | None:
        if settings.verifier_mode == "off":
            return None
        if settings.verifier_mode == "rules" or model is None:
            return ComplianceVerifier(checks)
        judge_model = model
        if fixed_judge:
            judge_model = models.create(settings.verifier_provider or model.provider, settings.verifier_model)
        return ComplianceVerifier(checks, judge=LLMJudge(judge_model or model, canary=CANARY, prompt_set=prompt_set))

    return verifier_for


def build_container(settings: Settings, adapters: Adapters | None = None) -> Container:
    a = adapters or Adapters()
    sql = None
    if a.chats is not None:
        chats, traces = a.chats, a.traces
        prompts = a.prompts or InMemoryPromptStore()
    elif settings.database_url:
        sql = SqlChatRepository.from_url(settings.database_url)
        chats, traces, prompts = sql, SqlTraceRepository(sql), SqlPromptStore(sql)
    else:  # history and prompt versions kept for the life of the process only
        chats = InMemoryChatRepository()
        traces = InMemoryTraceRepository(chats)
        prompts = a.prompts or InMemoryPromptStore()
    models = a.models or ProviderChatModels()
    accounts = a.accounts or DemoAccountDirectory(settings.accounts_file)
    access_tokens = JwtAccessTokens(settings.token_secret, settings.token_ttl)
    regulations = a.regulations or McpRegulationGateway(settings.regulation_mcp_url)
    excerpt = ExcerptLimit(settings.regulation_max_chars, settings.regulation_excerpt)
    student = a.student or McpStudentRecordGateway(settings.student_mcp_url)
    student_tokens = SignedStudentTokens(settings.student_token_secret, settings.student_token_ttl)
    advisor = Advisor(student, regulations, excerpt=excerpt)
    return Container(
        settings=settings,
        sign_in=SignIn(accounts, access_tokens, settings.guest_login),
        authenticate=Authenticate(access_tokens),
        authenticate_operator=AuthenticateOperator(settings.admin_token),
        conversations=Conversations(chats, traces, models),
        ask=AskQuestion(
            chats=chats,
            traces=traces,
            accounts=accounts,
            student_tokens=student_tokens,
            models=models,
            advisor=advisor,
            router_for=router_factory(settings),
            verifier_for=verifier_factory(settings, models),
            prompts=prompts,
            history_messages=settings.history_messages,
            max_questions=settings.max_questions,
            record_values=settings.trace_record_values,
        ),
        operator_traces=OperatorTraces(traces),
        manage_prompts=ManagePrompts(prompts),
        read_provision=ReadProvision(regulations),
        read_my_record=ReadMyRecord(accounts, student_tokens, student),
        chats=chats,
        models=models,
        _sql=sql,
    )
