"""Grading a conversation run again with the code's gold (no LLM call), a person grading turns next to the machine,
and bringing an imported conversation set up to the eval's. Fake backend on httpx.MockTransport (no network, no LLM)."""

import json

import pytest
from console_fakes import PASSWORD, TOKEN, FakeBackend, signed_in
from test_console_conversation_eval import ANSWERS, H01, H02, setup

from co5151_console.adapters.backend_agent import HttpAnswerAgent
from co5151_console.adapters.backend_http import HttpBackendAdmin
from co5151_console.adapters.sqlite_store import SqliteStore
from co5151_console.config import Settings
from co5151_console.container import build_container
from co5151_console.models import InvalidInput
from co5151_console.services.evaluation import Evaluation
from co5151_console.services.question_sets import CONVERSATION_SET_NAME, ConversationSets
from co5151_console.web.app import create_app
from co5151_eval.conversations import Conversation, load_conversations

# The gold now: H01-2 had nothing to check but its outcome; it must now say the certificate is missing
H01_NOW = {**H01, "turns": [H01["turns"][0], {**H01["turns"][1], "facts": [], "reference_answer": "Chưa nộp.",
                                              "points": [{"point": "chưa nộp", "mention": ["chưa nộp"]},
                                                         {"point": "TOEIC 600", "mention": ["600"]}]}]}  # fmt: skip


def gold():
    return [Conversation.model_validate(c) for c in (H01_NOW, H02)]


def run_once(tmp_path):
    evaluation, set_id, store = setup(tmp_path, FakeBackend(answers=ANSWERS))
    evaluation = Evaluation(store, store, evaluation._agent, background=lambda work: work(), conversation_sets=store,
                            gold=gold)  # fmt: skip
    return evaluation, evaluation.start_conversations(set_id, repeats=1), store


def by_turn(report):
    return {r.record.turn_id: r for r in report.results}


def test_rescore_makes_a_new_run_with_the_same_answers_and_the_new_gold(tmp_path):
    evaluation, run_id, store = run_once(tmp_path)
    before = evaluation.conversation_report(run_id)
    evaluation.review(run_id, 0, verdict="fail", note="sai", corrected_answer="", reviewer="kien")

    new_id = evaluation.rescore(run_id)

    after = evaluation.conversation_report(new_id)
    assert after.run.rescored_from == run_id and after.run.status == "done" and after.run.commit == before.run.commit
    old, new = by_turn(before)["H01-2"], by_turn(after)["H01-2"]
    assert (new.record.text, new.trace_id, new.chat_id, new.record.tokens) == (
        old.record.text, old.trace_id, old.chat_id, old.record.tokens)  # fmt: skip
    assert (old.record.points_total, new.record.points_hit, new.record.points_total) == (0, 1, 2)
    assert new.record.passed is False  # "TOEIC 600" is missing
    assert [r.record for r in evaluation.conversation_report(run_id).results] == [r.record for r in before.results]
    assert after.reviews[0].note == "sai" and after.reviews[0].verdict is False  # reviews come along
    assert [r.position for r in after.results] == [r.position for r in before.results]


def test_rescore_refuses_a_running_or_unknown_run(tmp_path):
    evaluation, run_id, store = run_once(tmp_path)
    with pytest.raises(InvalidInput):
        evaluation.rescore(999)
    running = store.create_conversation_run("Bộ thử", 4, 1, None)
    with pytest.raises(InvalidInput):
        evaluation.rescore(running)


def test_a_turn_shows_what_the_machine_checked_against_the_gold_now(tmp_path):
    evaluation, run_id, _ = run_once(tmp_path)
    view = evaluation.turn(run_id, 1)
    assert view.result.record.turn_id == "H01-2" and view.turn.reference_answer == "Chưa nộp."
    assert [(p.point, ok) for p, ok in view.points] == [("chưa nộp", True), ("TOEIC 600", False)]
    assert not view.question_changed and evaluation.turn(run_id, 99) is None


def test_a_review_overrides_the_machine_in_the_second_summary_only(tmp_path):
    evaluation, run_id, _ = run_once(tmp_path)
    machine = evaluation.conversation_report(run_id)
    assert machine.reviewed == {}
    failed = [r.position for r in machine.results if r.record.passed is not True]
    for position in failed:
        evaluation.review(run_id, position, verdict="pass", note="đúng ý", corrected_answer="", reviewer="kien")

    report = evaluation.conversation_report(run_id)
    assert report.summary == machine.summary  # the machine's numbers do not change
    assert report.reviewed["turns"]["pass_rate"] == 1.0
    assert report.reviews[failed[0]].reviewer == "kien" and report.reviews[failed[0]].updated_at


def test_keeping_the_machine_verdict_with_no_note_removes_the_review(tmp_path):
    evaluation, run_id, _ = run_once(tmp_path)
    evaluation.review(run_id, 1, verdict="machine", note="xem lại", corrected_answer="", reviewer="kien")
    assert evaluation.conversation_report(run_id).reviews[1].verdict is None
    assert evaluation.conversation_report(run_id).reviewed == {}  # a note alone changes no verdict
    evaluation.review(run_id, 1, verdict="machine", note=" ", corrected_answer="Chưa nộp.", reviewer="kien")
    assert evaluation.conversation_report(run_id).reviews == {}  # the reference answer as is is not a correction
    with pytest.raises(InvalidInput):
        evaluation.review(run_id, 1, verdict="maybe", note="", corrected_answer="", reviewer="kien")
    with pytest.raises(InvalidInput):
        evaluation.review(run_id, 42, verdict="pass", note="", corrected_answer="", reviewer="kien")


def test_reviews_and_the_export_keep_the_person_grade(tmp_path):
    evaluation, run_id, _ = run_once(tmp_path)
    evaluation.review(run_id, 1, verdict="pass", note="ý đúng", corrected_answer="Chưa nộp, cần TOEIC 600.",
                      reviewer="kien")  # fmt: skip

    [row] = evaluation.reviews_export(run_id)
    assert row["turn_id"] == "H01-2" and row["answer"] == "Em chưa nộp chứng chỉ." and row["human_passed"] is True
    assert row["corrected_answer"] == "Chưa nộp, cần TOEIC 600." and row["reference_answer"] == "Chưa nộp."
    lines, summary, _ = evaluation.export(run_id)
    rows = [json.loads(line) for line in lines.splitlines()]
    assert rows[1]["human_passed"] is True and rows[1]["human_note"] == "ý đúng" and "human_passed" not in rows[0]
    assert summary["after_review"]["reviews"] == 1 and evaluation.reviews_export(999) is None


def test_an_imported_set_is_brought_up_to_the_eval(tmp_path):
    store = SqliteStore(tmp_path / "c.db")
    sets = ConversationSets(store)
    old = [c.model_copy(update={"title": "cũ"}) for c in load_conversations()[:2]]
    set_id = store.create_conversation_set(CONVERSATION_SET_NAME, old)
    assert sets.outdated(sets.get(set_id))

    sets.refresh(set_id)

    assert not sets.outdated(sets.get(set_id)) and sets.get(set_id).conversations == load_conversations()
    other = store.create_conversation_set("Bộ tự làm", old)
    assert not sets.outdated(sets.get(other))
    with pytest.raises(InvalidInput):
        sets.refresh(other)


def test_the_pages_rescore_review_and_refresh(tmp_path):
    backend = FakeBackend(answers=ANSWERS)
    admin = HttpBackendAdmin("http://backend", TOKEN, transport=backend.transport())
    agent = HttpAnswerAgent("http://backend", "demo", transport=backend.transport())
    settings = Settings(database=tmp_path / "c.db", password=PASSWORD)
    c = signed_in(create_app(build_container(settings, admin=admin, agent=agent, background=lambda work: work())))
    store = SqliteStore(tmp_path / "c.db")
    small = store.create_conversation_set("Bộ nhỏ", [Conversation.model_validate(x) for x in (H01, H02)])
    run_url = c.post("/eval/conversation-runs", data={"set_id": small, "repeats": 1},
                     follow_redirects=False).headers["location"]  # fmt: skip

    page = c.get(run_url).text
    assert "Người chấm" in page and "Ý phải có" in page and "Chấm lại theo luật hiện tại" in page
    assert f'href="{run_url}/turns/1" data-panel' in page and "Sau người chấm" in page
    panel = c.get(f"{run_url}/turns/1", params={"panel": 1}).text
    assert "Em chưa nộp chứng chỉ." in panel and "Máy chấm" in panel and 'name="verdict"' in panel
    assert "<html" not in panel and "<html" in c.get(f"{run_url}/turns/1").text
    saved = c.post(f"{run_url}/turns/1/review", data={"verdict": "fail", "note": "thiếu ý", "corrected_answer": ""},
                   follow_redirects=False)  # fmt: skip
    assert saved.status_code == 303 and saved.headers["location"].endswith("#t1")
    assert "thiếu ý" in c.get(f"{run_url}/turns/1").text
    [review] = json.loads(c.get(f"{run_url}/reviews.json").text)
    assert review["human_passed"] is False and review["reviewer"] == "admin"
    assert c.post(f"{run_url}/turns/1/review", data={"verdict": "x"}).status_code == 422
    assert c.get(f"{run_url}/turns/99").status_code == 404

    rescored = c.post(f"{run_url}/rescore", follow_redirects=False)
    assert rescored.status_code == 303
    assert "chấm lại từ" in c.get(rescored.headers["location"]).text and "chấm lại từ #" in c.get("/eval").text

    imported = c.post("/question-sets/import-conversations", follow_redirects=False).headers["location"]
    shown = c.get(imported).text
    assert "Cập nhật từ eval" in shown and "12 học kỳ" in shown and "khác bản trong eval" not in shown
    assert c.post(f"{imported}/refresh", follow_redirects=False).status_code == 303
    assert c.post(f"/question-sets/conversations/{small}/refresh").status_code == 422
