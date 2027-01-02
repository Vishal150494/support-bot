import asyncio
import re
import threading
import time

import httpx
import pytest

from helpers_acceptance import CHUNKS, SMALL, STRONG, FakeLLM, answered, search_returning, written

pytestmark = pytest.mark.stage(8)
DEFAULTS = dict(requests_per_minute=1000, requests_per_day=1000, strong_requests_per_day=1000,
                questions_per_visitor_per_day=1000, questions_per_address_per_day=1000,
                documents_per_visitor_per_day=100, max_wait_seconds=5)


def echo(call):
    if call["model"] == STRONG:
        return written()
    found = re.search(r"marker\d+", call["prompt"])
    return answered(f"Answer for {found[0] if found else 'you'}.")


def build(tmp_path, replies=echo, *, backup=None, **changes):
    from src.api.main import create_app
    from src.api.settings import Settings

    llm = FakeLLM(replies)
    settings = Settings(database_path=tmp_path / "app.sqlite3", **{**DEFAULTS, **changes})
    extra = {"backup": backup} if backup else {}
    return create_app(llm=llm, search=search_returning(CHUNKS), settings=settings, **extra), llm


def client(app):
    transport = httpx.ASGITransport(app=app, raise_app_exceptions=False)
    return httpx.AsyncClient(transport=transport, base_url="http://test")


async def ask(app, *texts):
    async with client(app) as c:
        return [await c.post("/api/ask", json={"question": t}) for t in texts]


def test_twenty_people_at_once_each_get_their_own_answer(tmp_path):
    def slow(call):
        time.sleep(0.05)
        return echo(call)

    app, _ = build(tmp_path, slow)

    async def run():
        return await asyncio.gather(*(ask(app, f"What is marker{i}?") for i in range(20)))

    for i, (reply,) in enumerate(asyncio.run(run())):
        assert reply.status_code == 200
        assert reply.json()["segments"][0]["text"] == f"Answer for marker{i}."


def test_the_api_limit_is_never_exceeded_and_the_rest_are_told_to_wait(tmp_path):
    lock, count = threading.Lock(), [0]

    def counted(call):
        with lock:
            count[0] += 1
        return echo(call)

    app, _ = build(tmp_path, counted, requests_per_minute=5, max_wait_seconds=1)

    async def run():
        return await asyncio.gather(*(ask(app, f"What is marker{i}?") for i in range(20)))

    codes = [reply.status_code for (reply,) in asyncio.run(run())]
    assert count[0] == codes.count(200) == 5
    assert codes.count(503) == 15


def test_daily_limit_survives_a_restart(tmp_path):
    app, _ = build(tmp_path, requests_per_day=1)
    assert asyncio.run(ask(app, "What is marker1?"))[0].status_code == 200
    app, llm = build(tmp_path, requests_per_day=1)
    reply = asyncio.run(ask(app, "What is marker2?"))[0]
    assert reply.status_code == 503 and reply.json()["message"]
    assert llm.calls == []


def test_repeated_question_uses_the_saved_answer(tmp_path):
    app, llm = build(tmp_path)
    first, second = asyncio.run(ask(app, "What is marker1?", "  what is MARKER1? "))
    assert first.json()["segments"] == second.json()["segments"]
    assert len(llm.calls) == 1


def test_visitor_cap(tmp_path):
    app, _ = build(tmp_path, questions_per_visitor_per_day=2)
    replies = asyncio.run(ask(app, "marker1?", "marker2?", "marker3?"))
    assert [r.status_code for r in replies] == [200, 200, 429]
    cookie = replies[0].headers["set-cookie"].lower()
    assert "httponly" in cookie and "samesite=" in cookie


def test_address_cap_covers_visitors_who_drop_their_cookie(tmp_path):
    app, _ = build(tmp_path, questions_per_address_per_day=2)
    codes = [asyncio.run(ask(app, f"marker{i}?"))[0].status_code for i in range(3)]
    assert codes == [200, 200, 429]


@pytest.mark.parametrize("question", ["", "   ", "x" * 501])
def test_bad_input_never_reaches_the_model(tmp_path, question):
    app, llm = build(tmp_path)
    assert asyncio.run(ask(app, question))[0].status_code == 422
    assert llm.calls == []


def test_model_failure_is_reported_without_details(tmp_path):
    from src.generation.llm import LLMError

    def broken(call):
        raise LLMError("secret-detail from provider")

    app, _ = build(tmp_path, broken)
    reply = asyncio.run(ask(app, "marker1?"))[0]
    assert reply.status_code == 502
    assert "secret-detail" not in reply.text and reply.json()["message"]


async def chat(c, text, previous=None):
    reply = await c.post("/api/ask", json={"question": text, "previous_answer_id": previous})
    assert reply.status_code == 200, reply.text
    return reply.json()


def test_follow_up_turns_the_last_answer_into_a_file(tmp_path):
    app, llm = build(tmp_path)

    async def run():
        async with client(app) as c:
            answer = await chat(c, "What is marker7?")
            made = await chat(c, "Can you give me that as a PDF?", answer["answer_id"])
            return answer, made, await c.get(f"/api/documents/{made['document_id']}")

    answer, made, file = asyncio.run(run())
    assert (answer["kind"], made["kind"], made["format"]) == ("answer", "document", "pdf")
    assert file.status_code == 200 and file.content.startswith(b"%PDF")
    assert file.headers["content-disposition"].startswith("attachment")
    assert "Answer for marker7." in llm.calls[-1]["prompt"]
    assert len(llm.calls) == 2


ASK = {"pdf": "Make that a PDF", "docx": "Put this in Word", "pptx": "Turn it into slides", "xlsx": "Put that in Excel",
       "csv": "Create a CSV", "md": "Give me this as markdown"}


@pytest.mark.parametrize("format", list(ASK))
def test_every_format_can_be_requested_in_the_chat(tmp_path, format):
    app, _ = build(tmp_path)

    async def run():
        async with client(app) as c:
            answer = await chat(c, "What is marker7?")
            made = await chat(c, ASK[format], answer["answer_id"])
            return made, await c.get(f"/api/documents/{made['document_id']}")

    made, file = asyncio.run(run())
    assert made["format"] == format and file.status_code == 200 and file.content


def test_unusual_wording_is_caught_by_the_model(tmp_path):
    message = "Lovely, my father would like to read this on paper"

    def replies(call):
        if call["model"] == STRONG:
            return written()
        return {**echo(call), "file_request": "pdf"} if message in call["prompt"] else echo(call)

    app, llm = build(tmp_path, replies)

    async def run():
        async with client(app) as c:
            answer = await chat(c, "What is marker7?")
            made = await chat(c, message, answer["answer_id"])
            alone = await chat(c, message)
            return made, alone

    made, alone = asyncio.run(run())
    assert (made["kind"], made["format"]) == ("document", "pdf")
    assert alone["kind"] == "answer"
    assert [c["model"] for c in llm.calls] == [SMALL, SMALL, STRONG, SMALL]


def test_answers_offer_no_download_buttons(tmp_path):
    app, _ = build(tmp_path)

    async def run():
        async with client(app) as c:
            page = (await c.get("/")).text
            scripts = re.findall(r'src="([^"]+\.js)"', page)
            return page + "".join([(await c.get(s)).text for s in scripts])

    code = asyncio.run(run())
    assert "Markdown" not in code and "Export answer" not in code


def test_other_visitors_cannot_use_my_answer_or_file(tmp_path):
    app, _ = build(tmp_path)

    async def run():
        async with client(app) as me, client(app) as other:
            answer = await chat(me, "What is marker7?")
            made = await chat(me, "Make that a PDF", answer["answer_id"])
            await chat(other, "What is marker8?")
            follow_up = {"question": "Make that a PDF", "previous_answer_id": answer["answer_id"]}
            return [
                await other.get(f"/api/documents/{made['document_id']}"),
                await other.post("/api/ask", json=follow_up),
            ]

    assert [r.status_code for r in asyncio.run(run())] == [404, 404]


def test_documents_have_their_own_cap(tmp_path):
    app, _ = build(tmp_path, documents_per_visitor_per_day=1)

    async def run():
        async with client(app) as c:
            answer = await chat(c, "What is marker7?")
            body = {"question": "Make that a PDF", "previous_answer_id": answer["answer_id"]}
            return [await c.post("/api/ask", json=body) for _ in range(2)]

    assert [r.status_code for r in asyncio.run(run())] == [200, 429]


def test_documents_continue_on_the_small_model_when_the_strong_one_runs_out(tmp_path):
    def either(call):
        return written() if "Answer for marker7." in call["prompt"] else echo(call)

    app, llm = build(tmp_path, either, strong_requests_per_day=1)

    async def run():
        async with client(app) as c:
            answer = await chat(c, "What is marker7?")
            for _ in range(2):
                assert (await chat(c, "Make that a PDF", answer["answer_id"]))["status"] == "written"

    asyncio.run(run())
    assert [c["model"] for c in llm.calls] == [SMALL, STRONG, SMALL]


def test_file_name_cannot_break_the_header(tmp_path):
    def nasty(call):
        return written(title='a"\r\nX-Bad: 1; ../../b') if call["model"] == STRONG else echo(call)

    app, _ = build(tmp_path, nasty)

    async def run():
        async with client(app) as c:
            answer = await chat(c, "What is marker7?")
            made = await chat(c, "Make that a PDF", answer["answer_id"])
            return await c.get(f"/api/documents/{made['document_id']}")

    file = asyncio.run(run())
    header = file.headers["content-disposition"]
    assert file.status_code == 200 and "x-bad" not in file.headers
    assert not re.search(r"[\r\n/\\]|\.\.", header) and header.count('"') in (0, 2)


def test_page_is_safe_against_injected_html(tmp_path):
    app, _ = build(tmp_path)

    async def run():
        async with client(app) as c:
            return await c.get("/")

    page = asyncio.run(run())
    assert page.status_code == 200
    policy = page.headers["content-security-policy"]
    assert "default-src 'self'" in policy and "unsafe-inline" not in policy
    assert page.headers["x-content-type-options"] == "nosniff"


def page_source(tmp_path):
    app, _ = build(tmp_path)

    async def run():
        async with client(app) as c:
            page = (await c.get("/")).text
            names = re.findall(r'(?:src|href)="(/static/[^"]+\.(?:js|css))"', page)
            return page, {name: (await c.get(name)).text for name in names}

    page, files = asyncio.run(run())
    return page, "".join(v for k, v in files.items() if k.endswith(".js"))


def test_page_keeps_the_chat_for_the_tab_only_and_inserts_text_safely(tmp_path):
    _, code = page_source(tmp_path)
    assert "sessionStorage" in code and "localStorage" not in code
    for unsafe in ("innerHTML", "outerHTML", "insertAdjacentHTML", "document.write", "eval("):
        assert unsafe not in code


def test_enter_sends_and_shift_enter_does_not(tmp_path):
    _, code = page_source(tmp_path)
    assert "keydown" in code and "shiftKey" in code and "isComposing" in code


def test_page_offers_new_chat_stop_and_copy(tmp_path):
    page, code = page_source(tmp_path)
    for label in ("New chat", "Stop", "Copy"):
        assert label in page + code
    assert "AbortController" in code and "Shift+Enter" in page + code


def failing(name, *models):
    """A model that raises the named error for these models, or for all if none are given."""
    def reply(call):
        from src.generation import llm

        if not models or call["model"] in models:
            raise getattr(llm, name)("secret-detail")
        return echo(call)
    return reply


@pytest.mark.parametrize("error", ["ModelUnavailable", "QuotaExceeded", "InvalidReply", "LLMError"])
def test_backup_answers_when_gemini_fails(tmp_path, error):
    backup = FakeLLM(echo)
    app, llm = build(tmp_path, failing(error), backup=backup)
    reply = asyncio.run(ask(app, "What is marker1?"))[0]
    assert reply.status_code == 200 and reply.json()["segments"][0]["text"] == "Answer for marker1."
    assert (len(llm.calls), len(backup.calls)) == (1, 1)


def test_backup_answers_when_our_own_gemini_limit_is_reached(tmp_path):
    backup = FakeLLM(echo)
    app, llm = build(tmp_path, backup=backup, requests_per_day=1)
    assert [r.status_code for r in asyncio.run(ask(app, "marker1?", "marker2?"))] == [200, 200]
    assert (len(llm.calls), len(backup.calls)) == (1, 1)


def test_backup_stays_unused_while_gemini_works(tmp_path):
    backup = FakeLLM(echo)
    app, _ = build(tmp_path, backup=backup)
    asyncio.run(ask(app, "marker1?"))
    assert backup.calls == []


@pytest.mark.parametrize("pause, asked", [(60, 1), (0, 2)])
def test_an_overloaded_model_is_left_alone_for_a_while(tmp_path, pause, asked):
    backup = FakeLLM(echo)
    app, llm = build(tmp_path, failing("ModelUnavailable"), backup=backup, pause_seconds=pause)
    assert [r.status_code for r in asyncio.run(ask(app, "marker1?", "marker2?"))] == [200, 200]
    assert (len(llm.calls), len(backup.calls)) == (asked, 2)


def test_a_paused_model_is_still_the_last_resort(tmp_path):
    down = {"gemini": True, "backup": False}

    def gemini(call):
        return failing("ModelUnavailable")(call) if down["gemini"] else echo(call)

    def other(call):
        return failing("ModelUnavailable")(call) if down["backup"] else echo(call)

    app, _ = build(tmp_path, gemini, backup=FakeLLM(other), pause_seconds=60)
    assert asyncio.run(ask(app, "marker1?"))[0].status_code == 200
    down.update(gemini=False, backup=True)
    assert asyncio.run(ask(app, "marker2?"))[0].status_code == 200


def test_files_survive_a_google_outage(tmp_path):
    def file_or_answer(call):
        return written() if "Answer for marker7." in call["prompt"] else echo({**call, "model": SMALL})

    backup = FakeLLM(file_or_answer)
    app, llm = build(tmp_path, failing("ModelUnavailable"), backup=backup, pause_seconds=60)

    async def run():
        async with client(app) as c:
            answer = await chat(c, "What is marker7?")
            return [await chat(c, "Create a CSV", answer["answer_id"]), await chat(c, "Make that a PDF", answer["answer_id"])]

    assert [made["status"] for made in asyncio.run(run())] == ["written", "written"]
    assert [c["model"] for c in llm.calls] == [SMALL, STRONG]
    assert len(backup.calls) == 3


@pytest.mark.parametrize("error, counted", [("ModelUnavailable", False), ("QuotaExceeded", False), ("LLMError", True)])
def test_a_visitor_does_not_pay_for_an_outage(tmp_path, error, counted):
    broken = [True]

    def model(call):
        return failing(error)(call) if broken[0] else echo(call)

    limits = {"questions_per_visitor_per_day": 1, "questions_per_address_per_day": 1}
    app, _ = build(tmp_path, model, pause_seconds=0, **limits)

    async def run():
        async with client(app) as c:
            first = await c.post("/api/ask", json={"question": "marker1?"})
            broken[0] = False
            return first, await c.post("/api/ask", json={"question": "marker1?"})

    first, second = asyncio.run(run())
    assert first.status_code == (502 if counted else 503) and "secret-detail" not in first.text
    assert second.status_code == (429 if counted else 200)


def test_a_failed_file_is_given_back(tmp_path):
    broken = [True]

    def model(call):
        if "Answer for marker7." in call["prompt"]:
            return failing("ModelUnavailable")(call) if broken[0] else written()
        return echo(call)

    app, _ = build(tmp_path, model, documents_per_visitor_per_day=1, pause_seconds=0)

    async def run():
        async with client(app) as c:
            answer = await chat(c, "What is marker7?")
            body = {"question": "Create a CSV", "previous_answer_id": answer["answer_id"]}
            failed = await c.post("/api/ask", json=body)
            broken[0] = False
            return [failed, await c.post("/api/ask", json=body), await c.post("/api/ask", json=body)]

    replies = asyncio.run(run())
    assert [r.status_code for r in replies] == [503, 200, 429]
    assert "few minutes" in replies[0].json()["message"]
    assert "files" in replies[2].json()["message"] and "5:30 AM IST" in replies[2].json()["message"]


def test_question_limit_says_when_it_resets(tmp_path):
    app, _ = build(tmp_path, questions_per_visitor_per_day=1)
    message = asyncio.run(ask(app, "marker1?", "marker2?"))[1].json()["message"]
    assert "questions" in message and "5:30 AM IST" in message


def test_page_says_who_processes_the_questions(tmp_path):
    page, _ = page_source(tmp_path)
    assert "Google" in page and "Cloudflare" in page
