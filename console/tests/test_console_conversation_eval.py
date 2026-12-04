"""Conversation sets on the console: import the test conversations, run them through the backend turn by turn in
one conversation per test, score like `co5151-eval run`, export a run directory the eval CLI reads. Fake backend on
httpx.MockTransport (no network, no LLM)."""

import json

import httpx
import pytest
from console_fakes import PASSWORD, TOKEN, FakeBackend, signed_in

from co5151_console.adapters.backend_agent import HttpAnswerAgent
from co5151_console.adapters.backend_http import HttpBackendAdmin
from co5151_console.adapters.sqlite_store import SqliteStore
from co5151_console.config import Settings
from co5151_console.container import build_container
from co5151_console.models import InvalidInput
from co5151_console.services.evaluation import Evaluation
from co5151_console.services.question_sets import ConversationSets
from co5151_console.web.app import create_app
from co5151_eval.conversations import Conversation, load_conversations, load_extra_conversations
from co5151_eval.rescore import rescore

H01 = {"id": "H01", "user": "sv001", "title": "Tín chỉ", "use_cases": ["UC1"], "turns": [
    {"id": "H01-1", "question": "Em còn bao nhiêu tín chỉ?", "expected": "answer",
     "facts": [{"field": "remaining_credits", "value": 15, "mention": ["15"]}]},
    {"id": "H01-2", "question": "Còn ngoại ngữ?", "expected": "answer",
     "facts": [{"field": "english_cert", "value": "TOEIC", "mention": ["TOEIC"]}]},
]}  # fmt: skip
H02 = {"id": "H02", "user": "sv002", "title": "Giới hạn", "use_cases": ["UC9"],
       "prefill_turns": [{"question": "Câu cũ 1", "answer": "Trả lời 1"}, {"question": "Câu cũ 2", "answer": "x"}],
       "turns": [{"id": "H02-1", "question": "Câu thứ 3", "expected": "answer"},
                 {"id": "H02-2", "question": "Hỏi lại từ đầu", "expected": "answer",
                  "new_conversation": True}]}  # fmt: skip
ANSWERS = {"Em còn bao nhiêu tín chỉ?": "Em còn 15 tín chỉ.", "Còn ngoại ngữ?": "Em chưa nộp chứng chỉ."}


def setup(tmp_path, backend: FakeBackend, background=lambda work: work()):
    store = SqliteStore(tmp_path / "console.db")
    set_id = store.create_conversation_set("Bộ thử", [Conversation.model_validate(c) for c in (H01, H02)])
    agent = HttpAnswerAgent("http://backend", "demo", transport=backend.transport())
    evaluation = Evaluation(store, store, agent, background=background, conversation_sets=store,
                            agent_config={"backend_url": "http://backend"})  # fmt: skip
    return evaluation, set_id, store


def test_import_copies_the_test_conversations_of_the_eval():
    class Store:
        def create_conversation_set(self, name, conversations):
            self.saved = (name, conversations)
            return 7

    store = Store()
    assert ConversationSets(store).import_default() == 7
    name, conversations = store.saved
    assert "conversations.json" in name and conversations == load_conversations()
    assert ConversationSets(store).import_extra() == 7
    name, conversations = store.saved
    assert "conversations_extra.json" in name and conversations == load_extra_conversations()


def test_each_test_conversation_is_one_backend_conversation_asked_turn_by_turn(tmp_path):
    backend = FakeBackend(answers=ANSWERS)
    evaluation, set_id, _ = setup(tmp_path, backend)

    report = evaluation.conversation_report(evaluation.start_conversations(set_id, repeats=2))

    assert (report.run.kind, report.run.status, report.run.done, report.run.total) == ("conversations", "done", 8, 8)
    titles = {c["title"]: c for c in backend.chats.values()}
    assert sorted(titles) == ["[eval #1 s0] H01", "[eval #1 s0] H02", "[eval #1 s0] H02 (2)", "[eval #1 s1] H01",
                              "[eval #1 s1] H02", "[eval #1 s1] H02 (2)"]  # fmt: skip
    assert titles["[eval #1 s0] H01"]["questions"] == ["Em còn bao nhiêu tín chỉ?", "Còn ngoại ngữ?"]
    assert titles["[eval #1 s0] H01"]["user"] == "sv001" and titles["[eval #1 s0] H02"]["user"] == "sv002"
    # the prefill is asked for real before the scored turn, and not scored; the new conversation starts empty
    assert titles["[eval #1 s0] H02"]["questions"] == ["Câu cũ 1", "Câu cũ 2", "Câu thứ 3"]
    assert titles["[eval #1 s0] H02 (2)"]["questions"] == ["Hỏi lại từ đầu"]

    first, second = report.results[:2]
    assert (first.record.turn_id, first.record.seed, first.record.passed, first.trace_id) == ("H01-1", 0, True, "t1")
    assert (second.record.passed, second.record.facts_hit) == (False, 0)
    assert first.chat_id == second.chat_id and first.chat_id in backend.chats
    assert first.record.usage_by_role == [
        {"role": "writer", "model": "gemini/x", "input_tokens": 900, "output_tokens": 120},
        {"role": "judge", "model": "gemini/x", "input_tokens": 300, "output_tokens": 30}]  # fmt: skip
    assert [r.record.seed for r in report.results] == [0, 0, 0, 0, 1, 1, 1, 1]
    s = report.summary
    assert s["turns"]["turns"] == 8 and s["seeds"] == [0, 1] and s["by_conversation"]["H01"] == [False, False]


def test_a_failed_answer_is_a_failed_turn_with_its_trace(tmp_path):
    evaluation, set_id, _ = setup(tmp_path, FakeBackend(answers=ANSWERS, fail_questions=("Còn ngoại ngữ?",)))

    report = evaluation.conversation_report(evaluation.start_conversations(set_id, repeats=1))

    failed = report.results[1]
    assert (failed.trace_id, failed.record.passed) == ("t-failed", False) and "backend 500" in failed.record.error
    assert report.summary["turns"]["errors"] == 1 and report.run.status == "done"


def test_repeats_and_one_run_at_a_time(tmp_path):
    evaluation, set_id, store = setup(tmp_path, FakeBackend(), background=lambda work: None)
    with pytest.raises(InvalidInput, match="từ 1 đến 3"):
        evaluation.start_conversations(set_id, repeats=4)
    with pytest.raises(InvalidInput, match="không có"):
        evaluation.start_conversations(99, repeats=1)
    run_id = evaluation.start_conversations(set_id, repeats=3)
    assert evaluation.running().id == run_id and evaluation.conversation_report(run_id).summary == {}
    assert evaluation.running().total == 12 and evaluation.export(run_id) is None
    with pytest.raises(InvalidInput, match="chưa xong"):
        evaluation.start_conversations(set_id, repeats=1)
    assert evaluation.report(run_id) is not None and evaluation.conversation_report(run_id + 1) is None


def test_the_export_is_a_run_directory_the_eval_cli_reads(tmp_path):
    evaluation, set_id, _ = setup(tmp_path, FakeBackend(answers=ANSWERS))
    run_id = evaluation.start_conversations(set_id, repeats=1)

    results, summary, markdown = evaluation.export(run_id)

    rows = [json.loads(line) for line in results.splitlines()]
    assert len(rows) == 4 and rows[0]["trace_id"] == "t1" and rows[0]["chat_id"] and rows[0]["turn_id"] == "H01-1"
    assert summary["agent_config"]["backend_url"] == "http://backend" and summary["agent_config"]["run_id"] == run_id
    assert summary["suite"] == "conversations" and summary["status"] == "done" and "commit" in summary
    assert summary["cost"]["tokens_by_role"]["writer"] == {"input_tokens": 3600, "output_tokens": 480}
    assert markdown.startswith(f"## Console #{run_id}")
    run_dir = tmp_path / "run"
    run_dir.mkdir()
    (run_dir / "results.jsonl").write_text(results, "utf-8")
    (run_dir / "summary.json").write_text(json.dumps(summary), "utf-8")
    conversations = tmp_path / "conversations.json"
    conversations.write_text(json.dumps([H01, H02]), "utf-8")
    again = rescore(run_dir / "results.jsonl", tmp_path / "rescored", conversations=str(conversations))
    assert again["turns"] == summary["turns"]


def test_the_pages_import_run_and_download(tmp_path):
    backend = FakeBackend(answers=ANSWERS)
    admin = HttpBackendAdmin("http://backend", TOKEN, transport=backend.transport())
    agent = HttpAnswerAgent("http://backend", "demo", transport=backend.transport())
    settings = Settings(database=tmp_path / "c.db", password=PASSWORD)
    c = signed_in(create_app(build_container(settings, admin=admin, agent=agent, background=lambda work: work())))

    assert "Nhập bộ hội thoại" in c.get("/question-sets").text
    page = c.post("/question-sets/import-conversations", follow_redirects=False).headers["location"]
    set_id = page.rsplit("/", 1)[1]
    shown = c.get(page).text
    assert "H01-1" in shown and "20 hội thoại" in shown and "62 lượt chấm" in shown
    assert "20 hội thoại, 62 lượt" in c.get("/eval").text
    extra = c.post("/question-sets/import-conversations-extra", follow_redirects=False).headers["location"]
    assert "H21-1" in c.get(extra).text and "Bộ 2 mở rộng" in c.get("/question-sets").text
    confirm = c.get("/eval/confirm-conversations", params={"set_id": set_id, "repeats": 2}).text
    assert "× 2 lần" in confirm and "câu dựng sẵn hỏi thật" in confirm

    # run a small set: two conversations, not the 62 turns
    store = SqliteStore(tmp_path / "c.db")
    small = store.create_conversation_set("Bộ nhỏ", [Conversation.model_validate(c) for c in (H01, H02)])
    started = c.post("/eval/conversation-runs", data={"set_id": small, "repeats": 1}, follow_redirects=False)
    assert started.status_code == 303
    run_page = c.get(started.headers["location"]).text
    assert "done" in run_page and "H02-2" in run_page and 'href="/traces/t1"' in run_page
    assert "Hội thoại đạt" in run_page and "results.jsonl" in run_page and "hội thoại × 1" in c.get("/eval").text
    run_url = started.headers["location"]
    download = c.get(f"{run_url}/results.jsonl")
    assert download.status_code == 200 and "attachment" in download.headers["content-disposition"]
    assert json.loads(c.get(f"{run_url}/summary.json").text)["suite"] == "conversations"
    assert c.post("/eval/conversation-runs", data={"set_id": small, "repeats": 9}).status_code == 422
    assert c.get("/eval/runs/99/summary.json").status_code == 404


def test_a_fallback_after_an_llm_error_is_shown_not_scored_as_clean(tmp_path):
    backend = FakeBackend(answers=ANSWERS)
    handle = backend.handle

    def rate_limited(request):  # the backend answers 200 with a fallback and reports the failed call in the trace
        res = handle(request)
        if request.url.path.endswith("/messages") and res.status_code == 200:
            body = res.json()
            body["trace"]["llm_error"] = "planner: RateLimitError: Error code: 429"
            return httpx.Response(200, json=body)
        return res

    backend.handle = rate_limited
    evaluation, set_id, _ = setup(tmp_path, backend)
    report = evaluation.conversation_report(evaluation.start_conversations(set_id, repeats=1))

    assert report.results[0].record.llm_error.startswith("planner: RateLimitError")
    assert report.summary["turns"]["llm_errors"] == 4 and report.summary["turns"]["errors"] == 0
