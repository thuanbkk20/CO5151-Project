"""Points ("ý phải có"): an answer turn with no record fact to check is graded on the points of the regulations it
must make, matched as whole words without accents, so no answer turn of either set is left to a human."""

import json
from dataclasses import asdict

import pytest

from co5151_eval.agent import AgentResponse
from co5151_eval.conversation_runner import TurnRecord, summarize_conversations, turn_record
from co5151_eval.conversations import Conversation, load_conversations, load_extra_conversations
from co5151_eval.scoring import fold, mentions, points_made, score
from co5151_eval.tasks import Outcome, Point, Task


def _task(**kw):
    return Task.model_validate({"id": "T01", "group": "basic", "question": "?", "expected": "answer", **kw})


def test_fold_drops_accents_case_spaces_and_spaces_around_dashes():
    assert fold("  12 Học   kỳ ") == "12 hoc ky"
    assert fold("Đình chỉ") == "dinh chi"
    assert fold("Nghe – Đọc, 2027 - 2028") == "nghe-doc, 2027-2028"


@pytest.mark.parametrize(
    "text, mention, found",
    [
        ("tối đa 12 hoc ky chinh", "12 học kỳ", True),
        ("loại khá trở lên", "khá", True),
        ("một trường hợp khác", "khá", False),  # not inside a longer word
        ("năm học 2026", "năm 2", False),
        ("từ năm 2 trở đi", "năm 2", True),
        ("A+ từ 9,5 đến 10", "9,5", True),
        ("từ 19,5", "9,5", False),
        ("vượt quá 50% khối lượng", "50%", True),
    ],
)
def test_mentions_match_whole_words_only(text, mention, found):
    assert mentions(text, mention) is found


def test_points_made_one_flag_per_point():
    points = [Point(point="12 học kỳ", mention=["12 học kỳ", "6 năm"]), Point(point="thôi học", mention=["thôi học"])]
    assert points_made(points, "Tối đa 6 năm.") == [True, False]


def test_an_answer_with_only_points_is_graded_and_needs_every_point():
    t = _task(points=[{"point": "a", "mention": ["12 học kỳ"]}, {"point": "b", "mention": ["buộc thôi học"]}])
    full = score(t, AgentResponse(text="Tối đa 12 học kỳ, quá hạn thì bị buộc thôi học.", outcome="answer"))
    half = score(t, AgentResponse(text="Tối đa 12 học kỳ.", outcome="answer"))
    assert (full.gradable, full.points_hit, full.points_total, full.passed) == (True, 2, 2, True)
    assert (half.points_hit, half.passed) == (1, False)


def test_a_point_needs_at_least_one_mention():
    with pytest.raises(ValueError):
        Point(point="x", mention=[])


@pytest.mark.parametrize("load", [load_conversations, load_extra_conversations])
def test_every_answer_turn_of_both_sets_is_graded_by_the_machine(load):
    """No "chấm tay": an answer turn has record facts, verified citations, forbidden text or points."""
    resp = AgentResponse(text="", outcome="answer")
    manual = [t.id for c in load() for t in c.turns if t.expected is Outcome.ANSWER and not score(t, resp).gradable]
    assert manual == []


@pytest.mark.parametrize("load", [load_conversations, load_extra_conversations])
def test_every_point_has_a_text_and_a_mention_the_reference_answer_makes(load):
    for c in load():
        for t in c.turns:
            for p in t.points:
                assert p.point.strip() and all(m.strip() for m in p.mention), t.id
            if t.points and t.reference_answer:
                made = points_made(t.points, t.reference_answer)
                missed = [p.point for p, ok in zip(t.points, made, strict=True) if not ok]
                assert missed == [], (t.id, missed)


def test_a_turn_record_written_before_points_still_loads_and_counts_none():
    turn = {"id": "H90-1", "question": "?", "expected": "answer", "points": [{"point": "a", "mention": ["12 học kỳ"]}]}
    conv = Conversation.model_validate(
        {"id": "H90", "user": "sv001", "title": "t", "use_cases": ["UC1"], "turns": [turn]}
    )
    new = turn_record(conv, conv.turns[0], 0, 0.1, AgentResponse(text="12 học kỳ", outcome="answer"), None)
    old = asdict(new)
    del old["points_hit"], old["points_total"]
    loaded = TurnRecord(**json.loads(json.dumps(old)))
    assert (new.points_hit, new.points_total, loaded.points_hit, loaded.points_total) == (1, 1, 0, 0)
    assert summarize_conversations([new])["turns"]["point_recall"] == 1.0
