"""First tables: clubs, players, matches, events and the merge log

Revision ID: 0001
Revises: 
Create Date: 2026-12-27 08:44:07.528295

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision: str = '0001'
down_revision: Union[str, Sequence[str], None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.create_table('teams',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('name', sa.String(length=100), nullable=False),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('name')
    )
    op.create_table('matches',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('played_on', sa.Date(), nullable=False),
    sa.Column('home_team_id', sa.Integer(), nullable=False),
    sa.Column('away_team_id', sa.Integer(), nullable=False),
    sa.CheckConstraint('home_team_id <> away_team_id', name='ck_matches_two_teams'),
    sa.ForeignKeyConstraint(['away_team_id'], ['teams.id'], ),
    sa.ForeignKeyConstraint(['home_team_id'], ['teams.id'], ),
    sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_matches_played_on'), 'matches', ['played_on'], unique=False)
    op.create_table('players',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('name', sa.String(length=100), nullable=False),
    sa.Column('search_name', sa.String(length=100), nullable=False),
    sa.Column('date_of_birth', sa.Date(), nullable=True),
    sa.Column('team_id', sa.Integer(), nullable=True),
    sa.Column('position', sa.String(length=50), nullable=True),
    sa.Column('shirt_number', sa.Integer(), nullable=True),
    sa.Column('merged_into_id', sa.Integer(), nullable=True),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.CheckConstraint('merged_into_id <> id', name='ck_players_not_merged_into_self'),
    sa.ForeignKeyConstraint(['merged_into_id'], ['players.id'], ),
    sa.ForeignKeyConstraint(['team_id'], ['teams.id'], ),
    sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_players_merged_into_id'), 'players', ['merged_into_id'], unique=False)
    op.create_index(op.f('ix_players_search_name'), 'players', ['search_name'], unique=False)
    op.create_index(op.f('ix_players_team_id'), 'players', ['team_id'], unique=False)
    op.create_table('appearances',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('match_id', sa.Integer(), nullable=False),
    sa.Column('player_id', sa.Integer(), nullable=False),
    sa.Column('team_id', sa.Integer(), nullable=False),
    sa.Column('minutes', sa.Integer(), nullable=False),
    sa.CheckConstraint('minutes BETWEEN 0 AND 130', name='ck_appearances_minutes'),
    sa.ForeignKeyConstraint(['match_id'], ['matches.id'], ),
    sa.ForeignKeyConstraint(['player_id'], ['players.id'], ),
    sa.ForeignKeyConstraint(['team_id'], ['teams.id'], ),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('match_id', 'player_id', name='uq_appearances_match_player')
    )
    op.create_index(op.f('ix_appearances_player_id'), 'appearances', ['player_id'], unique=False)
    op.create_table('merges',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('kept_player_id', sa.Integer(), nullable=False),
    sa.Column('merged_player_id', sa.Integer(), nullable=False),
    sa.Column('merged_by', sa.String(length=100), nullable=False),
    sa.Column('reason', sa.Text(), nullable=True),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('undone_at', sa.DateTime(timezone=True), nullable=True),
    sa.Column('undone_by', sa.String(length=100), nullable=True),
    sa.Column('undo_reason', sa.Text(), nullable=True),
    sa.CheckConstraint('kept_player_id <> merged_player_id', name='ck_merges_two_players'),
    sa.ForeignKeyConstraint(['kept_player_id'], ['players.id'], ),
    sa.ForeignKeyConstraint(['merged_player_id'], ['players.id'], ),
    sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_merges_kept_player_id'), 'merges', ['kept_player_id'], unique=False)
    op.create_index('uq_merges_active', 'merges', ['merged_player_id'], unique=True, postgresql_where=sa.text('undone_at IS NULL'))
    op.create_table('not_duplicates',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('first_player_id', sa.Integer(), nullable=False),
    sa.Column('second_player_id', sa.Integer(), nullable=False),
    sa.Column('reason', sa.Text(), nullable=False),
    sa.Column('decided_by', sa.String(length=100), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.CheckConstraint('first_player_id < second_player_id', name='ck_not_duplicates_order'),
    sa.ForeignKeyConstraint(['first_player_id'], ['players.id'], ),
    sa.ForeignKeyConstraint(['second_player_id'], ['players.id'], ),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('first_player_id', 'second_player_id', name='uq_not_duplicates_pair')
    )
    op.create_table('events',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('match_id', sa.Integer(), nullable=False),
    sa.Column('player_id', sa.Integer(), nullable=False),
    sa.Column('kind', sa.String(length=20), nullable=False),
    sa.Column('minute', sa.Integer(), nullable=False),
    sa.CheckConstraint("kind IN ('goal', 'assist', 'shot', 'yellow_card', 'red_card')", name='ck_events_kind'),
    sa.CheckConstraint('minute BETWEEN 0 AND 130', name='ck_events_minute'),
    sa.ForeignKeyConstraint(['match_id', 'player_id'], ['appearances.match_id', 'appearances.player_id'], name='fk_events_appearance', initially='DEFERRED', deferrable=True),
    sa.PrimaryKeyConstraint('id')
    )
    op.create_index('ix_events_player_match', 'events', ['player_id', 'match_id'], unique=False)
    op.create_table('merge_changes',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('merge_id', sa.Integer(), nullable=False),
    sa.Column('table_name', sa.String(length=50), nullable=False),
    sa.Column('row_id', sa.Integer(), nullable=False),
    sa.Column('before', postgresql.JSONB(astext_type=sa.Text()), nullable=False),
    sa.Column('after', postgresql.JSONB(none_as_null=True, astext_type=sa.Text()), nullable=True),
    sa.ForeignKeyConstraint(['merge_id'], ['merges.id'], ),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('merge_id', 'table_name', 'row_id', name='uq_merge_changes_row')
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_table('merge_changes')
    op.drop_index('ix_events_player_match', table_name='events')
    op.drop_table('events')
    op.drop_table('not_duplicates')
    op.drop_index('uq_merges_active', table_name='merges', postgresql_where=sa.text('undone_at IS NULL'))
    op.drop_index(op.f('ix_merges_kept_player_id'), table_name='merges')
    op.drop_table('merges')
    op.drop_index(op.f('ix_appearances_player_id'), table_name='appearances')
    op.drop_table('appearances')
    op.drop_index(op.f('ix_players_team_id'), table_name='players')
    op.drop_index(op.f('ix_players_search_name'), table_name='players')
    op.drop_index(op.f('ix_players_merged_into_id'), table_name='players')
    op.drop_table('players')
    op.drop_index(op.f('ix_matches_played_on'), table_name='matches')
    op.drop_table('matches')
    op.drop_table('teams')
