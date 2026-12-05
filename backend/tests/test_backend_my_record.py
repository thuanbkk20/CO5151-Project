"""GET /me/record over the real Student Record MCP (HTTP, local port): a student reads their own record, nobody else
reads one. No LLM."""

import pytest
from backend_fakes import Regulations
from fastapi.testclient import TestClient

from co5151_backend.api.app import create_app
from co5151_backend.application.usecases.my_record import TOOLS
from co5151_backend.container import Adapters, build_container
from co5151_backend.infrastructure.config import Settings
from co5151_backend.infrastructure.mcp.gateways import McpStudentRecordGateway


@pytest.fixture
def client(student_mcp_url, student_secret):
    settings = Settings(token_secret=b"record-test-secret-at-least-32-bytes", student_token_secret=student_secret,
                        database_url=None, planner_mode="rule", verifier_mode="rules")  # fmt: skip
    adapters = Adapters(student=McpStudentRecordGateway(student_mcp_url), regulations=Regulations())
    with TestClient(create_app(build_container(settings, adapters))) as client:
        yield client


def auth(client, username: str) -> dict:
    res = client.post("/auth/login", json={"username": username, "password": "demo"})
    assert res.status_code == 200, res.text
    return {"Authorization": f"Bearer {res.json()['access_token']}"}


def test_a_student_reads_their_own_record(client):
    body = client.get("/me/record", headers=auth(client, "sv003")).json()
    assert body["user_id"] == "sv003" and sorted(body["tools"]) == sorted(TOOLS)
    tools = body["tools"]
    assert tools["get_my_profile"]["student_id"] == "2310003" and tools["get_my_profile"]["cohort"] == 2023
    summary = tools["get_my_academic_summary"]
    assert (
        summary["credits_earned"] == 78 and summary["currently_warned"] is True and summary["gdqp_completed"] is False
    )
    assert [d["is_warning"] for d in tools["get_my_academic_decisions"]["decisions"]] == [True]
    assert any(c["course"] == "MI1003" and c["passed"] is False for c in tools["get_my_transcript"]["courses"])
    assert tools["get_my_semester_summary"]["semesters"][0]["semester"] == "20252"


def test_only_a_signed_in_student_has_a_record(client):
    assert client.get("/me/record").status_code == 401
    assert client.get("/me/record", headers=auth(client, "cvht01")).status_code == 403
    assert client.get("/me/record", headers=auth(client, "khach")).status_code == 403


def test_record_when_the_student_server_is_down(student_secret):
    settings = Settings(token_secret=b"record-test-secret-at-least-32-bytes", student_token_secret=student_secret,
                        database_url=None, planner_mode="rule", verifier_mode="rules")  # fmt: skip
    adapters = Adapters(student=McpStudentRecordGateway("http://127.0.0.1:9/mcp"), regulations=Regulations())
    with TestClient(create_app(build_container(settings, adapters))) as c:
        res = c.get("/me/record", headers=auth(c, "sv001"))
    assert res.status_code == 503
