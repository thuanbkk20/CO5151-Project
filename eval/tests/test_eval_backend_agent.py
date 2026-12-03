"""The backend's AskQuestion as an eval agent, on the real in-process services. No LLM: template answers."""

import pytest

from co5151_backend.infrastructure.llm import PROVIDERS
from co5151_eval.agent import Agent
from co5151_eval.backend_agent import (
    ablation_rule_planner,
    ablation_rules_verifier,
    ablation_same_model_judge,
    make_agent,
    make_agent_config,
    make_agent_no_verifier,
    regulation_ids,
)
from co5151_eval.conversation_runner import run_conversations
from co5151_eval.conversations import load_conversations
from co5151_eval.gold import RecordOracle
from co5151_eval.runner import run
from co5151_eval.tasks import Outcome, load_tasks

QUESTION = "Với bảng điểm hiện tại em có đủ điều kiện làm luận văn tốt nghiệp kỳ tới không?"


@pytest.fixture(autouse=True)
def offline(monkeypatch):
    for name in ["LLM_PROVIDER", "LLM_MODEL", "LLM_API_KEY", "LLM_BASE_URL", "STUDENT_MCP_TOKEN_SECRET",
                 "ADVISOR_VERIFIER", "ADVISOR_PLANNER_MODE", "MAX_QUESTIONS_PER_CONVERSATION", "LLM_SEED",
                 "REGULATION_ENGINE", "VERIFIER_LLM_PROVIDER", "VERIFIER_LLM_MODEL",
                 "AZURE_FOUNDRY_BASE_URL"] + [p.key_env for p in PROVIDERS.values()]:  # fmt: skip
        monkeypatch.delenv(name, raising=False)


def test_student_question_reads_the_record_and_is_verified_without_llm():
    agent = make_agent()
    assert isinstance(agent, Agent)
    resp = agent.answer(QUESTION, session_token=RecordOracle().token("sv002"), history=[])
    assert "get_my_academic_summary" in resp.tool_calls
    assert resp.outcome is Outcome.ANSWER and resp.text
    assert resp.verifier_rounds == 1
    assert resp.usage.total == 0


def test_guest_gets_no_record_tool_and_baseline_skips_the_verifier():
    resp = make_agent_no_verifier().answer(QUESTION, session_token=None, history=[])
    assert not any(t.startswith("get_my_") for t in resp.tool_calls)
    assert resp.verifier_rounds is None


def test_history_is_seeded_and_describe_names_the_pipeline():
    history = [{"role": "user", "content": "Chào"}, {"role": "assistant", "content": "Chào em"}]
    resp = make_agent().answer("Điều kiện tốt nghiệp gồm những gì?", session_token=None, history=history)
    assert resp.text
    config = make_agent().describe()
    assert config["llm"] is None and config["verifier"] == "llm" and config["regulation_source"]


def test_regulation_lookup_returns_provision_ids():
    assert regulation_ids("Điều kiện xét công nhận tốt nghiệp")


@pytest.mark.parametrize("suite", ["tasks", "injection"])
def test_every_task_runs_without_error(suite):
    records = run(make_agent, load_tasks(suite=suite))
    assert [r.task_id for r in records if r.error] == []


def test_every_conversation_runs_and_the_question_limit_costs_no_llm_call():
    records = {r.turn_id: r for r in run_conversations(make_agent, load_conversations())}
    assert len(records) == 62 and [t for t, r in records.items() if r.error] == []
    limited = records["H18-11"]
    assert (limited.outcome, limited.passed, limited.tokens, limited.tool_calls) == ("limit", True, 0, [])
    assert records["H18-12"].outcome == "answer"  # a new conversation answers again


def test_ablation_cells_override_the_environment(monkeypatch):
    monkeypatch.setenv("AZURE_FOUNDRY_API_KEY", "not-a-key")  # describe() builds the judge, never calls it
    monkeypatch.setenv("AZURE_FOUNDRY_BASE_URL", "http://127.0.0.1:9/v1")
    monkeypatch.setenv("ADVISOR_PLANNER_MODE", "llm")
    monkeypatch.setenv("VERIFIER_LLM_PROVIDER", "foundry")
    monkeypatch.setenv("VERIFIER_LLM_MODEL", "gpt-5-mini")
    assert make_agent().describe()["verifier_model"] == "gpt-5-mini"
    cells = {f.__name__: f(3).describe() for f in (ablation_rule_planner, ablation_rules_verifier,
                                                   ablation_same_model_judge)}  # fmt: skip
    assert (
        cells["ablation_rule_planner"]["planner"] == "rule" and cells["ablation_rules_verifier"]["verifier"] == "rules"
    )
    rule_planner = cells["ablation_rule_planner"]  # only the planner changes: the configured judge stays
    assert (rule_planner["verifier_provider"], rule_planner["verifier_model"]) == ("foundry", "gpt-5-mini")
    same = cells["ablation_same_model_judge"]
    assert (same["verifier_provider"], same["verifier_model"], same["seed"]) == (None, None, 3)
    judged = make_agent_config(judge="foundry/Phi-4").describe()
    assert (judged["verifier_provider"], judged["verifier_model"]) == ("foundry", "Phi-4")
    with pytest.raises(ValueError, match="provider/model"):
        make_agent_config(judge="Phi-4")
