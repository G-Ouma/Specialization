"""An AI model we host ourselves, so no player data goes to an outside AI service.

Ollama, vLLM and llama.cpp all offer the same "chat completions" web address, so this one
client works with any of them. Set:

    PRIVATE_AI_URL    e.g. http://localhost:11434/v1 (Ollama on the same machine)
    PRIVATE_AI_MODEL  e.g. qwen3.5:9b
    PRIVATE_AI_KEY    only if the model server asks for a key
    PRIVATE_AI_REASONING  optional: how long the model thinks first, e.g. none or low

When PRIVATE_AI_URL is set, Gemini and Claude are never used, not even when our own server
is down: the assistant says it is unavailable instead.
"""

import logging
import os
import re

import httpx

# The first question after a quiet spell can wait for the model to load into memory
TIMEOUT = httpx.Timeout(180, connect=10)
MAX_TOKENS = 1500    # answers are under 120 words; the rest is room to think
TEMPERATURE = 0.2  # low, so the same request picks the same search each time
THINKING = re.compile(r"<think>.*?</think>", re.DOTALL)


class PrivateAIError(Exception):
    """Our model server could not be reached or sent something unusable."""


class PrivateAI:
    def __init__(self, url, model, key=None, reasoning=None, transport=None):
        self.model = model
        self.reasoning = reasoning
        self.http = httpx.Client(
            base_url=url.rstrip("/") + "/", timeout=TIMEOUT, transport=transport,
            headers={"Authorization": f"Bearer {key}"} if key else {},
        )

    def complete(self, messages, tools=None):
        """The model's next message, and the tokens it read and wrote."""
        body = {"model": self.model, "messages": messages, "max_tokens": MAX_TOKENS, "temperature": TEMPERATURE}
        if tools:
            body["tools"] = tools
        if self.reasoning:
            body["reasoning_effort"] = self.reasoning
        try:
            response = self.http.post("chat/completions", json=body)
            response.raise_for_status()
            data = response.json()
            message = data["choices"][0]["message"]
            usage = data.get("usage") or {}
        except (httpx.HTTPError, ValueError, KeyError, IndexError, TypeError) as error:
            logging.getLogger(__name__).warning("Private AI call failed: %r", error)
            raise PrivateAIError(str(error)) from error
        return message, usage.get("prompt_tokens") or 0, usage.get("completion_tokens") or 0


def is_set():
    return bool(os.getenv("PRIVATE_AI_URL"))


def make_private_client():
    return PrivateAI(
        os.getenv("PRIVATE_AI_URL"), os.getenv("PRIVATE_AI_MODEL"),
        key=os.getenv("PRIVATE_AI_KEY"), reasoning=os.getenv("PRIVATE_AI_REASONING"),
    )


def message_text(message):
    """What the model wrote for the scout, without its thinking."""
    return THINKING.sub("", message.get("content") or "").strip()
