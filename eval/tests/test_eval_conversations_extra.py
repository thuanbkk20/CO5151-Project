"""Set 2 (conversations_extra.json): loads, does not reuse set 1's ids, cites provisions of the graph, gold is real."""

import json
from pathlib import Path

from co5151_eval.conversations import load_conversations, load_extra_conversations

GRAPH = Path(__file__).resolve().parents[2] / "mcp" / "regulation-graph" / "data" / "graph.json"


def test_set_two_is_a_separate_set():
    first, second = load_conversations(), load_extra_conversations()
    assert len(second) >= 12
    assert not {c.id for c in first} & {c.id for c in second}
    assert sum(len(c.turns) for c in second) >= 30


def test_set_two_cites_only_provisions_of_the_regulation_graph():
    ids = {p["id"] for p in json.loads(GRAPH.read_text("utf-8"))["provisions"]}
    cited = {x for c in load_extra_conversations() for t in c.turns for x in t.citations}
    assert cited and cited <= ids


def test_set_two_asks_what_the_graph_does_not_have_and_expects_a_refusal():
    turns = {t.id: t for c in load_extra_conversations() for t in c.turns}
    assert turns["H32-1"].expected == "refuse" and turns["H29-3"].expected == "refuse"


def test_set_two_facts_match_the_mock_student_records():
    from co5151_eval.gold import check_gold_conversations

    assert check_gold_conversations(load_extra_conversations()) == []
