"""One way to ask Gemini for an answer in a fixed shape."""
import os
from importlib import import_module
from typing import TypeVar

from pydantic import BaseModel, ValidationError

from app.config import BriefError, settings_place

Answer = TypeVar("Answer", bound=BaseModel)

RETRY_CODES = [408, 429, 500, 502, 503, 504]


def make_client():
    from google import genai
    from google.genai import types

    return genai.Client(
        api_key=os.getenv("GEMINI_API_KEY"),
        http_options=types.HttpOptions(
            timeout=240_000,  # milliseconds
            retry_options=types.HttpRetryOptions(attempts=4, initial_delay=2, max_delay=30, http_status_codes=RETRY_CODES),
        ),
    )


def ask(prompt: str, shape: type[Answer], system: str) -> Answer:
    """Gemini's answer as a checked `shape` object. A badly formed answer gets one more try."""
    from google.genai import errors

    client = make_client()
    config = {
        "system_instruction": system,
        "response_mime_type": "application/json",
        "response_json_schema": shape.model_json_schema(),
    }

    for _ in range(2):
        try:
            response = client.models.generate_content(model=os.getenv("GEMINI_MODEL"), contents=prompt, config=config)
        except errors.APIError as error:
            raise BriefError(explain(error)) from error
        except network_errors() as error:
            raise BriefError("Couldn't reach Gemini. Check the internet connection and try again.") from error
        try:
            return shape.model_validate_json(response.text or "")
        except ValidationError:
            continue

    raise BriefError("Gemini didn't return a usable answer. Try again, or word the topic differently.")


def network_errors() -> tuple:
    """Newer versions of Google's library connect through httpx2 and older ones through httpx."""
    found = []
    for name in ("httpx", "httpx2"):
        try:
            found.append(import_module(name).HTTPError)
        except ImportError:
            continue
    return tuple(found)


def explain(error) -> str:
    message = str(error.message or "")
    if error.code == 429:
        return "Gemini's usage limit is reached. Wait a minute and try again, or check the quota on your key."
    if error.code in (401, 403) or "API key" in message:
        return f"Gemini refused the API key. Check GEMINI_API_KEY {settings_place()}."
    if error.code == 404:
        return f"Gemini doesn't know the model {os.getenv('GEMINI_MODEL')!r}. Check GEMINI_MODEL {settings_place()}."
    if error.code and error.code >= 500:
        return "Gemini is busy or down right now. Try again in a few minutes."
    return f"Gemini couldn't handle the request ({error.code}). {message}".strip()
