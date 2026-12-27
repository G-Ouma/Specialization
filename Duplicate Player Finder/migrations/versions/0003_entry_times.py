"""Entry times: when each appearance and event was saved, so undo can tell what came after a merge

Revision ID: 0003
Revises: 0002
Create Date: 2026-12-27 10:00:00

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = '0003'
down_revision: Union[str, Sequence[str], None] = '0002'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    for table in ('appearances', 'events'):
        op.add_column(table, sa.Column('created_at', sa.DateTime(timezone=True), nullable=True))
        # The real time was not kept for rows already there, so use the day of the match
        op.execute(f"UPDATE {table} SET created_at = matches.played_on FROM matches WHERE matches.id = {table}.match_id")
        op.alter_column(table, 'created_at', nullable=False, server_default=sa.func.clock_timestamp())


def downgrade() -> None:
    for table in ('events', 'appearances'):
        op.drop_column(table, 'created_at')
