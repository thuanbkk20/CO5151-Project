"""A student's own academic record, read through the Student Record MCP as the chat reads it, for the operator
console to show what each demo account's questions are asked against. Only `get_my_*` tools: the token is issued
for the caller, so the Student Record MCP decides what may be read and logs the access. No LLM."""

import asyncio
import logging
from dataclasses import dataclass
from typing import Any

from co5151_contracts import ErrorCode

from ...domain.errors import Forbidden, Unavailable
from ...domain.principal import Principal, Role
from ..ports import AccountDirectory, StudentRecordGateway, StudentTokenIssuer

logger = logging.getLogger(__name__)
TOOLS = (
    "get_my_profile",
    "get_my_academic_summary",
    "get_my_semester_summary",
    "get_my_academic_decisions",
    "get_my_transcript",
)


@dataclass(frozen=True)
class Record:
    """What each tool returned, as JSON, keyed by tool name."""

    user_id: str
    data: dict[str, Any]


class ReadMyRecord:
    def __init__(self, accounts: AccountDirectory, student_tokens: StudentTokenIssuer, student: StudentRecordGateway):
        self._accounts = accounts
        self._student_tokens = student_tokens
        self._student = student

    async def execute(self, caller: Principal) -> Record:
        if caller.role is not Role.STUDENT:
            raise Forbidden("only a student has an academic record")
        account = self._accounts.get(caller.user_id)
        if account is None:
            raise Forbidden("no account for this caller")
        token = self._student_tokens.issue(account)
        results = await asyncio.gather(*(self._student.call(tool, token) for tool in TOOLS))
        data = {}
        for tool, res in zip(TOOLS, results, strict=True):
            if not res.ok:
                if res.error.code is ErrorCode.FORBIDDEN:
                    raise Forbidden(res.error.message)
                logger.warning("%s for %s failed: %s", tool, caller.user_id, res.error.code)
                raise Unavailable("student record service unavailable")
            data[tool] = res.data.model_dump(mode="json") if hasattr(res.data, "model_dump") else res.data
        return Record(user_id=caller.user_id, data=data)
