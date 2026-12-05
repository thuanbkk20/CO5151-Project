"""Hồ sơ demo: each demo account's record read through the backend as that account (GET /me/record), on a page, in
the side panel and linked from a conversation set. Fake backend on httpx.MockTransport (no network, no LLM)."""

import pytest
from console_fakes import PASSWORD, FakeBackend, signed_in

from co5151_console.adapters.backend_agent import HttpStudentRecords
from co5151_console.adapters.sqlite_store import SqliteStore
from co5151_console.config import Settings
from co5151_console.container import build_container
from co5151_console.ports import BackendError
from co5151_console.services.students import StudentProfiles
from co5151_console.web.app import create_app


def test_records_are_read_signed_in_as_the_account():
    backend = FakeBackend()
    records = HttpStudentRecords("http://backend", "demo", transport=backend.transport())
    assert records.record("sv003")["get_my_academic_summary"]["credits_earned"] == 78
    assert records.record("cvht01") is None  # an advisor has no record of their own
    assert backend.logins == ["sv003", "cvht01"]
    with pytest.raises(BackendError, match="đăng nhập sv003"):
        HttpStudentRecords("http://backend", "sai", transport=backend.transport()).record("sv003")


def test_usage_lists_the_accounts_of_both_test_sets(tmp_path):
    profiles = StudentProfiles(HttpStudentRecords("http://backend", "demo", transport=FakeBackend().transport()),
                               SqliteStore(tmp_path / "c.db"))  # fmt: skip
    usage = profiles.usage()
    assert "H05" in usage["sv001"] and "H31" in usage["sv001"] and usage["cvht01"] == ["H17", "H33"]
    card = profiles.card("sv003", usage["sv003"])
    assert [c["course"] for c in card.failed] == ["MI1003"] and card.decisions[0]["is_warning"] is True


def client(tmp_path, backend: FakeBackend):
    records = HttpStudentRecords("http://backend", "demo", transport=backend.transport())
    settings = Settings(database=tmp_path / "c.db", password=PASSWORD)
    return signed_in(create_app(build_container(settings, records=records)))


def test_pages_show_each_account(tmp_path):
    c = client(tmp_path, FakeBackend())
    page = c.get("/students").text
    assert "Hồ sơ demo" in page and "Lê Văn Cường" in page and "78 / 128" in page and "Cố vấn" in page
    assert 'href="/students/sv003" data-panel' in page

    panel = c.get("/students/sv003?panel=1").text
    assert "<html" not in panel and "Cảnh báo học tập" in panel and "Giáo dục quốc phòng" in panel
    assert "JSON API trả về" in panel and "credits_earned" in panel
    assert "get_advisee_summary" in c.get("/students/cvht01").text


def test_a_backend_failure_is_shown_not_raised(tmp_path):
    class Down(FakeBackend):
        def handle(self, request):
            raise __import__("httpx").ConnectError("down")

    c = client(tmp_path, Down())
    res = c.get("/students/sv003")
    assert res.status_code == 502 and "Không đọc được hồ sơ" in res.text
    assert "không gọi được backend" in c.get("/students").text


def test_a_conversation_set_links_each_account_to_its_record(tmp_path):
    c = client(tmp_path, FakeBackend())
    page = c.post("/question-sets/import-conversations", follow_redirects=True).text
    assert 'href="/students/sv001" data-panel' in page
