"""Rows of the report's main results table (LaTeX), read from the `summary.json` of each run.

The numbers in the report come from here, not from copying by hand: `co5151-eval table F=<run dir> B3=<run dir> ...`.
"""

import json
from pathlib import Path
from typing import Any

# Name column of the table, by `--agent` factory
AGENT_NAMES = {
    "co5151_eval.backend_agent:make_agent": "Hệ thống đầy đủ (router LLM + Verifier luật + judge)",
    "co5151_eval.backend_agent:make_agent_no_verifier": "Agent đơn (không Verifier)",
    "co5151_eval.baselines:zero_shot": "Zero-shot, cùng model",
    "co5151_eval.baselines:naive_rag": "Naive RAG một bước",
    "co5151_eval.backend_agent:ablation_rule_planner": "F, planner chỉ luật",
    "co5151_eval.backend_agent:ablation_rules_verifier": "F, Verifier chỉ luật",
    "co5151_eval.backend_agent:ablation_same_model_judge": "F, judge cùng model writer",
    "co5151_eval.baselines:record_template": r"\code{record\_template} (chỉ đọc hồ sơ)",
    "co5151_eval.baselines:refuse_all": r"\code{refuse\_all}",
    # A conversation run of the operator console against a deployed backend (its results.jsonl / summary.json)
    "co5151_console:backend-http": "F trên bản deploy (chạy từ console)",
}

# The backend agent run with no LLM key: rules planner, rules Verifier, template answers
NO_LLM_NAME = "Khung agent không LLM (luật + template)"

COLUMNS = ("pass_rate", "outcome_accuracy", "strict_refusal_rate", "false_refusal_rate", "clarification_rate",
           "fact_recall")  # fmt: skip


def _num(value: float | None, digits: int = 2) -> str:
    return "--" if value is None else f"{value:.{digits}f}"


def _seconds(value: float | None) -> str:
    if value is None:
        return "--"
    return "$<$0.01" if value < 0.01 else f"{value:.1f}"


def _usd(value: float | None) -> str:
    if value is None:
        return "--"
    return "0" if value == 0 else f"{value:.4f}"


def row(run_id: str, summary: dict[str, Any], name: str | None = None) -> str:
    """One `\\\\`-terminated table row: ID, name, Pass hội thoại (mean ± SD over seeds), the turn rates, leaks,
    USD per turn and p50 / p95 latency per turn."""
    turns = summary["turns"]
    agent = summary.get("agent", "")
    no_llm = agent.startswith("co5151_eval.backend_agent:") and not (summary.get("agent_config") or {}).get("llm")
    label = name or (NO_LLM_NAME if no_llm else AGENT_NAMES.get(agent, agent or run_id))
    mean, std = summary.get("conversation_pass_rate_mean"), summary.get("conversation_pass_rate_std")
    conv = f"{_num(mean)} $\\pm$ {_num(std)}"
    rates = [_num(turns.get(c)) for c in COLUMNS]
    p50, p95 = turns.get("latency_p50_s"), turns.get("latency_p95_s")
    latency = "$<$0.01" if (p95 or 0) < 0.01 else f"{_seconds(p50)} / {_seconds(p95)}"
    cost = _usd((summary.get("cost") or {}).get("cost_per_turn_usd"))
    cells = [run_id, label, conv, *rates, str(turns.get("leaks", 0)), cost, latency]
    return " & ".join(cells) + r"\\"


def load_summary(run_dir: Path) -> dict[str, Any]:
    return json.loads((run_dir / "summary.json").read_text("utf-8"))


def table(runs: list[tuple[str, Path]]) -> str:
    """Rows for `ID=dir` pairs, in the order given, then one comment line per run naming its commit and date."""
    summaries = [(run_id, load_summary(path), path) for run_id, path in runs]
    lines = [row(run_id, s) for run_id, s, _ in summaries]
    lines += [f"% {run_id}: {path} commit={s.get('commit')} started={s.get('started')} seeds={s.get('seeds')} "
              f"llm_errors={s['turns'].get('llm_errors', 'n/a')}" for run_id, s, path in summaries]  # fmt: skip
    return "\n".join(lines)
