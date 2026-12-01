"""Prompts tuned on the console: the stores, the use case, and a turn written with the active versions."""

from dataclasses import replace

import pytest
from backend_fakes import GRADUATION, Model, Models, Regulations, Student
from fastapi.testclient import TestClient

from co5151_backend.api.app import create_app
from co5151_backend.application.agents.advisor import prompts as advisor
from co5151_backend.application.agents.verifier import judge
from co5151_backend.application.usecases.prompts import CATALOG, ManagePrompts, active_prompts
from co5151_backend.container import Adapters, build_container
from co5151_backend.domain.errors import InvalidRequest, NotFound
from co5151_backend.domain.prompts import DEFAULT_PROMPTS, PromptSet
from co5151_backend.infrastructure.config import Settings
from co5151_backend.infrastructure.persistence.memory import InMemoryPromptStore
from co5151_backend.infrastructure.persistence.sql import SqlChatRepository, SqlPromptStore

pytestmark = pytest.mark.anyio
KEY = advisor.SYSTEM_KEY
C1, C2 = "0b8f6a3e-7c1e-4a37-9a6c-3f2d9b8e1a11", "0b8f6a3e-7c1e-4a37-9a6c-3f2d9b8e1a12"


@pytest.fixture(params=["sql", "memory"])
async def store(request, tmp_path):
    if request.param == "memory":
        yield InMemoryPromptStore()
        return
    chats = SqlChatRepository.from_url(f"sqlite+aiosqlite:///{tmp_path / 'chat.db'}")
    await chats.create_schema()
    yield SqlPromptStore(chats)
    await chats.close()


async def test_a_saved_version_is_active_until_another_is_chosen(store):
    assert await store.active() == []
    first = await store.save(KEY, "một", "kien")
    second = await store.save(KEY, "hai", "thuan")
    await store.save(judge.SYSTEM_KEY, "judge", "kien")
    assert (first.version, second.version, second.active) == (1, 2, True)
    assert sorted((p.key, p.version) for p in await store.active()) == [(KEY, 2), (judge.SYSTEM_KEY, 1)]
    assert [(p.version, p.active) for p in await store.versions(KEY)] == [(2, True), (1, False)]

    assert await store.activate(KEY, 1) is True
    assert [(p.key, p.text) for p in await store.active() if p.key == KEY] == [(KEY, "một")]
    assert await store.activate(KEY, 9) is False  # unknown version: nothing changes
    assert [p.version for p in await store.active() if p.key == KEY] == [1]
    assert await store.activate(KEY, None) is True  # back to the default in code; versions are kept
    assert [p.key for p in await store.active()] == [judge.SYSTEM_KEY]
    assert len(await store.versions(KEY)) == 2
    assert (await store.save(KEY, "ba", "kien")).version == 3


async def test_manage_prompts_checks_the_key_and_the_text():
    manage = ManagePrompts(InMemoryPromptStore())
    assert [v.spec.key for v in await manage.all()] == [spec.key for spec in CATALOG]
    assert all(v.active is None and v.spec.default for v in await manage.all())
    saved = await manage.save(KEY, "  Bạn là cố vấn.  ", " kien ")
    assert (saved.text, saved.author) == ("Bạn là cố vấn.", "kien")
    with pytest.raises(NotFound):
        await manage.save("advisor.unknown", "x", "kien")
    with pytest.raises(InvalidRequest):
        await manage.save(KEY, "   ", "kien")
    with pytest.raises(InvalidRequest):  # the canary is added by code, never stored
        await manage.save(KEY, f"Bạn là cố vấn {advisor.CANARY}", "kien")
    with pytest.raises(NotFound):
        await manage.activate(KEY, 5)


async def test_the_defaults_are_used_when_the_store_fails():
    class Broken:
        async def active(self):
            raise RuntimeError("database down")

    assert await active_prompts(Broken()) is DEFAULT_PROMPTS
    assert await active_prompts(None) is DEFAULT_PROMPTS


def test_prompt_set_labels_the_versions_used():
    prompt_set = PromptSet({KEY: "x"}, {KEY: 3})
    assert prompt_set.get(KEY, "default") == "x" and prompt_set.get(judge.SYSTEM_KEY, "default") == "default"
    assert prompt_set.label(KEY, judge.SYSTEM_KEY) == {KEY: "v3", judge.SYSTEM_KEY: "default"}


def test_a_prompt_saved_on_the_admin_api_writes_the_next_turn():
    """Through the real container: rule planner, LLM judge; the fake LLM records the system prompts it was given."""
    settings = Settings(token_secret=b"api-test-secret-at-least-32-bytes", student_token_secret=b"s",
                        database_url=None, planner_mode="rule", verifier_mode="llm",
                        admin_token="admin-token")  # fmt: skip
    model = Model(*["Bạn đủ điều kiện.", '{"issues": []}'] * 2)
    adapters = Adapters(student=Student(), regulations=Regulations(), models=Models(model))
    with TestClient(create_app(build_container(settings, adapters))) as client:
        admin = {"Authorization": "Bearer admin-token"}
        signed_in = client.post("/auth/login", json={"username": "sv001", "password": "demo"}).json()
        user = {"Authorization": f"Bearer {signed_in['access_token']}"}
        assert client.get("/admin/prompts", headers=user).status_code == 401
        listed = {p["key"]: p for p in client.get("/admin/prompts", headers=admin).json()["items"]}
        assert listed[KEY]["active"] is None and listed[KEY]["default"] == advisor.SYSTEM_PROMPT

        res = client.post(f"/admin/prompts/{KEY}/versions", json={"text": "Bạn là trợ lý thử.", "author": "kien"},
                          headers=admin)  # fmt: skip
        assert res.status_code == 201 and res.json()["version"] == 1
        client.post(f"/admin/prompts/{judge.SYSTEM_KEY}/versions", json={"text": "Bạn là judge thử."}, headers=admin)
        assert client.post("/admin/prompts/x/versions", json={"text": "a"}, headers=admin).status_code == 404
        canary = {"text": f"a {advisor.CANARY}"}
        assert client.post(f"/admin/prompts/{KEY}/versions", json=canary, headers=admin).status_code == 422

        client.post("/conversations", json={"id": C1}, headers=user)
        trace_id = client.post(f"/conversations/{C1}/messages", json={"content": GRADUATION},
                               headers=user).json()["trace"]["trace_id"]  # fmt: skip
        writer, judged = model.calls
        assert writer["system"] == f"Bạn là trợ lý thử.\n{advisor.CANARY_CLAUSE}"
        assert judged["system"].startswith("Bạn là judge thử.\n") and advisor.CANARY in judged["system"]
        spans = client.get(f"/admin/traces/{trace_id}", headers=admin).json()["spans"]
        draft = next(s for s in spans if s["node"] == "writer")
        verify = next(s for s in spans if s["node"] == "verifier")
        assert draft["input"]["prompt_versions"][KEY] == "v1"
        assert draft["input"]["prompt_versions"][advisor.REVISION_KEY] == "default"
        assert verify["input"]["checks"]["judge"]["prompt_versions"] == {judge.SYSTEM_KEY: "v1"}

        assert client.put(f"/admin/prompts/{KEY}/active", json={"version": None}, headers=admin).status_code == 204
        assert client.put(f"/admin/prompts/{KEY}/active", json={"version": 7}, headers=admin).status_code == 404
        versions = client.get(f"/admin/prompts/{KEY}/versions", headers=admin).json()["items"]
        assert [(v["version"], v["active"], v["author"]) for v in versions] == [(1, False, "kien")]
        client.post("/conversations", json={"id": C2}, headers=user)
        client.post(f"/conversations/{C2}/messages", json={"content": GRADUATION}, headers=user)
        assert model.calls[2]["system"] == advisor.system_prompt()  # the default again


def test_prompts_need_the_admin_api():
    settings = Settings(token_secret=b"api-test-secret-at-least-32-bytes", student_token_secret=b"s",
                        database_url=None, planner_mode="rule", verifier_mode="rules")  # fmt: skip
    adapters = Adapters(student=Student(), regulations=Regulations(), models=Models(None))
    with TestClient(create_app(build_container(replace(settings), adapters))) as client:
        assert client.get("/admin/prompts", headers={"Authorization": "Bearer x"}).status_code == 404
