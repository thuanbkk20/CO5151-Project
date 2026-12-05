"""Errors the use cases raise; the API layer maps each one to an HTTP status."""


class DomainError(Exception):
    pass


class InvalidCredentials(DomainError):
    pass


class Unauthenticated(DomainError):
    pass


class NotFound(DomainError):
    """Also raised for another user's conversation, so its existence is not revealed."""


class Forbidden(DomainError):
    """The caller is signed in but may not read this (an advisor or a guest asking for a student's own record)."""


class InvalidRequest(DomainError):
    pass


class Unavailable(DomainError):
    """A service the request needs (an MCP server) did not answer, or answered with something unusable."""


class LLMError(DomainError):
    """An LLM call failed (network, quota, refused parameter) or its reply could not be used."""


class AnswerFailed(DomainError):
    """The answer could not be produced; its trace (with the error) is saved under `trace_id`."""

    def __init__(self, trace_id: str):
        super().__init__(trace_id)
        self.trace_id = trace_id
