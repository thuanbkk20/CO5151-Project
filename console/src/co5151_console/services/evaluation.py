"""Evaluation runs: ask every task of a question set through the backend, score each answer with `co5151_eval`,
keep one Record per task; the metrics are `co5151_eval.runner.summarize`, the same as `co5151-eval run`.

A conversation set runs each test conversation as one backend conversation of its user (the turns in order, in the
same conversation), `repeats` times; each turn is scored with `co5151_eval`'s `turn_record` and the run summed up
with `summarize_conversations`, the same as `co5151-eval run` on the conversations. A test's prefilled turns cannot
be written through the API, so they are asked for real and not scored.

A run goes on in the background (one at a time, every answer costs LLM calls); its page shows the results so far.

A finished conversation run can be graded again with the gold of the code the console runs (`rescore`): a new run
with the same answers, traces and tokens, no LLM call. A person can grade any turn next to the machine (`review`):
pass, fail or keep the machine's verdict, a note and the answer it should have been; the run then shows both pass
rates, and `reviews.json` keeps the reviews to update the gold.
"""

import json
import threading
import time
from collections.abc import Callable
from dataclasses import asdict, dataclass, field, replace
from typing import Any

from co5151_eval.agent import AgentResponse, RoleUsage, Usage
from co5151_eval.conversation_runner import (
    TurnRecord,
    conversations_markdown,
    summarize_conversations,
    turn_record,
)
from co5151_eval.conversations import Conversation, Turn, load_conversations, load_extra_conversations
from co5151_eval.rescore import response_of_record
from co5151_eval.runner import Record, summarize
from co5151_eval.scoring import points_made, score
from co5151_eval.tasks import Outcome, Point, Task

from ..models import InvalidInput, Run, RunResult, TurnResult, TurnReview
from ..ports import AgentAnswer, AnswerAgent, ConversationSetStore, QuestionSetStore, RunStore

# Planner (rules first, an LLM only when they cannot decide) + writer + Verifier + one rewrite + its check
MAX_LLM_CALLS_PER_TASK = 5
Background = Callable[[Callable[[], None]], None]
MAX_REPEATS = 3
ROLE_OF_NODE = {"planner": "router", "writer": "writer", "verifier": "judge"}
VERDICTS = {"machine": None, "pass": True, "fail": False}  # the review form's choices


def bundled_conversations() -> list[Conversation]:
    """The test conversations (both sets) in the code the console runs: the gold a rescore grades with."""
    return [*load_conversations(), *load_extra_conversations()]


def in_a_thread(work: Callable[[], None]) -> None:
    threading.Thread(target=work, name="evaluation-run", daemon=True).start()


@dataclass(frozen=True)
class ConversationRunReport:
    run: Run
    results: list[TurnResult]
    summary: dict[str, Any] = field(default_factory=dict)  # summarize_conversations; empty before the first turn
    reviews: dict[int, TurnReview] = field(default_factory=dict)  # by position
    reviewed: dict[str, Any] = field(default_factory=dict)  # the summary with the reviewers' verdicts; empty: none
    changed_questions: list[str] = field(default_factory=list)  # turns asked differently than the gold now asks


@dataclass(frozen=True)
class TurnView:
    """One turn of a conversation run, for a reviewer: the answer, what the machine checked, the gold now."""

    run: Run
    result: TurnResult
    conversation: Conversation | None  # None: the turn is not in the code's test sets any more
    turn: Turn | None
    review: TurnReview | None
    points: list[tuple[Point, bool]] = field(default_factory=list)  # each point of the gold, made or not

    @property
    def question_changed(self) -> bool:
        return self.turn is not None and self.turn.question.strip() != self.result.question.strip()


def with_reviews(results: list[TurnResult], reviews: dict[int, TurnReview]) -> list[TurnRecord]:
    """The records with the reviewer's verdict in place of the machine's where there is one."""
    out = []
    for r in results:
        review = reviews.get(r.position)
        out.append(r.record if review is None or review.verdict is None else replace(r.record, passed=review.verdict))
    return out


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
        gold: Callable[[], list[Conversation]] = bundled_conversations,
    ):
        self._sets = sets
        self._runs = runs
        self._agent = agent
        self._background = background
        self._conversation_sets = conversation_sets
        self._agent_config = agent_config or {}
        self._code_version = code_version  # recorded with a conversation run, e.g. the git commit
        self._gold = gold

    def _gold_turns(self) -> dict[str, tuple[Conversation, Turn]]:
        return {t.id: (c, t) for c in self._gold() for t in c.turns}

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
        reviews = self._runs.reviews(run_id)
        graded = any(v.verdict is not None for v in reviews.values())
        reviewed = summarize_conversations(with_reviews(results, reviews)) if results and graded else {}
        gold = self._gold_turns()
        changed = [r.record.turn_id for r in results
                   if (g := gold.get(r.record.turn_id)) and g[1].question.strip() != r.question.strip()]  # fmt: skip
        return ConversationRunReport(run, results, summary, reviews, reviewed, list(dict.fromkeys(changed)))

    def rescore(self, run_id: int) -> int:
        """A new run with the answers of `run_id` graded by the gold of the code the console runs (turns matched by
        id; a turn no longer in the test sets keeps its grade). Answers, traces, tokens and reviews are copied; no LLM
        call. Raises InvalidInput: no such conversation run, still running, or no turn."""
        run = self._runs.get_run(run_id)
        if run is None or run.kind != "conversations":
            raise InvalidInput("Không có lần chạy hội thoại này.")
        if run.status == "running":
            raise InvalidInput(f"Lần chạy #{run.id} chưa xong; đợi xong rồi chấm lại.")
        results = self._runs.turn_results(run_id)
        if not results:
            raise InvalidInput(f"Lần chạy #{run.id} chưa có lượt nào.")
        gold, graded = self._gold_turns(), []
        for r in results:
            found = gold.get(r.record.turn_id)
            if found is None:
                graded.append(r)
                continue
            old = r.record
            new = turn_record(*found, old.seed, old.latency_s, response_of_record(asdict(old)), old.error)
            graded.append(replace(r, record=replace(new, latency_s=old.latency_s, tokens=old.tokens)))
        return self._runs.create_rescored_run(run, graded)

    def turn(self, run_id: int, position: int) -> TurnView | None:
        run = self._runs.get_run(run_id)
        if run is None or run.kind != "conversations":
            return None
        result = next((r for r in self._runs.turn_results(run_id) if r.position == position), None)
        if result is None:
            return None
        conv, turn = self._gold_turns().get(result.record.turn_id, (None, None))
        points = list(zip(turn.points, points_made(turn.points, result.record.text), strict=True)) if turn else []
        return TurnView(run, result, conv, turn, self._runs.reviews(run_id).get(position), points)

    def review(self, run_id: int, position: int, *, verdict: str, note: str, corrected_answer: str,
               reviewer: str) -> None:  # fmt: skip
        """Save a person's grade of one turn; "machine" with no note and no corrected answer removes it. A corrected
        answer equal to the gold's reference answer is not kept (the reference stands). Raises InvalidInput."""
        if verdict not in VERDICTS:
            raise InvalidInput("Kết quả phải là: giữ theo máy, đạt hoặc trượt.")
        view = self.turn(run_id, position)
        if view is None:
            raise InvalidInput("Không có lượt này trong lần chạy.")
        note, corrected = note.strip(), corrected_answer.strip()
        if view.turn is not None and corrected == view.turn.reference_answer.strip():
            corrected = ""
        if VERDICTS[verdict] is None and not note and not corrected:
            self._runs.delete_review(run_id, position)
            return
        self._runs.save_review(TurnReview(run_id, position, VERDICTS[verdict], note, corrected, reviewer))

    def reviews_export(self, run_id: int) -> list[dict[str, Any]] | None:
        """Every reviewed turn of a conversation run, with the answer and the gold, to update the gold from."""
        report = self.conversation_report(run_id)
        if report is None:
            return None
        gold, out = self._gold_turns(), []
        for r in report.results:
            review = report.reviews.get(r.position)
            if review is None:
                continue
            turn = gold.get(r.record.turn_id, (None, None))[1]
            out.append({
                "run_id": run_id, "position": r.position, "conversation_id": r.record.conversation_id,
                "turn_id": r.record.turn_id, "seed": r.record.seed, "user": r.record.user, "question": r.question,
                "answer": r.record.text, "trace_id": r.trace_id, "machine_passed": r.record.passed,
                "human_passed": review.verdict, "note": review.note, "corrected_answer": review.corrected_answer,
                "reference_answer": turn.reference_answer if turn else None, "reviewer": review.reviewer,
                "updated_at": review.updated_at,
            })  # fmt: skip
        return out

    def export(self, run_id: int) -> tuple[str, dict[str, Any], str] | None:
        """`results.jsonl`, `summary.json` and `summary.md` of a conversation run, laid out like the run directory
        of `co5151-eval run` (each line also has the turn's `trace_id` and backend conversation `chat_id`), so
        `co5151-eval table / report / rescore` read it."""
        report = self.conversation_report(run_id)
        if report is None or not report.results:
            return None
        run = report.run
        lines = [json.dumps({**asdict(r.record), "trace_id": r.trace_id, "chat_id": r.chat_id,
                             **_review_fields(report.reviews.get(r.position))}, ensure_ascii=False)
                 for r in report.results]  # fmt: skip
        title = f"Console #{run.id}: {run.set_name}"
        config = {**self._agent_config, "via": "co5151-console", "run_id": run.id, "repeats": run.repeats,
                  "seed_note": "the backend takes no seed per request: seeds are repeated runs",
                  "config": "the backend's own (models, planner, Verifier, active prompts)"}  # fmt: skip
        summary = {"title": title, "suite": "conversations", "agent": "co5151_console:backend-http",
                   "agent_config": config, "conversations_run": len({r.record.conversation_id for r in report.results}),
                   "commit": run.commit, "started": run.created_at, "finished": run.finished_at, "status": run.status,
                   "rescored_from": run.rescored_from, **report.summary}  # fmt: skip
        if report.reviewed:  # the same metrics with the reviewers' verdicts in place of the machine's
            reviewed = report.reviewed
            summary["after_review"] = {"reviews": len(report.reviews), "conversations": reviewed["conversations"],
                                       "turns": reviewed["turns"]}  # fmt: skip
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


def _review_fields(review: TurnReview | None) -> dict[str, Any]:
    if review is None:
        return {}
    return {"human_passed": review.verdict, "human_note": review.note, "corrected_answer": review.corrected_answer,
            "reviewer": review.reviewer, "reviewed_at": review.updated_at}  # fmt: skip
