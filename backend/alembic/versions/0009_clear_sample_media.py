"""Clear sample_lecture media references from lessons table (B-12)

Revision ID: 0009_clear_sample_media
Revises: 0008_coupon_reservations
Create Date: 2026-12-27 18:20:00.000000

"""
from typing import Sequence, Union

from alembic import context, op
import sqlalchemy as sa

revision: str = "0009_clear_sample_media"
down_revision: Union[str, None] = "0008_coupon_reservations"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    if context.is_offline_mode():
        op.execute("UPDATE lessons SET audio_url = '' WHERE audio_url LIKE '%sample_lecture%'")
        return

    bind = op.get_bind()
    inspector = sa.inspect(bind)
    existing_tables = set(inspector.get_table_names())

    if "lessons" in existing_tables:
        cols = {c["name"] for c in inspector.get_columns("lessons")}
        if "audio_url" in cols:
            bind.execute(
                sa.text(
                    "UPDATE lessons SET audio_url = '' "
                    "WHERE audio_url LIKE '%sample_lecture%'"
                )
            )
        if "video_url" in cols:
            bind.execute(
                sa.text(
                    "UPDATE lessons SET video_url = NULL "
                    "WHERE video_url LIKE '%sample_lecture%'"
                )
            )


def downgrade() -> None:
    # Intentionally irreversible: deleted sample media must not be restored.
    pass
