"""Baseline schema from version 1.0.0

Revision ID: 0001
Revises:
Create Date: 2026-12-18 12:27:45.743812

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '0001'
down_revision: Union[str, Sequence[str], None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.create_table('competitions',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('name', sa.String(length=100), nullable=False),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('name')
    )
    op.create_table('players',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('name', sa.String(length=100), nullable=False),
    sa.Column('position', sa.String(length=50), nullable=True),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('name')
    )
    op.create_table('seasons',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('name', sa.String(length=20), nullable=False),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('name')
    )
    op.create_table('teams',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('name', sa.String(length=100), nullable=False),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('name')
    )
    op.create_table('player_statistics',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('player_id', sa.Integer(), nullable=False),
    sa.Column('team_id', sa.Integer(), nullable=False),
    sa.Column('competition_id', sa.Integer(), nullable=False),
    sa.Column('season_id', sa.Integer(), nullable=False),
    sa.Column('passes_complete', sa.Integer(), nullable=True),
    sa.Column('passes_incomplete', sa.Integer(), nullable=True),
    sa.Column('pass_accuracy', sa.Float(), nullable=True),
    sa.Column('goals', sa.Integer(), nullable=True),
    sa.Column('assists', sa.Integer(), nullable=True),
    sa.Column('shots', sa.Integer(), nullable=True),
    sa.Column('fouls_committed', sa.Integer(), nullable=True),
    sa.Column('yellow_cards', sa.Integer(), nullable=True),
    sa.Column('red_cards', sa.Integer(), nullable=True),
    sa.Column('tackles_won', sa.Integer(), nullable=True),
    sa.Column('tackles_lost', sa.Integer(), nullable=True),
    sa.Column('total_tackles', sa.Integer(), nullable=True),
    sa.Column('tackle_success_rate', sa.Float(), nullable=True),
    sa.Column('tackles_won_per_90', sa.Float(), nullable=True),
    sa.Column('tackles_lost_per_90', sa.Float(), nullable=True),
    sa.Column('interceptions', sa.Integer(), nullable=True),
    sa.Column('interceptions_per_90', sa.Float(), nullable=True),
    sa.Column('clearances', sa.Integer(), nullable=True),
    sa.Column('blocks', sa.Integer(), nullable=True),
    sa.Column('crosses_attempted', sa.Integer(), nullable=True),
    sa.Column('crosses_complete', sa.Integer(), nullable=True),
    sa.Column('cross_accuracy', sa.Float(), nullable=True),
    sa.Column('crosses_attempted_per_90', sa.Float(), nullable=True),
    sa.Column('crosses_complete_per_90', sa.Float(), nullable=True),
    sa.Column('ball_won_opponent_half', sa.Integer(), nullable=True),
    sa.Column('ball_won_own_half', sa.Integer(), nullable=True),
    sa.Column('ball_lost_own_half', sa.Integer(), nullable=True),
    sa.Column('ball_lost_opponent_half', sa.Integer(), nullable=True),
    sa.Column('dribbles', sa.Integer(), nullable=True),
    sa.Column('box_carries', sa.Integer(), nullable=True),
    sa.Column('box_touches', sa.Integer(), nullable=True),
    sa.Column('progressive_passes_complete', sa.Integer(), nullable=True),
    sa.Column('progressive_passes_incomplete', sa.Integer(), nullable=True),
    sa.Column('chances_created', sa.Integer(), nullable=True),
    sa.Column('key_passes', sa.Integer(), nullable=True),
    sa.Column('passes_complete_per_90', sa.Float(), nullable=True),
    sa.Column('passes_incomplete_per_90', sa.Float(), nullable=True),
    sa.Column('goals_per_90', sa.Float(), nullable=True),
    sa.Column('assists_per_90', sa.Float(), nullable=True),
    sa.Column('shots_per_90', sa.Float(), nullable=True),
    sa.Column('fouls_committed_per_90', sa.Float(), nullable=True),
    sa.Column('ball_won_opponent_per_90', sa.Float(), nullable=True),
    sa.Column('ball_won_own_per_90', sa.Float(), nullable=True),
    sa.Column('ball_lost_own_per_90', sa.Float(), nullable=True),
    sa.Column('ball_lost_opponent_per_90', sa.Float(), nullable=True),
    sa.Column('dribbles_per_90', sa.Float(), nullable=True),
    sa.Column('box_carries_per_90', sa.Float(), nullable=True),
    sa.Column('box_touches_per_90', sa.Float(), nullable=True),
    sa.Column('progressive_passes_complete_per_90', sa.Float(), nullable=True),
    sa.Column('progressive_passes_incomplete_per_90', sa.Float(), nullable=True),
    sa.Column('estimated_minutes', sa.Float(), nullable=True),
    sa.Column('matches', sa.Integer(), nullable=True),
    sa.Column('estimated_starts', sa.Integer(), nullable=True),
    sa.Column('estimated_sub_apps', sa.Integer(), nullable=True),
    sa.Column('estimated_90s', sa.Float(), nullable=True),
    sa.Column('aerial_duels_won', sa.Integer(), nullable=True),
    sa.Column('aerial_duels_total', sa.Integer(), nullable=True),
    sa.Column('aerial_duels_success_rate', sa.Float(), nullable=True),
    sa.ForeignKeyConstraint(['competition_id'], ['competitions.id'], ),
    sa.ForeignKeyConstraint(['player_id'], ['players.id'], ),
    sa.ForeignKeyConstraint(['season_id'], ['seasons.id'], ),
    sa.ForeignKeyConstraint(['team_id'], ['teams.id'], ),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('player_id', 'team_id', 'competition_id', 'season_id', name='unique_player_season_statistics')
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_table('player_statistics')
    op.drop_table('teams')
    op.drop_table('seasons')
    op.drop_table('players')
    op.drop_table('competitions')
