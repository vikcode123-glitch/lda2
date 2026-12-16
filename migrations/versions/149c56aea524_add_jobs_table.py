
"""add jobs table

Revision ID: 149c56aea524
Revises: 3f43d3eab6f3
Create Date: 2026-12-16 22:05:51.899672
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '149c56aea524'
down_revision: Union[str, Sequence[str], None] = '3f43d3eab6f3'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Create jobs table."""

    op.create_table(
        'jobs',

        sa.Column('id', sa.String(), nullable=False),
        sa.Column('name', sa.String(), nullable=False),

        sa.Column('payload', sa.JSON(), nullable=False),

        sa.Column('status', sa.String(), nullable=False),

        sa.Column('progress', sa.Integer(), nullable=False),
        sa.Column('attempts', sa.Integer(), nullable=False),
        sa.Column('max_attempts', sa.Integer(), nullable=False),

        sa.Column('run_at', sa.DateTime(), nullable=False),

        sa.Column('result', sa.JSON(), nullable=True),
        sa.Column('error', sa.Text(), nullable=True),

        sa.Column('created_at', sa.DateTime(), nullable=False),
        sa.Column('updated_at', sa.DateTime(), nullable=False),

        sa.PrimaryKeyConstraint('id')
    )

    # Indexes created by index=True in the Job model.
    op.create_index(
        op.f('ix_jobs_status'),
        'jobs',
        ['status'],
        unique=False
    )

    op.create_index(
        op.f('ix_jobs_run_at'),
        'jobs',
        ['run_at'],
        unique=False
    )


def downgrade() -> None:
    """Drop jobs table."""

    op.drop_index(op.f('ix_jobs_run_at'), table_name='jobs')
    op.drop_index(op.f('ix_jobs_status'), table_name='jobs')

    op.drop_table('jobs')
