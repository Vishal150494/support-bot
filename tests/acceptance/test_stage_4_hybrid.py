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


def test_keyword_search_reads_article_addresses():
    from src.retrieval.hybrid import KeywordIndex

    index = KeywordIndex([
        {"chunk_id": "1", "title": "Opening", "text": "Upload these.", "source_url": "https://x.test/articles/open-online",
         "alternate_urls": ["https://x.test/articles/which-papers-are-needed"]},
        {"chunk_id": "2", "title": "Funds", "text": "Funds arrive the same day.", "source_url": "https://x.test/articles/funds"},
        {"chunk_id": "3", "title": "Orders", "text": "Orders wait.", "source_url": "https://x.test/articles/orders"},
    ])
    assert index.search("Which papers do they want?", n_results=1) == ["1"]
