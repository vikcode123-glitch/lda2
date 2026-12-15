"""add full text search

Revision ID: 3f43d3eab6f3
Revises: 4fa5198d3638
Create Date: 2026-12-16 01:19:31.598581

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '3f43d3eab6f3'
down_revision: Union[str, Sequence[str], None] = '4fa5198d3638'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade():
    op.execute("""
        CREATE VIRTUAL TABLE search_index
        USING fts5(
            entity_type UNINDEXED,
            entity_id UNINDEXED,
            title,
            content
        )
    """)


def downgrade():
    op.execute("DROP TABLE search_index")
