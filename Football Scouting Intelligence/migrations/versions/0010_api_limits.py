"""API limits: how many calls each caller has made

Revision ID: 0010
Revises: 0009
Create Date: 2027-01-02 12:30:00

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = '0010'
down_revision: Union[str, Sequence[str], None] = '0009'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        'api_limits',
        sa.Column('kind', sa.String(length=20), primary_key=True),
        sa.Column('caller', sa.String(length=80), primary_key=True),
        sa.Column('count', sa.Integer(), nullable=False),
        sa.Column('resets_at', sa.DateTime(timezone=True), nullable=False),
    )


def downgrade() -> None:
    op.drop_table('api_limits')
