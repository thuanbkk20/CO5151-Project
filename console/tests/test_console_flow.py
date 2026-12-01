"""The flow graph of a trace: which boxes and edges the answer took, in which order."""

from console_fakes import ITEM, SPANS

from co5151_console.services.flow import TOPOLOGY, build, ending, walk
from co5151_console.services.traces import TraceBrowser, overview, row_of


def span(node, name="x", **output):
    return {"node": node, "name": name, "output": output, "start_ms": 0, "duration_ms": 10}


REVISED = [
    span("planner", action="SUMMARY"),
    span("student_record", "get_my_academic_summary", ok=True),
    span("planner", action="REGULATIONS"),
    span("regulation", "search_regulations", ok=True),
    span("planner", action="RESPOND"),
    span("writer", "draft"),
    span("verifier", "round 1", status="revise"),
    span("regulation", "search_regulations", ok=True),
    span("writer", "rewrite"),
    span("verifier", "round 2", status="pass"),
]


def test_walk_follows_the_spans_from_the_question_to_the_end():
    assert walk(REVISED) == ["start", "planner", "student_record", "planner", "regulation", "planner", "writer",
                             "verifier", "regulation", "writer", "verifier", "end"]  # fmt: skip
    rules_twice = [span("planner"), span("planner", "rewrite"), span("writer")]
    assert walk(rules_twice) == ["start", "planner", "writer", "end"]  # two planner steps in a row: one visit


def test_the_rewrite_loop_is_numbered_and_coloured():
    graph = build({"outcome": None}, REVISED)
    taken = {(e.source, e.target): e for e in graph.edges if e.visited}
    assert taken[("start", "planner")].steps == "1"
    assert taken[("planner", "regulation")].steps == "4" and taken[("regulation", "planner")].steps == "5"
    loop = taken[("verifier", "regulation")]
    assert (loop.tone, loop.note, loop.steps) == ("warn", "tìm thêm", "8")
    assert taken[("regulation", "writer")].steps == "9" and taken[("verifier", "end")].tone == "ok"
    assert taken[("writer", "verifier")].steps == "7, 10"
    faint = [e for e in graph.edges if not e.visited]
    assert all(e.tone == "muted" for e in faint) and ("planner", "end") in {(e.source, e.target) for e in faint}
    assert len(graph.edges) == len(TOPOLOGY)  # every edge it took is a known one
    nodes = {n.key: n for n in graph.nodes}
    assert nodes["verifier"].detail == "REVISE → PASS" and nodes["verifier"].tone == "ok"
    assert nodes["planner"].detail == "SUM→REG→RESP" and nodes["planner"].stats.startswith("3 lần")
    assert nodes["student_record"].detail == "summary" and nodes["end"].title == "Trả lời"
    assert all(n.visited for n in graph.nodes)


def test_an_early_end_draws_its_own_edge_and_greys_the_unused_boxes():
    refused = [span("planner", action="SUMMARY"), span("student_record", ok=False)]
    graph = build({"outcome": "refuse"}, refused)
    taken = {(e.source, e.target) for e in graph.edges if e.visited}
    assert ("student_record", "end") in taken  # not in the topology: an MCP read that failed ends the turn
    nodes = {n.key: n for n in graph.nodes}
    assert nodes["student_record"].tone == "error" and not nodes["writer"].visited and nodes["end"].tone == "error"
    assert ending({"error": "boom"}) == ("Lỗi", "error") and ending({"outcome": "clarify"}) == ("Hỏi lại", "warn")
    assert all(e.path.startswith("M") and " Q" in e.path for e in graph.edges)


def test_trace_detail_has_the_graph_and_the_timeline():
    class Admin:
        def trace(self, trace_id):
            return {**ITEM, "spans": SPANS}

    detail = TraceBrowser(Admin()).detail("t1")
    assert detail.graph.path == ["start", "planner", "regulation", "writer", "verifier", "end"]
    assert detail.total_ms == 2500  # the latency: longer than the last span's end (2383 ms)
    writer = detail.nodes[2]
    assert (writer.key, writer.offset, writer.width) == ("writer", 3.28, 60.0)


def test_overview_counts_the_outcomes():
    rows = [row_of(ITEM), row_of({**ITEM, "trace": {**ITEM["trace"], "outcome": "refuse", "latency_ms": 500}})]
    stats = overview(rows)
    assert (stats.answers, stats.llm_answers, stats.refused, stats.users) == (2, 1, 1, 1)
    assert (stats.avg_seconds, stats.p95_seconds, stats.share(stats.refused)) == (1.5, 2.5, 50)
    assert overview([]).answers == 0 and overview([]).share(0) == 0
