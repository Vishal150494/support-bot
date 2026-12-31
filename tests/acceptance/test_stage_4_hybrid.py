import pytest

pytestmark = pytest.mark.stage(4)


def test_fusion_rewards_agreement():
    from src.retrieval.hybrid import reciprocal_rank_fusion

    fused = reciprocal_rank_fusion([["a", "b", "c"], ["b", "d", "a"]])
    assert fused[0] == "b"
    assert sorted(fused) == ["a", "b", "c", "d"]


def test_keyword_search_finds_an_exact_acronym():
    from src.retrieval.hybrid import KeywordIndex

    index = KeywordIndex([
        {"chunk_id": "1", "title": "Orders", "text": "Orders wait for a price."},
        {"chunk_id": "2", "title": "Validity", "text": "A GTT stays active for a year."},
        {"chunk_id": "3", "title": "Funds", "text": "Funds arrive the same day."},
    ])
    assert index.search("How long is a gtt?", n_results=1) == ["2"]
    assert index.search("zzz", n_results=3) == []
