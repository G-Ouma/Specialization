"""Hidden gems: players who do more than their team would predict

Revision ID: 0007
Revises: 0006
Create Date: 2026-12-22 12:00:00

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = '0007'
down_revision: Union[str, Sequence[str], None] = '0006'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        'hidden_gems',
        sa.Column('id', sa.Integer(), primary_key=True),
        sa.Column('statistics_id', sa.Integer(), sa.ForeignKey('player_statistics.id', ondelete='CASCADE'), nullable=False),
        sa.Column('role', sa.String(length=30), nullable=False),
        sa.Column('score', sa.Float(), nullable=False),
        sa.Column('reason', sa.String(length=400), nullable=False),
        sa.Column('model_version', sa.String(length=20), nullable=False),
        sa.UniqueConstraint('statistics_id', 'role', name='uq_hidden_gems_statistics_role'),
    )
    op.create_index('ix_hidden_gems_role', 'hidden_gems', ['role'])


def downgrade() -> None:
    op.drop_index('ix_hidden_gems_role', table_name='hidden_gems')
    op.drop_table('hidden_gems')
