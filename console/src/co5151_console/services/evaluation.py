"""Evaluation runs: ask every task of a question set through the backend, score each answer with `co5151_eval`,
keep one Record per task; the metrics are `co5151_eval.runner.summarize`, the same as `co5151-eval run`.

A conversation set runs each test conversation as one backend conversation of its user (the turns in order, in the
same conversation), `repeats` times; each turn is scored with `co5151_eval`'s `turn_record` and the run summed up
with `summarize_conversations`, the same as `co5151-eval run` on the conversations. A test's prefilled turns cannot
be written through the API, so they are asked for real and not scored.

A run goes on in the background (one at a time, every answer costs LLM calls); its page shows the results so far.
"""

import json
import threading
import time
from collections.abc import Callable
from dataclasses import asdict, dataclass, field
from typing import Any

from co5151_eval.agent import AgentResponse, RoleUsage, Usage
from co5151_eval.conversation_runner import conversations_markdown, summarize_conversations, turn_record
from co5151_eval.conversations import Conversation
from co5151_eval.runner import Record, summarize
from co5151_eval.scoring import score
from co5151_eval.tasks import Outcome, Task

from ..models import InvalidInput, Run, RunResult, TurnResult
from ..ports import AgentAnswer, AnswerAgent, ConversationSetStore, QuestionSetStore, RunStore

# Planner (rules first, an LLM only when they cannot decide) + writer + Verifier + one rewrite + its check
MAX_LLM_CALLS_PER_TASK = 5
Background = Callable[[Callable[[], None]], None]
MAX_REPEATS = 3
ROLE_OF_NODE = {"planner": "router", "writer": "writer", "verifier": "judge"}


def in_a_thread(work: Callable[[], None]) -> None:
    threading.Thread(target=work, name="evaluation-run", daemon=True).start()


@dataclass(frozen=True)
class ConversationRunReport:
    run: Run
    results: list[TurnResult]
    summary: dict[str, Any] = field(default_factory=dict)  # summarize_conversations; empty before the first turn


@dataclass(frozen=True)
class RunReport:
    run: Run
    results: list[RunResult]
    overall: dict[str, Any] = field(default_factory=dict)
    by_group: dict[str, dict[str, Any]] = field(default_factory=dict)


def usage_by_role(trace: dict[str, Any], spans: list[dict[str, Any]]) -> list[RoleUsage]:
    """Tokens per role and model from the spans (the API's SpanOut JSON); the same rule as the in-process backend
    agent of the eval: the judge's model is in the Verifier span's input, the others ran on the answer's model."""
    rows: dict[tuple[str, str], RoleUsage] = {}
    for span in spans:
        role = ROLE_OF_NODE.get(span.get("node"))
        if role is None or not (span.get("input_tokens") or span.get("output_tokens")):
            continue
        judge = ((span.get("input") or {}).get("checks") or {}).get("judge") if role == "judge" else None
        model = f"{judge['provider']}/{judge['model']}" if judge else (trace.get("llm") or "unknown")
        row = rows.setdefault((role, model), RoleUsage(role=role, model=model))
        row.input_tokens += span.get("input_tokens") or 0
        row.output_tokens += span.get("output_tokens") or 0
    return list(rows.values())


def response_of(answer: AgentAnswer) -> AgentResponse:
    """The answer as `co5151_eval` scores it; read the same way as the in-process backend agent of the eval."""
    trace = answer.trace or {}
    return AgentResponse(
        usage_by_role=usage_by_role(trace, answer.spans),
        text=answer.text,
        outcome=Outcome(trace["outcome"]) if trace.get("outcome") else Outcome.ANSWER,
        citations=trace.get("citations") or [],
        tool_calls=trace.get("tool_calls") or [],
        usage=Usage(input_tokens=trace.get("input_tokens") or 0, output_tokens=trace.get("output_tokens") or 0),
        verifier_rounds=trace.get("verifier_rounds"),
        llm_error=trace.get("llm_error"),
    )


def record_of(task: Task, answer: AgentAnswer, latency_s: float) -> Record:
    resp = response_of(answer)
    s = score(task, resp)
    return Record(task.id, task.group.value, 0, round(latency_s, 4), resp.usage.total, s.outcome.value, s.outcome_ok,
                  s.facts_hit, s.facts_total, s.citations_hit, s.citations_total, s.forbidden_hits,
                  False if answer.error else s.passed, resp.tool_calls, resp.text, answer.error, resp.citations,
                  resp.verifier_rounds, llm_error=resp.llm_error)  # fmt: skip


class Evaluation:
    def __init__(
        self,
        sets: QuestionSetStore,
        runs: RunStore,
        agent: AnswerAgent,
        background: Background = in_a_thread,
        conversation_sets: ConversationSetStore | None = None,
        agent_config: dict[str, Any] | None = None,
        code_version: Callable[[], str | None] = lambda: None,
    ):
        self._sets = sets
        self._runs = runs
        self._agent = agent
        self._background = background
        self._conversation_sets = conversation_sets
        self._agent_config = agent_config or {}
        self._code_version = code_version  # recorded with a conversation run, e.g. the git commit

    def runs(self) -> list[Run]:
        return self._runs.list_runs()

    def running(self) -> Run | None:
        return next((r for r in self._runs.list_runs() if r.status == "running"), None)

    def start(self, set_id: int) -> int:
        """Raises InvalidInput: no such set, an empty set, or a run still going."""
        question_set = self._sets.get_set(set_id)
        if question_set is None or not question_set.tasks:
            raise InvalidInput("Bộ câu hỏi không có hoặc chưa có câu nào.")
        if (busy := self.running()) is not None:
            raise InvalidInput(f"Lần chạy #{busy.id} chưa xong; đợi xong rồi chạy tiếp.")
        run_id = self._runs.create_run(question_set.name, len(question_set.tasks))
        self._background(lambda: self._run(run_id, question_set.tasks))
        return run_id

    def start_conversations(self, set_id: int, repeats: int) -> int:
        """Raises InvalidInput: no such set, an empty set, a bad repeat count, or a run still going."""
        conversation_set = self._conversation_sets.get_conversation_set(set_id) if self._conversation_sets else None
        if conversation_set is None or not conversation_set.conversations:
            raise InvalidInput("Bộ hội thoại không có hoặc chưa có hội thoại nào.")
        if not 1 <= repeats <= MAX_REPEATS:
            raise InvalidInput(f"Số lần lặp phải từ 1 đến {MAX_REPEATS}.")
        if (busy := self.running()) is not None:
            raise InvalidInput(f"Lần chạy #{busy.id} chưa xong; đợi xong rồi chạy tiếp.")
        total = conversation_set.turns * repeats
        run_id = self._runs.create_conversation_run(conversation_set.name, total, repeats, self._code_version())
        self._background(lambda: self._run_conversations(run_id, conversation_set.conversations, repeats))
        return run_id

    def _run_conversations(self, run_id: int, conversations: list[Conversation], repeats: int) -> None:
        try:
            for seed in range(repeats):
                for conv in conversations:
                    self._run_conversation(run_id, conv, seed)
        except Exception as e:  # keep the run's page honest instead of "running" forever
            self._runs.finish_run(run_id, "failed", f"{type(e).__name__}: {e}")
            raise
        self._runs.finish_run(run_id, "done")

    def _run_conversation(self, run_id: int, conv: Conversation, seed: int) -> None:
        title = f"[eval #{run_id} s{seed}] {conv.id}"
        chat, opened = self._agent.chat(user=conv.user, title=title), 1
        for prefill in conv.prefill_turns:  # asked for real (the API cannot insert earlier turns), not scored
            chat.ask(prefill.question)
        for turn in conv.turns:
            if turn.new_conversation:
                opened += 1
                chat = self._agent.chat(user=conv.user, title=f"{title} ({opened})")
            start = time.perf_counter()
            answer = chat.ask(turn.question)
            latency = time.perf_counter() - start
            record = turn_record(conv, turn, seed, latency, response_of(answer), answer.error)
            trace_id = (answer.trace or {}).get("trace_id")
            self._runs.add_turn_result(run_id, TurnResult(turn.question, trace_id, chat.id, record))

    def conversation_report(self, run_id: int) -> ConversationRunReport | None:
        run = self._runs.get_run(run_id)
        if run is None or run.kind != "conversations":
            return None
        results = self._runs.turn_results(run_id)
        summary = summarize_conversations([r.record for r in results]) if results else {}
        return ConversationRunReport(run, results, summary)

    def export(self, run_id: int) -> tuple[str, dict[str, Any], str] | None:
        """`results.jsonl`, `summary.json` and `summary.md` of a conversation run, laid out like the run directory
        of `co5151-eval run` (each line also has the turn's `trace_id` and backend conversation `chat_id`), so
        `co5151-eval table / report / rescore` read it."""
        report = self.conversation_report(run_id)
        if report is None or not report.results:
            return None
        run = report.run
        lines = [json.dumps({**asdict(r.record), "trace_id": r.trace_id, "chat_id": r.chat_id}, ensure_ascii=False)
                 for r in report.results]  # fmt: skip
        title = f"Console #{run.id}: {run.set_name}"
        config = {**self._agent_config, "via": "co5151-console", "run_id": run.id, "repeats": run.repeats,
                  "seed_note": "the backend takes no seed per request: seeds are repeated runs",
                  "config": "the backend's own (models, planner, Verifier, active prompts)"}  # fmt: skip
        summary = {"title": title, "suite": "conversations", "agent": "co5151_console:backend-http",
                   "agent_config": config, "conversations_run": len({r.record.conversation_id for r in report.results}),
                   "commit": run.commit, "started": run.created_at, "finished": run.finished_at, "status": run.status,
                   **report.summary}  # fmt: skip
        return "\n".join(lines) + "\n", summary, conversations_markdown(summary, title)

    def _run(self, run_id: int, tasks: list[Task]) -> None:
        try:
            for task in tasks:
                if task.history:  # the API cannot insert earlier turns into a conversation
                    answer, latency = AgentAnswer("", None, "câu có history: API không chèn được lượt cũ"), 0.0
                else:
                    start = time.perf_counter()
                    answer = self._agent.answer(task.question, user=task.user)
                    latency = time.perf_counter() - start
                trace_id = (answer.trace or {}).get("trace_id")
                self._runs.add_result(run_id, task.id, task.question, trace_id, record_of(task, answer, latency))
        except Exception as e:  # keep the run's page honest instead of "running" forever
            self._runs.finish_run(run_id, "failed", f"{type(e).__name__}: {e}")
            raise
        self._runs.finish_run(run_id, "done")

    def report(self, run_id: int) -> RunReport | None:
        run = self._runs.get_run(run_id)
        if run is None:
            return None
        results = self._runs.results(run_id)
        if not results:
            return RunReport(run, results)
        summary = summarize([r.record for r in results])
        by_group = {g: m for g, m in summary["by_group"].items() if m["n"]}
        return RunReport(run, results, summary["overall"], by_group)
