"""Player styles: each player-season's playing style from the clustering model

Revision ID: 0006
Revises: 0005
Create Date: 2026-12-22 10:30:00

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = '0006'
down_revision: Union[str, Sequence[str], None] = '0005'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        'player_styles',
        sa.Column('id', sa.Integer(), primary_key=True),
        sa.Column('statistics_id', sa.Integer(), sa.ForeignKey('player_statistics.id', ondelete='CASCADE'), nullable=False, unique=True),
        sa.Column('group', sa.String(length=30), nullable=False),
        sa.Column('style', sa.String(length=40), nullable=False),
        sa.Column('match', sa.Integer(), nullable=False),
        sa.Column('defining', sa.String(length=200), nullable=False, server_default=''),
        sa.Column('model_version', sa.String(length=20), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    )
    op.create_index('ix_player_styles_style', 'player_styles', ['style'])


def downgrade() -> None:
    op.drop_index('ix_player_styles_style', table_name='player_styles')
    op.drop_table('player_styles')
