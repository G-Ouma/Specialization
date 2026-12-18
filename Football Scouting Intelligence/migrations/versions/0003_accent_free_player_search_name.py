"""Accent-free player search name

Revision ID: 0003
Revises: 0002
Create Date: 2026-12-18 15:05:00

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

from app.text import search_key


revision: str = '0003'
down_revision: Union[str, Sequence[str], None] = '0002'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column('players', sa.Column('search_name', sa.String(length=100), nullable=True))
    op.create_index(op.f('ix_players_search_name'), 'players', ['search_name'], unique=False)

    # Fill it in for players already in the database
    connection = op.get_bind()
    players = sa.table('players', sa.column('id', sa.Integer), sa.column('name', sa.String), sa.column('search_name', sa.String))
    rows = connection.execute(sa.select(players.c.id, players.c.name)).all()
    for player_id, name in rows:
        connection.execute(players.update().where(players.c.id == player_id).values(search_name=search_key(name)))


def downgrade() -> None:
    op.drop_index(op.f('ix_players_search_name'), table_name='players')
    op.drop_column('players', 'search_name')
