"""Remember AI answers, so asking the same thing twice uses one call.

The key is a hash of everything the answer depends on: the model, the instructions, the
question and the version of the player data. When any of them changes the key changes too,
so an old answer is never shown for new data. Answers also expire after KEEP_DAYS, because the
code behind them changes over time.
"""

import hashlib
import json
from datetime import datetime, timedelta, timezone

from sqlalchemy import func
from sqlalchemy.dialects.postgresql import insert

from app.models import AIAnswer, HiddenGem, PlayerStatistics, PlayerStyle


KEEP_DAYS = 30


def data_version(session):
    """Changes whenever players are imported or a model is retrained."""
    count, newest = session.query(func.count(PlayerStatistics.id), func.max(PlayerStatistics.id)).one()
    return [
        count,
        newest,
        session.query(func.max(PlayerStyle.id)).scalar(),
        session.query(func.max(HiddenGem.id)).scalar(),
    ]


def answer_key(kind, session, *parts):
    text = json.dumps([kind, data_version(session), *parts], sort_keys=True, ensure_ascii=False, default=str)
    return hashlib.sha256(text.encode()).hexdigest()


def saved_answer(session, key):
    oldest = datetime.now(timezone.utc) - timedelta(days=KEEP_DAYS)
    row = session.query(AIAnswer).filter(AIAnswer.key == key, AIAnswer.created_at >= oldest).first()
    return json.loads(row.answer) if row else None


def save_answer(session_factory, key, kind, answer):
    with session_factory() as session:
        oldest = datetime.now(timezone.utc) - timedelta(days=KEEP_DAYS)
        session.query(AIAnswer).filter(AIAnswer.created_at < oldest).delete()
        # Two people can ask the same thing at once: the first answer stays
        session.execute(
            insert(AIAnswer).values(key=key, kind=kind, answer=json.dumps(answer, ensure_ascii=False))
            .on_conflict_do_nothing(index_elements=["key"])
        )
        session.commit()
