"""Prompts pages over the fake backend: list, edit (new version), go back to an old version or the default."""

from console_fakes import PASSWORD, PROMPT_DEFAULTS, TOKEN, FakeBackend, signed_in

from co5151_console.adapters.backend_http import HttpBackendAdmin
from co5151_console.config import Settings
from co5151_console.container import build_container
from co5151_console.services.prompts import diff
from co5151_console.web.app import create_app


def client(tmp_path, backend: FakeBackend):
    admin = HttpBackendAdmin("http://backend", TOKEN, transport=backend.transport())
    return signed_in(create_app(build_container(Settings(database=tmp_path / "c.db", password=PASSWORD), admin=admin)))


def test_edit_a_prompt_then_go_back(tmp_path):
    backend = FakeBackend()
    c = client(tmp_path, backend)
    page = c.get("/prompts").text
    assert "Prompt advisor.system" in page and "Mặc định" in page and 'href="/prompts/verifier.system"' in page

    edit = c.get("/prompts/advisor.system").text
    assert "Bạn là Cố vấn học tập." in edit and "Đang dùng: mặc định trong code" in edit
    saved = c.post("/prompts/advisor.system", data={"text": "Bạn là cố vấn.\r\nViết gọn."}, follow_redirects=False)
    assert saved.status_code == 303 and saved.headers["location"] == "/prompts/advisor.system?saved=v1"
    assert backend.prompt_versions["advisor.system"][0]["author"] == "admin"  # the signed-in operator
    assert backend.prompt_versions["advisor.system"][0]["text"] == "Bạn là cố vấn.\nViết gọn."
    after = c.get(saved.headers["location"]).text
    assert "Đang dùng v1" in after and "Đang dùng: v1" in after and 'class="del"' in after
    assert "v1" in c.get("/prompts").text

    back = c.post("/prompts/advisor.system/active", data={"version": "default"}, follow_redirects=False)
    assert back.headers["location"].endswith("saved=default")
    assert "Đang dùng mặc định." in c.get(back.headers["location"]).text
    assert not backend.prompt_versions["advisor.system"][0]["active"]
    c.post("/prompts/advisor.system/active", data={"version": "1"})
    assert backend.prompt_versions["advisor.system"][0]["active"]


def test_a_refused_prompt_keeps_the_draft(tmp_path):
    c = client(tmp_path, FakeBackend())
    refused = c.post("/prompts/advisor.system", data={"text": "Có CANARY ở đây"})
    assert (
        refused.status_code == 422 and "canary is added by code" in refused.text and "Có CANARY ở đây" in refused.text
    )
    empty = c.post("/prompts/advisor.system", data={"text": "   "})
    assert empty.status_code == 422 and "không được để trống" in empty.text
    assert c.get("/prompts/khong-co").status_code == 404
    assert c.post("/prompts/advisor.system/active", data={"version": "9"}).status_code == 422


def test_prompts_page_says_when_the_backend_is_off(tmp_path):
    c = client(tmp_path, FakeBackend(admin_enabled=False))
    assert "chưa bật API admin" in c.get("/prompts").text


def test_diff_against_the_default():
    assert diff("a\nb", "a\nb") == []
    lines = diff(PROMPT_DEFAULTS["advisor.system"], "Bạn là Cố vấn học tập.\nViết thật gọn.")
    assert [(d.kind, d.text) for d in lines if d.kind != "hunk"] == [
        ("same", "Bạn là Cố vấn học tập."), ("del", "Viết gọn."), ("add", "Viết thật gọn.")]  # fmt: skip
