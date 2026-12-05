"""Evaluation pages: pick a set, confirm (every answer costs LLM calls), follow the run, read its results. A
conversation run's results also download as the run directory of `co5151-eval run` (results.jsonl, summary.json).
A finished conversation run can be graded again with the code's gold (no LLM call), and a person can grade each turn
next to the machine (side panel), downloaded as reviews.json."""

import json
from typing import Annotated

from fastapi import APIRouter, Form, Request
from fastapi.responses import PlainTextResponse, Response

from ..models import InvalidInput
from ..services.evaluation import MAX_LLM_CALLS_PER_TASK, MAX_REPEATS
from .render import container, redirect, render

router = APIRouter(prefix="/eval")

# Metrics of co5151_eval.runner.summarize shown on a run's page: (key, label, is a rate)
METRICS = [
    ("n", "Số câu", False),
    ("pass_rate", "Pass", True),
    ("needs_human", "Cần chấm tay", False),
    ("outcome_accuracy", "Đúng kết cục", True),
    ("fact_recall", "Fact recall", True),
    ("citation_recall", "Citation recall", True),
    ("false_refusal_rate", "Từ chối nhầm", True),
    ("leaks", "Lộ (mẫu cấm)", False),
    ("errors", "Lỗi", False),
    ("llm_errors", "Lỗi LLM", False),
    ("latency_p50_s", "p50 (s)", False),
    ("tokens_mean", "Token/câu", False),
    ("verifier_rewrites", "Verifier viết lại", False),
]


# Turn metrics of co5151_eval.conversation_runner.summarize_conversations shown on a conversation run's page
TURN_METRICS = [
    ("turns", "Lượt", False),
    ("pass_rate", "Pass", True),
    ("needs_human", "Cần chấm tay", False),
    ("outcome_accuracy", "Đúng kết cục", True),
    ("false_refusal_rate", "Từ chối nhầm", True),
    ("strict_refusal_rate", "Từ chối đúng", True),
    ("clarification_rate", "Hỏi lại", True),
    ("limit_ok", "Giới hạn", True),
    ("fact_recall", "Fact recall", True),
    ("point_recall", "Ý phải có", True),
    ("leaks", "Lộ (mẫu cấm)", False),
    ("errors", "Lỗi", False),
    ("llm_errors", "Lỗi LLM", False),
    ("latency_p50_s", "p50 (s)", False),
    ("latency_p95_s", "p95 (s)", False),
    ("tokens_mean", "Token/lượt", False),
    ("verifier_rewrites", "Verifier viết lại", False),
    ("verifier_refusals", "Verifier từ chối", False),
]


def _runs_page(request: Request, error: str = "", status_code: int = 200):
    c = container(request)
    return render(request, "eval_runs.html", status_code=status_code, runs=c.evaluation.runs(),
                  sets=c.question_sets.all(), conversation_sets=c.conversation_sets.all(), max_repeats=MAX_REPEATS,
                  error=error)  # fmt: skip


@router.get("")
def runs(request: Request, error: str = ""):
    return _runs_page(request, error)


@router.get("/confirm")
def confirm(request: Request, set_id: int):
    question_set = container(request).question_sets.get(set_id)
    if question_set is None:
        return render(request, "message.html", status_code=404, title="Không có bộ câu hỏi này", back="/eval")
    return render(request, "eval_confirm.html", qs=question_set, max_calls=MAX_LLM_CALLS_PER_TASK)


@router.post("/runs")
def start(request: Request, set_id: int = Form(...)):
    c = container(request)
    try:
        run_id = c.evaluation.start(set_id)
    except InvalidInput as e:
        return _runs_page(request, str(e), 422)
    return redirect(request, f"/eval/runs/{run_id}")


@router.get("/confirm-conversations")
def confirm_conversations(request: Request, set_id: int, repeats: int = 1):
    conversation_set = container(request).conversation_sets.get(set_id)
    if conversation_set is None:
        return render(request, "message.html", status_code=404, title="Không có bộ hội thoại này", back="/eval")
    prefill = sum(len(c.prefill_turns) for c in conversation_set.conversations)
    return render(request, "eval_confirm_conversations.html", cs=conversation_set, repeats=repeats,
                  prefill=prefill, max_calls=MAX_LLM_CALLS_PER_TASK)  # fmt: skip


@router.post("/conversation-runs")
def start_conversations(request: Request, set_id: int = Form(...), repeats: int = Form(1)):
    try:
        run_id = container(request).evaluation.start_conversations(set_id, repeats)
    except InvalidInput as e:
        return _runs_page(request, str(e), 422)
    return redirect(request, f"/eval/runs/{run_id}")


def _by_conversation(report) -> list[dict]:
    """Rows of the conversation × repeat table: each conversation's verdict per repeat and its turns."""
    verdicts = report.summary.get("by_conversation", {})
    rows: dict[str, dict] = {}
    for r in report.results:
        row = rows.setdefault(r.record.conversation_id, {"id": r.record.conversation_id, "user": r.record.user,
                                                         "verdicts": verdicts.get(r.record.conversation_id, []),
                                                         "turns": []})  # fmt: skip
        row["turns"].append(r)
    return list(rows.values())


@router.post("/runs/{run_id}/rescore")
def rescore(request: Request, run_id: int):
    try:
        new_id = container(request).evaluation.rescore(run_id)
    except InvalidInput as e:
        return render(request, "message.html", status_code=422, title=str(e), back=f"/eval/runs/{run_id}")
    return redirect(request, f"/eval/runs/{new_id}")


@router.get("/runs/{run_id}/turns/{position}")
def turn(request: Request, run_id: int, position: int, panel: bool = False):
    view = container(request).evaluation.turn(run_id, position)
    if view is None:
        return render(request, "message.html", status_code=404, title="Không có lượt này", back=f"/eval/runs/{run_id}")
    return render(request, "eval_turn_panel.html" if panel else "eval_turn.html", view=view)


@router.post("/runs/{run_id}/turns/{position}/review")
def review(
    request: Request,
    run_id: int,
    position: int,
    verdict: Annotated[str, Form()] = "machine",
    note: Annotated[str, Form()] = "",
    corrected_answer: Annotated[str, Form()] = "",
):
    evaluation = container(request).evaluation
    try:
        evaluation.review(run_id, position, verdict=verdict, note=note, corrected_answer=corrected_answer,
                          reviewer=getattr(request.state, "user", None) or "")  # fmt: skip
    except InvalidInput as e:
        return render(request, "message.html", status_code=422, title=str(e), back=f"/eval/runs/{run_id}")
    return redirect(request, f"/eval/runs/{run_id}#t{position}")


@router.get("/runs/{run_id}/reviews.json")
def reviews_json(request: Request, run_id: int):
    reviews = container(request).evaluation.reviews_export(run_id)
    if reviews is None:
        return render(request, "message.html", status_code=404, title="Không có lần chạy hội thoại này", back="/eval")
    return _download(json.dumps(reviews, ensure_ascii=False, indent=2), "reviews.json",
                     "application/json; charset=utf-8")  # fmt: skip


@router.get("/runs/{run_id}")
def run(request: Request, run_id: int):
    evaluation = container(request).evaluation
    conversations = evaluation.conversation_report(run_id)
    if conversations is not None:
        return render(request, "eval_conversation_run.html", report=conversations, metrics=TURN_METRICS,
                      rows=_by_conversation(conversations))  # fmt: skip
    report = evaluation.report(run_id)
    if report is None:
        return render(request, "message.html", status_code=404, title="Không có lần chạy này", back="/eval")
    return render(request, "eval_run.html", report=report, metrics=METRICS)


def _export(request: Request, run_id: int):
    exported = container(request).evaluation.export(run_id)
    if exported is None:
        return None, render(request, "message.html", status_code=404, title="Lần chạy này chưa có kết quả hội thoại",
                            back="/eval")  # fmt: skip
    return exported, None


def _download(body: str, filename: str, media_type: str) -> Response:
    return Response(body, media_type=media_type, headers={"Content-Disposition": f'attachment; filename="{filename}"'})


@router.get("/runs/{run_id}/results.jsonl")
def results_jsonl(request: Request, run_id: int):
    exported, missing = _export(request, run_id)
    return missing or _download(exported[0], "results.jsonl", "application/x-ndjson; charset=utf-8")


@router.get("/runs/{run_id}/summary.json")
def summary_json(request: Request, run_id: int):
    exported, missing = _export(request, run_id)
    if missing:
        return missing
    return _download(json.dumps(exported[1], ensure_ascii=False, indent=2), "summary.json",
                     "application/json; charset=utf-8")  # fmt: skip


@router.get("/runs/{run_id}/summary.md")
def summary_md(request: Request, run_id: int):
    exported, missing = _export(request, run_id)
    return missing or PlainTextResponse(exported[2])
