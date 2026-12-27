"""Match names: a simple form of each name, with an index for finding similar ones

Revision ID: 0002
Revises: 0001
Create Date: 2026-12-27 09:00:00

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

from app.text import match_key


revision: str = '0002'
down_revision: Union[str, Sequence[str], None] = '0001'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.execute("CREATE EXTENSION IF NOT EXISTS pg_trgm")
    op.add_column('players', sa.Column('match_name', sa.String(length=100), nullable=True))

    # Fill in the players who are already there
    players = sa.table('players', sa.column('id', sa.Integer), sa.column('name', sa.String), sa.column('match_name', sa.String))
    connection = op.get_bind()
    for player_id, name in connection.execute(sa.select(players.c.id, players.c.name)).all():
        connection.execute(sa.update(players).where(players.c.id == player_id).values(match_name=match_key(name)))

    op.alter_column('players', 'match_name', nullable=False)
    op.create_index('ix_players_match_name', 'players', ['match_name'], postgresql_using='gin', postgresql_ops={'match_name': 'gin_trgm_ops'})
    op.create_index('ix_players_date_of_birth', 'players', ['date_of_birth'])


def downgrade() -> None:
    op.drop_index('ix_players_date_of_birth', table_name='players')
    op.drop_index('ix_players_match_name', table_name='players')
    op.drop_column('players', 'match_name')
