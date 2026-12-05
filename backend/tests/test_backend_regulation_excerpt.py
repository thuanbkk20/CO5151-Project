"""How much of a long provision reaches the prompt: whole when short, else the opening + passages matching the query."""

import pytest

from co5151_backend.application.agents.advisor.excerpt import ExcerptLimit, excerpt, fold, passages
from co5151_backend.application.agents.advisor.tools import RegulationSearch
from co5151_backend.application.tracing import SpanRecorder
from co5151_backend.infrastructure.config import Settings
from co5151_contracts.envelope import ToolResult

FILLER = " ".join(f"Sinh viên thực hiện thủ tục số {i} tại phòng đào tạo theo hướng dẫn." for i in range(60))
# QĐ 2933 Khoản 5.3: the cap was the last sentence, past the old 1500-character cut
CLAUSE = f"5.3 Số tín chỉ đăng ký. {FILLER} Số tín chỉ tối đa được đăng ký trong một học kỳ chính là 28 tín chỉ."
# QĐ 2749 Phụ lục 1: the table follows a sentence that announces it and shares few words with the question
APPENDIX = (
    f"PHỤ LỤC 1. QUY ĐỊNH VỀ CHUẨN NGOẠI NGỮ. {FILLER} "
    "3.1. Các chứng chỉ tiếng Anh quốc tế được quy đổi tương đương như sau: "
    "TOEIC 600 TOEFL iBT 61 IELTS 5.5 VSTEP B2 Cambridge 160. "
    f"{FILLER}"
)


def test_short_text_is_kept_whole_and_spaces_are_collapsed():
    assert excerpt("Điều 3.\n\n Thời   gian", "thời gian", ExcerptLimit(4000)) == "Điều 3. Thời gian"


def test_head_mode_is_the_old_cut():
    assert excerpt(CLAUSE, "tối đa bao nhiêu tín chỉ", ExcerptLimit(1500, "head")) == CLAUSE[:1500]
    assert "28 tín chỉ" not in CLAUSE[:1500]


@pytest.mark.parametrize("max_chars", [600, 1500])
def test_query_mode_keeps_the_matching_passage_past_the_cut(max_chars):
    text = excerpt(CLAUSE, "số tín chỉ tối đa được đăng ký mỗi học kỳ", ExcerptLimit(max_chars))
    assert text.startswith("5.3 Số tín chỉ đăng ký.") and "28 tín chỉ" in text
    assert "[…]" in text and len(text) <= max_chars


def test_query_mode_follows_a_sentence_that_announces_a_table():
    text = excerpt(APPENDIX, "chứng chỉ IELTS quy đổi", ExcerptLimit(1000))
    assert "như sau: TOEIC 600 TOEFL iBT 61 IELTS 5.5" in text and len(text) <= 1000


def test_query_without_words_falls_back_to_the_head():
    assert excerpt(CLAUSE, "là gì vậy?", ExcerptLimit(800)) == CLAUSE[:800]


def test_passages_split_long_sentences_and_fold_ignores_accents():
    assert all(len(p) <= 450 for p in passages("x" * 10 + " " + "chữ " * 400))
    assert fold("Đăng KÝ Tín chỉ") == "dang ky tin chi"


def test_limit_rejects_unknown_mode_and_tiny_budget():
    with pytest.raises(ValueError):
        ExcerptLimit(4000, "middle")
    with pytest.raises(ValueError):
        ExcerptLimit(50)


def test_settings_read_the_two_variables():
    s = Settings.from_env({"REGULATION_MAX_CHARS": "1500", "REGULATION_EXCERPT": "HEAD"})
    assert (s.regulation_max_chars, s.regulation_excerpt) == (1500, "head")
    d = Settings.from_env({})
    assert (d.regulation_max_chars, d.regulation_excerpt) == (4000, "query")


@pytest.mark.anyio
async def test_search_cuts_by_the_query_and_the_span_records_the_limit():
    class Gateway:
        async def call(self, tool, args):
            return ToolResult(ok=True, data={"results": [{"id": "K5.3", "evidence": {"source_text": CLAUSE}}]})

    spans = SpanRecorder()
    old = await RegulationSearch(Gateway(), limit=ExcerptLimit(1500, "head")).search("tối đa tín chỉ")
    new = await RegulationSearch(Gateway(), limit=ExcerptLimit(1500)).search("tối đa tín chỉ", spans=spans)
    assert "28 tín chỉ" not in old[0].content and "28 tín chỉ" in new[0].content
    assert spans.spans[0].input["excerpt"] == {"mode": "query", "max_chars": 1500}
    assert "excerpt" not in spans.spans[0].input["args"]  # not sent to the regulation server
