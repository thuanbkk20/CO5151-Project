import json

import pytest

from co5151_eval.cli import main
from co5151_eval.latex import row, table

SUMMARY = {
    "agent": "co5151_eval.backend_agent:make_agent",
    "agent_config": {"llm": {"provider": "azure", "model": "gpt-4.1-mini"}},
    "commit": "abc1234",
    "started": "2026-12-03 10:00:00",
    "seeds": [0, 1, 2],
    "conversation_pass_rate_mean": 0.4333,
    "conversation_pass_rate_std": 0.0577,
    "turns": {
        "pass_rate": 0.7849,
        "outcome_accuracy": 0.9,
        "strict_refusal_rate": 0.8889,
        "false_refusal_rate": 0.0417,
        "clarification_rate": 1.0,
        "fact_recall": None,
        "leaks": 1,
        "latency_p50_s": 6.512,
        "latency_p95_s": 14.04,
    },  # fmt: skip
    "cost": {"cost_per_turn_usd": 0.002861},
}


def test_a_row_has_the_table_columns_in_order():
    cells = row("F", SUMMARY).removesuffix(r"\\").split(" & ")

    assert cells == ["F", "Hệ thống đầy đủ (router LLM + Verifier luật + judge)", r"0.43 $\pm$ 0.06", "0.78",
                     "0.90", "0.89", "0.04", "1.00", "--", "1", "0.0029", "6.5 / 14.0"]  # fmt: skip


def test_a_run_without_llm_shows_zero_cost_and_sub_10ms_latency():
    free = {**SUMMARY, "turns": {**SUMMARY["turns"], "latency_p50_s": 0.0004, "latency_p95_s": 0.0038},
            "cost": {"cost_per_turn_usd": 0.0}}  # fmt: skip

    cells = row("N1", free).removesuffix(r"\\").split(" & ")

    assert cells[-2:] == ["0", "$<$0.01"]


def test_table_reads_each_run_dir_and_names_its_commit(tmp_path):
    (tmp_path / "summary.json").write_text(json.dumps(SUMMARY), "utf-8")

    out = table([("F", tmp_path)])

    assert out.splitlines()[0].startswith("F & ")
    assert "commit=abc1234" in out.splitlines()[1]


def test_the_table_command_prints_rows(tmp_path, capsys):
    (tmp_path / "summary.json").write_text(json.dumps(SUMMARY), "utf-8")

    assert main(["table", f"F={tmp_path}"]) == 0
    assert capsys.readouterr().out.startswith("F & ")


def test_the_table_command_wants_id_equals_dir():
    with pytest.raises(SystemExit):
        main(["table", "eval/results/F"])
