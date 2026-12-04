"""Hồ sơ demo: the record of each demo account the test conversations sign in with, read through the backend as that
account. One account opens as its own page or, with `panel=1`, in the side panel (from a conversation set)."""

from fastapi import APIRouter, Request

from .render import container, render

router = APIRouter()


@router.get("/students")
def students(request: Request):
    return render(request, "students.html", cards=container(request).students.cards())


@router.get("/students/{user}")
def student(request: Request, user: str, panel: bool = False):
    profiles = container(request).students
    card = profiles.card(user, profiles.usage().get(user, []))
    template = "student_panel.html" if panel else "student.html"
    return render(request, template, status_code=502 if card.error else 200, card=card)
