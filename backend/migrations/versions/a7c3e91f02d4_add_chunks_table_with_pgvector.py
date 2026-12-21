"""add chunks table with pgvector

Revision ID: a7c3e91f02d4
Revises: 6eba45956bee
Create Date: 2026-12-21 18:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from pgvector.sqlalchemy import Vector


# revision identifiers, used by Alembic.
revision: str = 'a7c3e91f02d4'
down_revision: Union[str, Sequence[str], None] = '6eba45956bee'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    # TODO(human): turn on the pgvector extension in this database (one line, see the step notes)
    op.execute("CREATE EXTENSION IF NOT EXISTS vector")
    op.create_table(
        'chunks',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('book_id', sa.String(length=32), nullable=False),
        sa.Column('chunk_index', sa.Integer(), nullable=False),
        sa.Column('page_start', sa.Integer(), nullable=False),
        sa.Column('page_end', sa.Integer(), nullable=False),
        sa.Column('text', sa.Text(), nullable=False),
        # 768 is frozen here on purpose: a migration is a snapshot of one moment,
        # so it must not change if config.EMBED_DIM changes later.
        sa.Column('embedding', Vector(768), nullable=False),
        sa.ForeignKeyConstraint(['book_id'], ['books.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('book_id', 'chunk_index'),
    )
    op.create_index(op.f('ix_chunks_book_id'), 'chunks', ['book_id'], unique=False)


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_index(op.f('ix_chunks_book_id'), table_name='chunks')
    op.drop_table('chunks')
    # The extension is left installed: removing it isn't needed to undo this table.
