import json

from co5151_contracts.envelope import ErrorCode, err, ok
from co5151_eval import cli, retrieval
from co5151_eval.retrieval import RetrievalCase


def _case(*expected):
    return RetrievalCase(id="H01-1", query="q", expected=list(expected))


def _result(id_, superseded=()):
    return {"id": id_, "superseded": list(superseded), "evidence": {"source_text": "x" * 2000}}


def test_cases_load_and_have_unique_ids():
    cases = retrieval.load_cases()
    assert len(cases) >= 30
    assert len({c.id for c in cases}) == len(cases)


def test_rank_of_first_expected_gives_reciprocal_rank():
    row = retrieval.score_case(_case("B", "C"), ok({"results": [_result("A"), _result("B"), _result("X")]}))
    assert row["rr"] == 0.5
    assert row["recall@3"] == 0.5 and row["hit@3"]
    assert row["chars"] == 3 * retrieval.REPORT_LIMIT.max_chars
    assert row["cut"] == ["A", "B", "X"] and row["expected_text_share"] == 0.75


def test_query_excerpt_reports_how_much_of_the_expected_text_reaches_the_prompt():
    from co5151_backend.application.agents.advisor.excerpt import ExcerptLimit

    text = "Điều 5. Đăng ký. " + "Thủ tục khác tại phòng đào tạo. " * 80 + "Tối đa 25 tín chỉ mỗi học kỳ."
    res = ok({"results": [{"id": "B", "evidence": {"source_text": text}}]})
    case = RetrievalCase(id="H01-1", query="tối đa bao nhiêu tín chỉ", expected=["B"])
    head, query = (retrieval.score_case(case, res, limit) for limit in (retrieval.REPORT_LIMIT, ExcerptLimit(4000)))
    assert head["cut"] == ["B"] and query["cut"] == [] and query["expected_text_share"] == 1.0
    assert retrieval.summarize([head, query])["expected_cut"] == 1


def test_set_two_retrieval_cases_load_and_cite_known_turns():
    from co5151_eval.conversations import load_extra_conversations

    turns = {t.id for c in load_extra_conversations() for t in c.turns}
    cases = retrieval.load_cases(retrieval.DATA / "retrieval_cases_extra.json")
    assert cases and {c.id for c in cases} <= turns


def test_a_newer_version_stands_for_the_one_it_replaces():
    row = retrieval.score_case(_case("OLD"), ok({"results": [_result("NEW", superseded=["OLD"])]}))
    assert row["rr"] == 1.0 and row["recall@3"] == 1.0


def test_an_error_counts_as_empty():
    row = retrieval.score_case(_case("A"), err(ErrorCode.FORBIDDEN, "no"))
    assert row["n"] == 0 and row["rr"] == 0.0 and not row["hit@8"]
    assert retrieval.summarize([row])["empty_rate"] == 1.0


def test_cli_measures_the_bm25_engine(tmp_path, capsys):
    out = tmp_path / "r.json"
    assert cli.main(["retrieval", "--engine", "bm25", "--json", str(out)]) == 0
    assert "Truy xuất quy chế: bm25" in capsys.readouterr().out
    data = json.loads(out.read_text("utf-8"))
    assert data["summary"]["cases"] == len(retrieval.load_cases())


def test_an_article_and_its_clauses_stand_for_each_other():
    clause = retrieval.score_case(_case("QD1-2021-ART14"), ok({"results": [_result("QD1-2021-CL14.3")]}))
    article = retrieval.score_case(_case("QD1-2021-CL14.3"), ok({"results": [_result("QD1-2021-ART14")]}))
    assert clause["rr"] == 1.0 and article["rr"] == 1.0
