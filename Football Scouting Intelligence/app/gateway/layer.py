"""The layer itself: every request goes through Gateway before the app sees it."""
import logging
import time
import uuid

from starlette.concurrency import run_in_threadpool
from starlette.datastructures import Headers, MutableHeaders
from starlette.responses import JSONResponse

from app.gateway import limits, record
from app.gateway.rules import find_rule

MAX_BODY_BYTES = 100 * 1024
logger = logging.getLogger(__name__)


class Gateway:
    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)

        # Always our own number: one sent by the caller could be made up or repeated
        request_id = uuid.uuid4().hex[:12]
        started = time.perf_counter()
        path, rule = find_rule(scope["app"].routes, scope)
        caller = record.visitor_label(record.client_address(scope))
        status = None

        async def numbered(message):
            nonlocal status
            if message["type"] == "http.response.start":
                status = message["status"]
                MutableHeaders(scope=message)["X-Request-ID"] = request_id
            await send(message)

        async def reply(code, detail, headers=None):
            await JSONResponse({"detail": detail}, status_code=code, headers=headers)(scope, receive, numbered)

        try:
            if rule is None:
                logger.error("%s has no rule in app/gateway/rules.py, so it is closed", path)
                return await reply(403, "This address is not open.")
            body = await read_body(scope, receive)
            if body is None:
                return await reply(413, f"That request is too large. The limit is {MAX_BODY_BYTES // 1024} KB.")
            wait = await limits.seconds_to_wait(rule, caller)
            if wait:
                return await reply(429, f"{rule.limit.message} Try again in {limits.in_words(wait)}.", {"Retry-After": str(wait)})
            await self.app(scope, replay(body, receive), numbered)
        except Exception:
            logger.error("Request %s failed", request_id)
            if status is None:
                await reply(500, f"Sorry, something went wrong. Request number: {request_id}")
            raise  # the server still logs the full error
        finally:
            if rule is None or rule.recorded:
                await self.save(
                    request_id=request_id, caller=caller, method=scope["method"], path=path,
                    status=status or 500, duration_ms=round((time.perf_counter() - started) * 1000),
                )

    async def save(self, **details):
        """The caller already has the reply, so this neither delays it nor can spoil it."""
        try:
            await run_in_threadpool(record.save, **details)
        except Exception:
            logger.exception("Request %s could not be recorded", details["request_id"])


async def read_body(scope, receive):
    """The whole body, or None when it is over the limit. Stops reading as soon as it is."""
    headers = Headers(scope=scope)
    length = headers.get("content-length", "")
    if length.isdigit() and int(length) > MAX_BODY_BYTES:
        return None
    if not length and "transfer-encoding" not in headers:
        return b""
    body = b""
    while True:
        message = await receive()
        body += message.get("body", b"")
        if len(body) > MAX_BODY_BYTES:
            return None
        if not message.get("more_body"):
            return body


def replay(body, receive):
    """Hand the body that was read to the app, then pass on whatever the server says next."""
    sent = False

    async def receive_again():
        nonlocal sent
        if sent:
            return await receive()
        sent = True
        return {"type": "http.request", "body": body, "more_body": False}

    return receive_again
