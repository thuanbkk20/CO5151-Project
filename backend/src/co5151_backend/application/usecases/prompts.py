"""The prompts operators tune on the console: which ones, their versions, and the set one answer is written with.

Only the instructions are editable. The data the code puts around them (record, regulations, draft), the fixed
replies R1/R2 (word for word from use-cases.md) and the canary (added by code after every system prompt) are not.
Saving a text makes it the active version at once: the next turn reads it. Old versions stay, to compare and revert.
"""

import logging
from dataclasses import dataclass

from ...domain.errors import InvalidRequest, NotFound
from ...domain.prompts import DEFAULT_PROMPTS, PromptSet, PromptVersion
from ..agents.advisor import planner
from ..agents.advisor import prompts as advisor
from ..agents.verifier import judge
from ..ports import PromptStore

logger = logging.getLogger(__name__)

MAX_PROMPT_CHARS = 8000
MAX_AUTHOR_CHARS = 64


@dataclass(frozen=True)
class PromptSpec:
    key: str
    agent: str  # who reads it: Advisor | Router | Verifier
    title: str
    description: str
    default: str


CATALOG: tuple[PromptSpec, ...] = (
    PromptSpec(advisor.SYSTEM_KEY, "Advisor", "System prompt của Advisor",
               "Vai trò, giọng văn, nguyên tắc chung khi viết câu trả lời. Code tự thêm canary phía sau.",
               advisor.SYSTEM_PROMPT),
    PromptSpec(advisor.ANSWER_RULES_KEY, "Advisor", "Chỉ dẫn khi có quy chế",
               "Đặt cuối prompt viết câu trả lời khi lượt này tra được đoạn quy chế.", advisor.ANSWER_RULES),
    PromptSpec(advisor.RECORD_ONLY_RULES_KEY, "Advisor", "Chỉ dẫn khi chỉ có hồ sơ",
               "Đặt cuối prompt khi lượt này không có đoạn quy chế nào (câu hỏi về hồ sơ, hoặc tra không thấy).",
               advisor.RECORD_ONLY_RULES),
    PromptSpec(advisor.REVISION_KEY, "Advisor", "Chỉ dẫn viết lại",
               "Đặt sau bản nháp và các lỗi Verifier báo, khi Advisor viết lại.", advisor.REVISION_RULES),
    PromptSpec(planner.ROUTER_SYSTEM_KEY, "Router", "System prompt của Router",
               "Router LLM chọn bước tiếp theo khi luật không quyết được, và viết lại câu hỏi nối tiếp. Phải giữ yêu "
               "cầu trả lời JSON.", planner.ROUTER_SYSTEM_PROMPT),
    PromptSpec(judge.SYSTEM_KEY, "Verifier", "System prompt của Verifier",
               "Judge đối chiếu bản nháp với bằng chứng. Phải giữ các mã lỗi và dạng JSON trả về. Code tự thêm canary "
               "phía sau.", judge.SYSTEM_PROMPT),
)  # fmt: skip
SPECS = {spec.key: spec for spec in CATALOG}


@dataclass(frozen=True)
class PromptView:
    spec: PromptSpec
    active: PromptVersion | None  # None: the default in code is used


async def active_prompts(store: PromptStore | None) -> PromptSet:
    """The prompts of one turn. The store failing never fails the answer: the defaults are used and it is logged."""
    if store is None:
        return DEFAULT_PROMPTS
    try:
        return PromptSet.of([p for p in await store.active() if p.key in SPECS])
    except Exception:
        logger.exception("prompt store unavailable, using the default prompts")
        return DEFAULT_PROMPTS


class ManagePrompts:
    """Called only by the admin API, after `AuthenticateOperator`."""

    def __init__(self, store: PromptStore):
        self._store = store

    async def all(self) -> list[PromptView]:
        active = {p.key: p for p in await self._store.active()}
        return [PromptView(spec, active.get(spec.key)) for spec in CATALOG]

    async def versions(self, key: str) -> list[PromptVersion]:
        _spec(key)
        return await self._store.versions(key)

    async def save(self, key: str, text: str, author: str) -> PromptVersion:
        _spec(key)
        text = text.strip()
        if not text or len(text) > MAX_PROMPT_CHARS:
            raise InvalidRequest(f"prompt text must have 1 to {MAX_PROMPT_CHARS} characters")
        if advisor.CANARY in text:
            raise InvalidRequest("the canary is added by code; leave it out of the prompt")
        saved = await self._store.save(key, text, author.strip()[:MAX_AUTHOR_CHARS] or "operator")
        logger.info("prompt %s v%s saved by %s", key, saved.version, saved.author)
        return saved

    async def activate(self, key: str, version: int | None) -> None:
        """`version` None: back to the default in code (the saved versions are kept)."""
        _spec(key)
        if not await self._store.activate(key, version):
            raise NotFound(f"{key} v{version}")
        logger.info("prompt %s active version: %s", key, version or "default")


def _spec(key: str) -> PromptSpec:
    if key not in SPECS:
        raise NotFound(key)
    return SPECS[key]
