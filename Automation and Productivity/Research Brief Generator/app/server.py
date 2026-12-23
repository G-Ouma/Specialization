"""The web page's API. Every brief spends the owner's API credits, so online it sits behind a password (see access.py)."""
import logging
from concurrent.futures import ThreadPoolExecutor
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, field_validator

from app import access, storage, writer
from app.config import DEPTHS, BriefError, missing_keys_message, require_keys
from app.export import FORMATS
from app.outline import check_summary, file_name, support
from app.pipeline import STEPS, Options, clean_sites, create_brief

WEB_DIR = Path(__file__).parent / "web"
UNEXPECTED = "Something unexpected went wrong. The details are in the app's log."

log = logging.getLogger("research_brief")
workers = ThreadPoolExecutor(max_workers=2)


@asynccontextmanager
async def lifespan(app: FastAPI):
    storage.fail_interrupted()
    yield


app = FastAPI(title="Research Brief Generator", lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)


@app.middleware("http")
async def check_session(request: Request, call_next):
    """Everything under /api needs a session when there's a password, apart from signing in itself."""
    path = request.url.path
    if path.startswith("/api/") and path != "/api/session" and access.needs_password():
        if not access.valid_session(request.cookies.get(access.COOKIE)):
            return JSONResponse({"detail": "Sign in to continue."}, status_code=401)
    return await call_next(request)


class BriefRequest(BaseModel):
    topic: str = Field(max_length=300)
    depth: Literal["quick", "standard", "deep"] = "standard"
    notes: str = Field(default="", max_length=500)
    period: Literal["any", "month", "year"] = "any"
    sites: list[str] = Field(default_factory=list, max_length=20)
    refresh: bool = False

    @field_validator("topic", "notes")
    @classmethod
    def tidy(cls, value: str) -> str:
        return " ".join(value.split())

    @field_validator("sites")
    @classmethod
    def site_names(cls, value: list[str]) -> list[str]:
        return clean_sites(value)


class SignIn(BaseModel):
    password: str = Field(max_length=200)


class QuestionRequest(BaseModel):
    question: str = Field(max_length=500)


@app.exception_handler(BriefError)
def show_brief_error(request: Request, error: BriefError):
    return JSONResponse({"detail": str(error)}, status_code=503)


def run_brief(brief_id: int, topic: str, options: Options) -> None:
    try:
        brief = create_brief(topic, options, lambda step, detail: storage.set_progress(brief_id, step, detail))
        storage.finish_brief(brief_id, brief)
    except BriefError as error:
        storage.fail_brief(brief_id, str(error))
    except Exception:
        log.exception("Brief %s failed", brief_id)
        storage.fail_brief(brief_id, UNEXPECTED)


def saved_brief(brief_id: int) -> dict:
    saved = storage.get_brief(brief_id)
    if saved is None:
        raise HTTPException(404, "That brief doesn't exist any more.")
    return saved


def ready_brief(brief_id: int) -> dict:
    saved = saved_brief(brief_id)
    if saved["status"] != "ready":
        raise HTTPException(409, "That brief isn't finished.")
    return saved["brief"]


@app.get("/api/session")
def session(request: Request):
    needed = access.needs_password()
    return {
        "needs_password": needed, "problem": access.setup_problem(),
        "signed_in": not needed or access.valid_session(request.cookies.get(access.COOKIE)),
    }


@app.post("/api/session", status_code=204)
def sign_in(request: SignIn, response: Response):
    if access.setup_problem():
        raise HTTPException(503, access.setup_problem())
    if access.too_many_tries():
        raise HTTPException(429, "Too many wrong passwords. Wait a minute and try again.")
    if not access.right_password(request.password):
        raise HTTPException(401, "That password isn't right.")
    response.set_cookie(
        access.COOKIE, access.new_session(), max_age=access.SESSION_SECONDS, httponly=True, samesite="lax", secure=access.is_online(),
    )


@app.delete("/api/session", status_code=204)
def sign_out(response: Response):
    response.delete_cookie(access.COOKIE)


@app.get("/api/setup")
def setup():
    return {
        "problem": missing_keys_message(),
        "steps": [{"id": key, "name": name} for key, name in STEPS.items()],
        "depths": [{"id": key, "name": depth.name, "sources": depth.sources, "credits": depth.credits} for key, depth in DEPTHS.items()],
    }


@app.get("/api/briefs")
def all_briefs():
    return storage.list_briefs()


@app.post("/api/briefs", status_code=202)
def start_brief(request: BriefRequest):
    if not request.topic:
        raise HTTPException(422, "Enter a topic to research.")
    require_keys()
    settings = request.model_dump(exclude={"topic"})
    brief_id = storage.add_brief(request.topic, settings)
    workers.submit(run_brief, brief_id, request.topic, Options(**settings))
    return {"id": brief_id}


@app.get("/api/briefs/{brief_id}")
def one_brief(brief_id: int):
    saved = saved_brief(brief_id)
    if saved["brief"]:
        for finding in saved["brief"]["findings"]:
            finding["support"] = support(finding)
        saved["brief"]["checks"]["summary"] = check_summary(saved["brief"]["checks"])
    return saved


@app.delete("/api/briefs/{brief_id}", status_code=204)
def remove_brief(brief_id: int):
    if saved_brief(brief_id)["status"] == "working":
        raise HTTPException(409, "Wait for this brief to finish before deleting it.")
    storage.delete_brief(brief_id)


@app.get("/api/briefs/{brief_id}/download/{kind}")
def download(brief_id: int, kind: Literal["pdf", "word", "markdown"]):
    brief = ready_brief(brief_id)
    extension, media_type, build = FORMATS[kind]
    return Response(build(brief), media_type=media_type, headers={"Content-Disposition": f'attachment; filename="{file_name(brief, extension)}"'})


@app.post("/api/briefs/{brief_id}/questions")
def ask_question(brief_id: int, request: QuestionRequest):
    question = " ".join(request.question.split())
    if not question:
        raise HTTPException(422, "Type a question first.")
    brief = ready_brief(brief_id)
    require_keys()
    answer = writer.answer_question(question, brief)
    storage.add_question(brief_id, question, answer)
    return {"question": question, **answer}


@app.get("/")
def home():
    return FileResponse(WEB_DIR / "index.html")


app.mount("/fonts", StaticFiles(directory=WEB_DIR.parent / "fonts"), name="fonts")
app.mount("/static", StaticFiles(directory=WEB_DIR), name="static")
