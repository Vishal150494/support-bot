"""FastAPI app for support questions and document downloads."""

import asyncio
import ipaddress
import logging
import os
import re
import secrets
from contextlib import asynccontextmanager, suppress
from dataclasses import asdict, replace
from pathlib import Path
from urllib.parse import quote

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from dotenv import dotenv_values
from pydantic import BaseModel, Field, field_validator

from src.api.limits import Limits, PersonalLimit, ServiceBusy
from src.api.settings import Settings
from src.api.state import ChatState
from src.documents.export import export
from src.documents.intent import requested_format
from src.documents.writer import write_document
from src.generation.answer import answer_question
from src.generation.cloudflare import CloudflareLLM
from src.generation.llm import GeminiLLM, LLMError, ModelUnavailable, QuotaExceeded
from src.generation.services import ModelServices

_LOGGER = logging.getLogger(__name__)
_COOKIE = "support_visitor"
_STATIC = Path(__file__).with_name("static")
_FORMATS = {
    "pdf": "application/pdf",
    "docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    "pptx": "application/vnd.openxmlformats-officedocument.presentationml.presentation",
    "xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    "csv": "text/csv",
    "md": "text/markdown",
}


class AskRequest(BaseModel):
    question: str = Field(min_length=1, max_length=500)
    previous_answer_id: str | None = None

    @field_validator("question")
    @classmethod
    def valid_question(cls, question: str) -> str:
        if not question.strip():
            raise ValueError("empty question")
        return question.strip()


def _address(request: Request, trusted: set) -> str:
    peer = request.client.host if request.client else ""
    try:
        address = ipaddress.ip_address(peer)
    except ValueError:
        return "unknown"
    if address in trusted:
        for host in reversed(request.headers.get("x-forwarded-for", "").split(",")):
            try:
                forwarded = ipaddress.ip_address(host.strip())
            except ValueError:
                break
            address = forwarded
            if address not in trusted:
                break
    return str(address)


def _disposition(title: str, suffix: str) -> str:
    name = "".join(char for char in title if char.isalnum() or char in " _-").strip()[:100] or "support answer"
    ascii_name = name.encode("ascii", "ignore").decode().strip() or "support answer"
    return f'attachment; filename="{ascii_name}.{suffix}"; filename*=UTF-8\'\'{quote(name)}.{suffix}'


def create_app(*, llm, search, settings: Settings, backup=None, _warmup=None) -> FastAPI:
    state = ChatState()
    limits = Limits(settings)
    model = ModelServices(llm, limits, backup=backup, pause_seconds=settings.pause_seconds)
    trusted = {ipaddress.ip_address(address) for address in settings.trusted_proxies}

    @asynccontextmanager
    async def lifespan(app):
        async def expire():
            while True:
                await asyncio.sleep(60)
                state.expire()

        async def warm_model():
            try:
                await asyncio.to_thread(_warmup)
            except Exception as error:
                _LOGGER.warning("Embedding model warmup failed: %s", type(error).__name__)

        tasks = [asyncio.create_task(expire())]
        if _warmup is not None:
            tasks.append(asyncio.create_task(warm_model()))
        try:
            yield
        finally:
            for task in tasks:
                task.cancel()
            for task in tasks:
                with suppress(asyncio.CancelledError):
                    await task

    app = FastAPI(lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)

    @app.middleware("http")
    async def protect(request: Request, call_next):
        visitor = request.cookies.get(_COOKIE, "")
        new_visitor = re.fullmatch(r"[a-f0-9]{64}", visitor) is None
        request.state.visitor = secrets.token_hex(32) if new_visitor else visitor
        state.expire()
        try:
            response = await call_next(request)
        except PersonalLimit as error:
            response = JSONResponse({
                "message": f"You’ve reached today’s limit for {error.action}. It resets at 5:30 AM IST.",
            }, status_code=429)
        except ModelUnavailable:
            response = JSONResponse({"message": "The AI service is busy. Please try again in a few minutes."}, status_code=503)
        except (ServiceBusy, QuotaExceeded):
            response = JSONResponse({"message": "Support is busy or at its daily limit. Please try later."}, status_code=503)
        except LLMError:
            response = JSONResponse({"message": "The model couldn’t complete your request. Please try again."}, status_code=502)
        except Exception as error:
            frame = error.__traceback__
            while frame.tb_next is not None:
                frame = frame.tb_next
            route = getattr(request.scope.get("route"), "path", "unmatched route")
            _LOGGER.error("Unexpected %s on %s in %s at line %d",
                          type(error).__name__, route, frame.tb_frame.f_code.co_name, frame.tb_lineno)
            response = JSONResponse({"message": "Support couldn’t complete your request. Please try again."}, status_code=502)
        if new_visitor:
            response.set_cookie(_COOKIE, request.state.visitor, max_age=86400, httponly=True,
                                samesite="strict", secure=request.url.scheme == "https")
        response.headers["Content-Security-Policy"] = "default-src 'self'"
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Cache-Control"] = "no-store"
        return response

    @app.exception_handler(RequestValidationError)
    async def bad_input(request, error):
        return JSONResponse({"message": "Check your request. Questions must be 1 to 500 characters."}, status_code=422)

    @app.exception_handler(HTTPException)
    async def http_error(request, error):
        return JSONResponse({"message": error.detail}, status_code=error.status_code)

    def owned(identifier: str, kind: str, visitor: str):
        content = state.get(identifier, kind, visitor)
        if content is None:
            raise HTTPException(404, "That item could not be found.")
        return content

    def make_document(request: str, format: str, visitor: str, address: str, previous) -> dict:
        count = limits.document(visitor, address)
        question, answer = previous if previous is not None else (None, None)
        try:
            document = write_document(
                request, format=format, question=question, answer=answer, llm=model, search=search,
            )
        except (ModelUnavailable, QuotaExceeded, ServiceBusy):
            limits.return_personal(count)
            raise
        identifier = None
        if document.status == "written":
            identifier = state.put("document", visitor, (document.title, format, export(document, format)))
        return {
            "kind": "document", "status": document.status, "message": document.message,
            "refusal_reason": document.refusal_reason, "title": document.title,
            "format": format, "document_id": identifier,
        }

    @app.post("/api/ask")
    def ask(body: AskRequest, request: Request):
        visitor = request.state.visitor
        address = _address(request, trusted)
        previous = owned(body.previous_answer_id, "answer", visitor) if body.previous_answer_id else None
        format = requested_format(body.question)
        if format:
            return make_document(body.question, format, visitor, address, previous)
        count = limits.question(visitor, address)
        try:
            answer = state.answer(body.question, lambda: answer_question(body.question, llm=model, search=search))
        except (ModelUnavailable, QuotaExceeded, ServiceBusy):
            limits.return_personal(count)
            raise
        if previous is not None and answer.file_request:
            return make_document(body.question, answer.file_request, visitor, address, previous)
        answer = replace(answer, file_request=None) if answer.file_request else answer
        identifier = state.put("answer", visitor, (body.question, answer))
        payload = asdict(answer)
        payload.pop("file_request")
        return {"kind": "answer", "answer_id": identifier, **payload}

    @app.get("/api/documents/{document_id}")
    def download(document_id: str, request: Request):
        title, format, content = owned(document_id, "document", request.state.visitor)
        return Response(content, media_type=_FORMATS[format], headers={"Content-Disposition": _disposition(title, format)})

    app.mount("/static", StaticFiles(directory=_STATIC), name="static")

    @app.get("/")
    def page():
        return FileResponse(_STATIC / "index.html")

    return app


def create_default_app() -> FastAPI:
    from src.retrieval.default import search
    from src.retrieval.retriever import _get_model

    values = dotenv_values(Path(__file__).resolve().parents[2] / ".env")
    account = os.environ.get("CLOUDFLARE_ACCOUNT_ID") or values.get("CLOUDFLARE_ACCOUNT_ID")
    token = os.environ.get("CLOUDFLARE_API_TOKEN") or values.get("CLOUDFLARE_API_TOKEN")
    backup = CloudflareLLM() if account and token else None
    llm = GeminiLLM(attempts=1) if backup else GeminiLLM()
    return create_app(llm=llm, backup=backup, search=search, settings=Settings(), _warmup=_get_model)
