"""Stable IDs, position per season, competition country

Revision ID: 0002
Revises: 0001
Create Date: 2026-12-18 12:27:46.815301

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '0002'
down_revision: Union[str, Sequence[str], None] = '0001'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.add_column('competitions', sa.Column('country', sa.String(length=100), nullable=True))
    op.drop_constraint(op.f('competitions_name_key'), 'competitions', type_='unique')
    op.create_unique_constraint('unique_competition_per_country', 'competitions', ['name', 'country'])
    op.add_column('player_statistics', sa.Column('position', sa.String(length=50), nullable=True))
    # Existing rows keep the position that was stored on the player
    op.execute("UPDATE player_statistics SET position = players.position FROM players WHERE players.id = player_statistics.player_id")
    op.add_column('players', sa.Column('external_id', sa.String(length=50), nullable=True))
    op.add_column('players', sa.Column('nationality', sa.String(length=100), nullable=True))
    op.drop_constraint(op.f('players_name_key'), 'players', type_='unique')
    op.create_index(op.f('ix_players_name'), 'players', ['name'], unique=False)
    op.create_unique_constraint('players_external_id_key', 'players', ['external_id'])
    op.add_column('teams', sa.Column('external_id', sa.String(length=50), nullable=True))
    op.drop_constraint(op.f('teams_name_key'), 'teams', type_='unique')
    op.create_index(op.f('ix_teams_name'), 'teams', ['name'], unique=False)
    op.create_unique_constraint('teams_external_id_key', 'teams', ['external_id'])


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_constraint('teams_external_id_key', 'teams', type_='unique')
    op.drop_index(op.f('ix_teams_name'), table_name='teams')
    op.create_unique_constraint(op.f('teams_name_key'), 'teams', ['name'])
    op.drop_column('teams', 'external_id')
    op.drop_constraint('players_external_id_key', 'players', type_='unique')
    op.drop_index(op.f('ix_players_name'), table_name='players')
    op.create_unique_constraint(op.f('players_name_key'), 'players', ['name'])
    op.drop_column('players', 'nationality')
    op.drop_column('players', 'external_id')
    op.drop_column('player_statistics', 'position')
    op.drop_constraint('unique_competition_per_country', 'competitions', type_='unique')
    op.create_unique_constraint(op.f('competitions_name_key'), 'competitions', ['name'])
    op.drop_column('competitions', 'country')
