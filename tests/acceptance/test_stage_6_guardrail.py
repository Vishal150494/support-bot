import pytest

from helpers_acceptance import CHUNKS, FakeLLM, answered, refused, search_returning

pytestmark = pytest.mark.stage(6)
REASONS = ["investment_advice", "requires_current_data", "out_of_scope"]


def ask(reply, chunks=CHUNKS):
    from src.generation.answer import answer_question

    llm = FakeLLM([reply])
    return answer_question("q", llm=llm, search=search_returning(chunks)), llm


@pytest.mark.parametrize("reason", REASONS)
def test_each_reason_has_its_own_fixed_message_and_one_call(reason):
    result, llm = ask(refused(reason))
    assert (result.status, result.refusal_reason) == ("refused", reason)
    assert len(llm.calls) == 1
    others = {ask(refused(r))[0].message for r in REASONS if r != reason}
    assert result.message and result.message not in others


@pytest.mark.parametrize("reason", REASONS)
def test_a_contradictory_reply_is_refused(reason):
    result, _ = ask({**answered("Buy it now."), "refusal_reason": reason})
    assert (result.status, result.refusal_reason) == ("refused", reason)
    assert result.segments == []


def test_an_unknown_reason_is_never_shown_as_an_answer():
    from src.generation.llm import LLMError

    try:
        result, _ = ask({**answered("Buy it now."), "refusal_reason": "something_else"})
    except LLMError:
        return
    assert result.status == "refused"
