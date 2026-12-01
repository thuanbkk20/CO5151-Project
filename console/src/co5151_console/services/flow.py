"""The path one answer took through the agents, as a graph to draw: fixed nodes, the edges the spans walked.

The layout is fixed (the agents do not change between answers), so the same node is always in the same place and two
traces can be compared at a glance. Pure functions over the spans of the admin API; the template only draws.
"""

import math
from dataclasses import dataclass, field
from typing import Any

WIDTH, HEIGHT = 980, 330
BOX_W, BOX_H = 172, 62
PILL_W, PILL_H = 118, 44

# key -> (title, x, y) of the box centre
LAYOUT: dict[str, tuple[str, int, int]] = {
    "start": ("Câu hỏi", 74, 96),
    "planner": ("Planner", 262, 96),
    "student_record": ("MCP Student Record", 150, 262),
    "regulation": ("MCP Regulation", 412, 262),
    "writer": ("Advisor", 506, 96),
    "verifier": ("Verifier", 724, 96),
    "end": ("Kết quả", 906, 96),
}
ROLES = {
    "start": "người dùng",
    "planner": "luật + LLM router",
    "student_record": "hồ sơ học vụ",
    "regulation": "RAG quy chế",
    "writer": "viết câu trả lời",
    "verifier": "kiểm chứng",
}
# Every edge an answer can take; the ones a trace did not take are drawn faint, for context.
TOPOLOGY: tuple[tuple[str, str], ...] = (
    ("start", "planner"),
    ("planner", "student_record"),
    ("student_record", "planner"),
    ("planner", "regulation"),
    ("regulation", "planner"),
    ("planner", "writer"),
    ("writer", "verifier"),
    ("verifier", "writer"),
    ("verifier", "regulation"),
    ("regulation", "writer"),
    ("verifier", "end"),
    ("writer", "end"),
    ("planner", "end"),
)
# Bend of an edge: + below / - above for a left-to-right edge. Two-way pairs bend apart; the long edges to the end
# arch over the boxes in between.
BEND = {("planner", "end"): -150, ("writer", "end"): -95}
TWO_WAY_BEND = 30
EDGE_TONES = {("verifier", "writer"): "warn", ("verifier", "regulation"): "warn"}
# Planner actions as they fit in a box; the steps list below has them in full
ACTION_SHORT = {"SUMMARY": "SUM", "WARNINGS": "WARN", "REGULATIONS": "REG", "RESPOND": "RESP", "CLARIFY": "ASK",
                "REFUSE": "REF"}  # fmt: skip
EDGE_NOTES = {("verifier", "writer"): "viết lại", ("verifier", "regulation"): "tìm thêm"}


@dataclass(frozen=True)
class GraphNode:
    key: str
    title: str
    role: str
    x: int  # top-left corner
    y: int
    w: int
    h: int
    visited: bool
    tone: str  # ok | warn | error | accent | muted
    stats: str  # "2 lần · 340 ms · 1 020 token"
    detail: str  # what it did: actions, tools, verdicts


@dataclass(frozen=True)
class GraphEdge:
    source: str
    target: str
    path: str  # SVG path data
    label_x: float
    label_y: float
    steps: str  # "1" or "3, 5": when the answer took this edge
    note: str
    tone: str
    visited: bool


@dataclass(frozen=True)
class FlowGraph:
    width: int
    height: int
    nodes: list[GraphNode] = field(default_factory=list)
    edges: list[GraphEdge] = field(default_factory=list)
    path: list[str] = field(default_factory=list)  # node keys in the order the answer visited them


def ending(trace: dict[str, Any]) -> tuple[str, str]:
    """What the answer amounts to, and its tone."""
    if trace.get("error"):
        return "Lỗi", "error"
    return {
        None: ("Trả lời", "ok"),
        "answer": ("Trả lời (mẫu)", "ok"),
        "refuse": ("Từ chối", "error"),
        "clarify": ("Hỏi lại", "warn"),
        "limit": ("Hết lượt", "warn"),
    }.get(trace.get("outcome"), (str(trace.get("outcome")), "warn"))


def walk(spans: list[dict[str, Any]]) -> list[str]:
    """The nodes in the order the answer visited them, from the question to the end; repeats of the same node in a
    row (two planner steps) count as one visit."""
    path = ["start"]
    for span in spans:
        node = span.get("node")
        if node in LAYOUT and node != path[-1]:
            path.append(node)
    return [*path, "end"]


def build(trace: dict[str, Any], spans: list[dict[str, Any]]) -> FlowGraph:
    path = walk(spans)
    steps: dict[tuple[str, str], list[int]] = {}
    for i, edge in enumerate(zip(path, path[1:], strict=False), start=1):
        steps.setdefault(edge, []).append(i)
    end_title, end_tone = ending(trace)
    nodes = [_node(key, spans, set(path), end_title, end_tone) for key in LAYOUT]
    edges = [_edge(e, steps.get(e), end_tone) for e in TOPOLOGY if e not in steps]  # faint ones first, under
    edges += [_edge(e, taken, end_tone) for e, taken in steps.items()]  # also an early end (a failed MCP read)
    return FlowGraph(WIDTH, HEIGHT, nodes, edges, path)


def _node(key: str, spans: list[dict[str, Any]], visited: set[str], end_title: str, end_tone: str) -> GraphNode:
    title, cx, cy = LAYOUT[key]
    pill = key in ("start", "end")
    w, h = (PILL_W, PILL_H) if pill else (BOX_W, BOX_H)
    mine = [s for s in spans if s.get("node") == key]
    if key == "end":
        title, tone = end_title, end_tone
    elif key == "start":
        tone = "accent"
    else:
        tone = _tone(mine) if mine else "muted"
    ms = sum(s.get("duration_ms") or 0 for s in mine)
    tokens = sum((s.get("input_tokens") or 0) + (s.get("output_tokens") or 0) for s in mine)
    parts = [f"{len(mine)} lần"] if len(mine) > 1 else []
    parts += [f"{ms:,} ms".replace(",", " ")] if mine else []
    parts += [f"{tokens:,} token".replace(",", " ")] if tokens else []
    return GraphNode(key=key, title=title, role=ROLES.get(key, ""), x=cx - w // 2, y=cy - h // 2, w=w, h=h,
                     visited=key in visited, tone=tone, stats=" · ".join(parts), detail=_detail(key, mine))  # fmt: skip


def _tone(spans: list[dict[str, Any]]) -> str:
    if any(s.get("error") for s in spans):
        return "error"
    out = [s.get("output") or {} for s in spans]
    if spans[0].get("node") in ("student_record", "regulation") and any(o.get("ok") is False for o in out):
        return "error"
    if spans[0].get("node") == "verifier":
        last = out[-1].get("status")
        return {"pass": "ok", "revise": "warn", "refuse": "error"}.get(last, "warn")
    return "accent"


def _detail(key: str, spans: list[dict[str, Any]]) -> str:
    """One short line of what the node did, shown under its title."""
    out = [s.get("output") or {} for s in spans]
    if key == "planner":
        actions = [ACTION_SHORT.get(o["action"], o["action"]) for o in out if o.get("action")]
        return _short("→".join(actions))
    if key in ("student_record", "regulation"):
        return _short(", ".join(dict.fromkeys(_tool(s.get("name", "")) for s in spans)))
    if key == "writer":
        return _short(" → ".join(s.get("name", "") for s in spans))
    if key == "verifier":
        return _short(" → ".join(str(o.get("status", "?")).upper() for o in out))
    return ""


def _tool(name: str) -> str:
    return name.removeprefix("get_my_").removeprefix("academic_").removesuffix("_regulations")


def _short(text: str, limit: int = 24) -> str:
    return text if len(text) <= limit else text[: limit - 1] + "…"


def _edge(edge: tuple[str, str], steps: list[int] | None, end_tone: str) -> GraphEdge:
    source, target = edge
    (_, ax, ay), (_, bx, by) = LAYOUT[source], LAYOUT[target]
    bend = BEND.get(edge, TWO_WAY_BEND if (target, source) in TOPOLOGY else 0)
    dx, dy = bx - ax, by - ay
    length = math.hypot(dx, dy) or 1
    nx, ny = -dy / length, dx / length  # unit normal: + bends below a left-to-right edge
    cx, cy = (ax + bx) / 2 + nx * bend, (ay + by) / 2 + ny * bend
    sx, sy = _border(source, ax, ay, cx - ax, cy - ay)
    ex, ey = _border(target, bx, by, cx - bx, cy - by)
    lx, ly = 0.25 * sx + 0.5 * cx + 0.25 * ex, 0.25 * sy + 0.5 * cy + 0.25 * ey  # the curve at t = 0.5
    tone = end_tone if target == "end" else EDGE_TONES.get(edge, "accent")
    return GraphEdge(source=source, target=target, path=f"M{sx:.1f},{sy:.1f} Q{cx:.1f},{cy:.1f} {ex:.1f},{ey:.1f}",
                     label_x=round(lx, 1), label_y=round(ly, 1), steps=", ".join(map(str, steps or [])),
                     note=EDGE_NOTES.get(edge, ""), tone=tone if steps else "muted", visited=bool(steps))  # fmt: skip


def _border(key: str, cx: float, cy: float, dx: float, dy: float) -> tuple[float, float]:
    """Where a line from the centre of the box towards (dx, dy) leaves it, plus a gap for the arrow head."""
    w, h = (PILL_W, PILL_H) if key in ("start", "end") else (BOX_W, BOX_H)
    hw, hh = w / 2 + 4, h / 2 + 4
    t = min(hw / abs(dx) if dx else math.inf, hh / abs(dy) if dy else math.inf)
    return cx + dx * t, cy + dy * t
