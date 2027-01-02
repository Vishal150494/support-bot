from src.generation.clean import clean_text


def test_removes_a_retrieved_chunk_id_mid_sentence_without_touching_a_lookalike():
    chunk_id = "zerodha_what-is-an-sip_c6493b_000"
    assert clean_text(
        f"Tap Discover ({chunk_id}) to open account.", [chunk_id],
    ) == "Tap Discover to open account."
    assert clean_text(f"Keep {chunk_id}extra visible.", [chunk_id]) == f"Keep {chunk_id}extra visible."


def test_step_cleaning_keeps_decimals_times_and_durations():
    text = "2.5 is the rate, 90 days from the order, and 3:25 PM."
    assert clean_text(text, kind="step") == text


def test_removes_brackets_containing_multiple_retrieved_ids():
    assert clean_text("Tap Buy [id1, id2].", ["id1", "id2"]) == "Tap Buy."
    assert clean_text("Tap Buy [id1; id2].", ["id1", "id2"]) == "Tap Buy."
    assert clean_text("Tap Buy [id1 id2].", ["id1", "id2"]) == "Tap Buy."
    assert clean_text("(sell side, 0.05%)", ["id1", "id2"]) == "(sell side, 0.05%)"
