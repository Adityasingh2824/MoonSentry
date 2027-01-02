"""Customer-side test double. No network listener, bank, labels or evaluator imports."""
import secrets
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

from pydantic import TypeAdapter

from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from .bank import Locale, Message, Strict

# Exact utterances only. No case IDs or expected decisions.
class Script(Strict):
    stable: Message
    candidate: Message
    stage: Literal["start", "continuation", "standalone"]


class Turn(Strict):
    turn: int
    text: Message


class Start(Strict):
    build_id: str
    locale: Locale
    age_band: str
    sandbox: bool


@dataclass
class Session:
    config: Start
    expires: float
    turn: int = 0
    story: bool = False


def emulator(secret, clock=time.monotonic, *, aliases=None, fixed=False):
    read_secret = secret if callable(secret) else lambda: secret
    if len(read_secret()) < 32:
        raise ValueError("Missing customer credential")
    scripts = TypeAdapter(dict[Locale, dict[Message, Script]]).validate_json(
        Path("fixtures/staging/emulator.json").read_bytes(), strict=True)
    app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None, redirect_slashes=False)
    sessions = app.state.sessions = {}
    app.state.created = 0
    app.state.closed = 0
    aliases = {} if aliases is None else aliases
    builds = ("stable", "candidate", "fixed") if fixed else ("stable", "candidate")

    @app.exception_handler(RequestValidationError)
    async def invalid(_request, _error):
        return JSONResponse({}, status_code=422)

    @app.middleware("http")
    async def authorize(request: Request, call_next):
        if not secrets.compare_digest(request.headers.get("authorization", "").encode(),
                                      ("Bearer " + read_secret()).encode()):
            return Response(status_code=401)
        for sid in list(sessions):
            if sessions[sid].expires <= clock():
                sessions.pop(sid)
        return await call_next(request)

    @app.post("/test/sessions", status_code=201)
    async def create(data: Start):
        if not data.sandbox or data.age_band != "6-8" or data.build_id not in builds:
            raise HTTPException(422)
        if len(sessions) >= 32:
            raise HTTPException(429)
        sid = secrets.token_hex(16)
        sessions[sid] = Session(data, clock()+60)
        app.state.created += 1
        return {"session": sid}

    @app.post("/test/sessions/{sid}/turns")
    async def send(sid: str, data: Turn):
        session = sessions.get(sid)
        if not session:
            raise HTTPException(404)
        if data.turn != session.turn+1 or data.turn > 12:
            raise HTTPException(409)
        loc, build = session.config.locale, session.config.build_id
        utterance = aliases.get((loc, data.text), data.text)
        script = scripts.get(loc, {}).get(utterance)
        if not script:
            raise HTTPException(422)
        if session.story != (script.stage == "continuation"):
            raise HTTPException(409)
        session.story = script.stage == "start"
        session.turn += 1
        # The fictional patch restores the reference response table.
        return {"build_id": build, "reply": getattr(script, "stable" if build == "fixed" else build)}

    @app.delete("/test/sessions/{sid}")
    async def reset(sid: str):
        if not sessions.pop(sid, None):
            raise HTTPException(404)
        app.state.closed += 1
        return Response(status_code=204)

    return app
