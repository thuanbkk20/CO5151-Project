"""Question set pages: list and create sets, show one set, add / edit / delete a task. Plain HTML forms;
every POST redirects (303) to a page, so reloading never submits twice."""

from typing import Annotated

from fastapi import APIRouter, Form, Request

from ..models import InvalidInput
from ..services.question_sets import GROUPS, OUTCOMES, TaskForm
from .render import container, redirect, render

router = APIRouter(prefix="/question-sets")


def _not_found(request: Request):
    return render(request, "message.html", status_code=404, title="Không có bộ câu hỏi này",
                  back="/question-sets")  # fmt: skip


def _sets_page(request: Request, error: str = "", status_code: int = 200):
    c = container(request)
    return render(request, "question_sets.html", status_code=status_code, sets=c.question_sets.all(),
                  conversation_sets=c.conversation_sets.all(), error=error)  # fmt: skip


@router.get("")
def list_sets(request: Request, error: str = ""):
    return _sets_page(request, error)


@router.post("")
def create_set(request: Request, name: str = Form("")):
    sets = container(request).question_sets
    try:
        return redirect(request, f"/question-sets/{sets.create(name)}")
    except InvalidInput as e:
        return _sets_page(request, str(e), 422)


@router.post("/import-default")
def import_default(request: Request):
    sets = container(request).question_sets
    try:
        return redirect(request, f"/question-sets/{sets.import_default()}")
    except InvalidInput as e:
        return _sets_page(request, str(e), 422)


@router.post("/import-conversations")
def import_conversations(request: Request):
    try:
        set_id = container(request).conversation_sets.import_default()
        return redirect(request, f"/question-sets/conversations/{set_id}")
    except InvalidInput as e:
        return _sets_page(request, str(e), 422)


@router.post("/import-conversations-extra")
def import_conversations_extra(request: Request):
    try:
        set_id = container(request).conversation_sets.import_extra()
        return redirect(request, f"/question-sets/conversations/{set_id}")
    except InvalidInput as e:
        return _sets_page(request, str(e), 422)


@router.get("/conversations/{set_id}")
def show_conversation_set(request: Request, set_id: int):
    conversation_set = container(request).conversation_sets.get(set_id)
    if conversation_set is None:
        return _not_found(request)
    sets = container(request).conversation_sets
    imported = sets.source(conversation_set) is not None
    return render(request, "conversation_set.html", cs=conversation_set, imported=imported,
                  outdated=sets.outdated(conversation_set))  # fmt: skip


@router.post("/conversations/{set_id}/refresh")
def refresh_conversation_set(request: Request, set_id: int):
    try:
        container(request).conversation_sets.refresh(set_id)
    except InvalidInput as e:
        return render(request, "message.html", status_code=422, title=str(e), back="/question-sets")
    return redirect(request, f"/question-sets/conversations/{set_id}")


@router.post("/conversations/{set_id}/delete")
def delete_conversation_set(request: Request, set_id: int):
    container(request).conversation_sets.delete(set_id)
    return redirect(request, "/question-sets")


@router.get("/{set_id}")
def show_set(request: Request, set_id: int):
    question_set = container(request).question_sets.get(set_id)
    if question_set is None:
        return _not_found(request)
    return render(request, "question_set.html", qs=question_set)


@router.post("/{set_id}/delete")
def delete_set(request: Request, set_id: int):
    container(request).question_sets.delete(set_id)
    return redirect(request, "/question-sets")


def _task_page(request: Request, set_id: int, form: TaskForm | None, editing: str | None, error: str = ""):
    question_set = container(request).question_sets.get(set_id)
    if question_set is None:
        return _not_found(request)
    return render(request, "task_form.html", status_code=422 if error else 200, qs=question_set, form=form,
                  editing=editing, error=error, groups=GROUPS, outcomes=OUTCOMES)  # fmt: skip


@router.get("/{set_id}/tasks/new")
def new_task(request: Request, set_id: int):
    return _task_page(request, set_id, None, None)


@router.get("/{set_id}/tasks/{task_id}")
def edit_task(request: Request, set_id: int, task_id: str):
    question_set = container(request).question_sets.get(set_id)
    task = question_set.task(task_id) if question_set else None
    if task is None:
        return _not_found(request)
    return _task_page(request, set_id, TaskForm.of(task), task_id)


@router.post("/{set_id}/tasks")
def save_task(
    request: Request,
    set_id: int,
    editing: str = Form(""),
    id: str = Form(""),
    group: str = Form("basic"),
    question: str = Form(""),
    expected: str = Form("answer"),
    user: str = Form(""),
    also_accept: Annotated[list[str] | None, Form()] = None,
    citations: str = Form(""),
    forbidden: str = Form(""),
    facts: str = Form(""),
    reference_answer: str = Form(""),
    notes: str = Form(""),
):
    form = TaskForm(id=id, group=group, question=question, expected=expected, user=user,
                    also_accept=tuple(also_accept or ()), citations=citations, forbidden=forbidden, facts=facts,
                    reference_answer=reference_answer, notes=notes)  # fmt: skip
    try:
        container(request).question_sets.save_task(set_id, form, replacing=editing or None)
    except InvalidInput as e:
        return _task_page(request, set_id, form, editing or None, str(e))
    return redirect(request, f"/question-sets/{set_id}")


@router.post("/{set_id}/tasks/{task_id}/delete")
def delete_task(request: Request, set_id: int, task_id: str):
    container(request).question_sets.delete_task(set_id, task_id)
    return redirect(request, f"/question-sets/{set_id}")
