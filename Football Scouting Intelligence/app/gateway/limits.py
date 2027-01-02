"""How often a visitor may call each kind of address.

Searches are counted in memory: there are many, and a restart only forgets the last minute.
Downloads and AI questions are counted in the database, because Render's free plan restarts the app
after every quiet spell, and that must not hand out a new day's share.

GATEWAY_LIMITS=off switches every limit off.
"""
import math
import os
from datetime import datetime, timedelta, timezone

from sqlalchemy import case
from sqlalchemy.dialects.postgresql import insert
from starlette.concurrency import run_in_threadpool

from app.gateway import record
from app.models import APILimit

in_memory = {}       # (kind, caller): (calls so far, when the count starts again)
MOST_IN_MEMORY = 10_000


def now():
    return datetime.now(timezone.utc)


def switched_off():
    return os.getenv("GATEWAY_LIMITS", "on").lower() == "off"


async def seconds_to_wait(rule, caller):
    """Count this call. None when it may go ahead, or the seconds until the caller can try again."""
    if rule.limit is None or switched_off():
        return None
    if rule.limit.in_memory:
        count, resets_at = count_in_memory(rule, caller)
    else:
        count, resets_at = await run_in_threadpool(count_in_database, rule, caller)
    if count <= rule.limit.calls:
        return None
    return max(1, math.ceil((resets_at - now()).total_seconds()))


def count_in_memory(rule, caller):
    moment = now()
    if len(in_memory) >= MOST_IN_MEMORY:
        for key in [key for key, (_, resets_at) in in_memory.items() if resets_at <= moment]:
            del in_memory[key]
    count, resets_at = in_memory.get((rule.kind, caller), (0, moment))
    if resets_at <= moment:
        count, resets_at = 0, moment + timedelta(seconds=rule.limit.seconds)
    in_memory[rule.kind, caller] = count + 1, resets_at
    return count + 1, resets_at


def count_in_database(rule, caller):
    """One statement, so two calls at the same moment are both counted."""
    moment = now()
    ended = APILimit.resets_at <= moment
    fresh = moment + timedelta(seconds=rule.limit.seconds)
    with record.SessionLocal() as session:
        count, resets_at = session.execute(
            insert(APILimit).values(kind=rule.kind, caller=caller, count=1, resets_at=fresh)
            .on_conflict_do_update(index_elements=[APILimit.kind, APILimit.caller], set_={
                "count": case((ended, 1), else_=APILimit.count + 1),
                "resets_at": case((ended, fresh), else_=APILimit.resets_at),
            })
            .returning(APILimit.count, APILimit.resets_at)
        ).one()
        session.commit()
    return count, resets_at


def in_words(seconds):
    for size, unit in ((3600, "hour"), (60, "minute"), (1, "second")):
        if seconds >= size:
            count = math.ceil(seconds / size)
            return f"{count} {unit}{'s' if count > 1 else ''}"
