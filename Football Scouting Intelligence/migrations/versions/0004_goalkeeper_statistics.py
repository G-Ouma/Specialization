"""Goalkeeper statistics

Revision ID: 0004
Revises: 0003
Create Date: 2026-12-20 07:00:00

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = '0004'
down_revision: Union[str, Sequence[str], None] = '0003'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

COLUMNS = [
    ('saves', sa.Integer()),
    ('goals_conceded', sa.Integer()),
    ('shots_on_target_faced', sa.Integer()),
    ('save_percentage', sa.Float()),
    ('xg_on_target_faced', sa.Float()),
    ('goals_prevented', sa.Float()),
    ('goals_prevented_per_90', sa.Float()),
    ('claims', sa.Integer()),
    ('punches', sa.Integer()),
    ('high_balls_per_90', sa.Float()),
    ('sweeper_actions', sa.Integer()),
    ('sweeper_actions_per_90', sa.Float()),
]


def upgrade() -> None:
    # Empty until the data is imported again: app.prepare_database does that on the next start
    for name, column_type in COLUMNS:
        op.add_column('player_statistics', sa.Column(name, column_type, nullable=True))


def downgrade() -> None:
    for name, _ in reversed(COLUMNS):
        op.drop_column('player_statistics', name)
