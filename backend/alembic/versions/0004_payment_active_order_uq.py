"""Add partial unique index ensuring one active payment transaction per order

Revision ID: 0004_payment_active_order_uq
Revises: 0003_course_book_pricing_meta
Create Date: 2026-12-27 01:00:00.000000

"""
from typing import Any, Optional, Sequence, Union

from alembic import context, op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision: str = "0004_payment_active_order_uq"
down_revision: Union[str, None] = "0003_course_book_pricing_meta"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

INDEX_NAME = "uq_payment_active_order"
TABLE_NAME = "payment_transactions"
ACTIVE_PREDICATE = "status IN ('pending', 'verifying', 'paid')"


def _get_inspector(bind: Any) -> Optional[sa.Inspector]:
    if context.is_offline_mode():
        return None
    try:
        return sa.inspect(bind)
    except Exception:
        return None


def _has_index(inspector: Optional[sa.Inspector], table_name: str, index_name: str) -> bool:
    if inspector is None:
        return False
    if table_name not in inspector.get_table_names():
        return False
    return any(idx.get("name") == index_name for idx in inspector.get_indexes(table_name))


def upgrade() -> None:
    bind = op.get_bind()
    inspector = _get_inspector(bind)
    if inspector is not None:
        if TABLE_NAME not in inspector.get_table_names():
            return
        if _has_index(inspector, TABLE_NAME, INDEX_NAME):
            return

    op.create_index(
        INDEX_NAME,
        TABLE_NAME,
        ["order_id"],
        unique=True,
        postgresql_where=sa.text(ACTIVE_PREDICATE),
        sqlite_where=sa.text(ACTIVE_PREDICATE),
    )


def downgrade() -> None:
    bind = op.get_bind()
    inspector = _get_inspector(bind)
    if inspector is not None and not _has_index(inspector, TABLE_NAME, INDEX_NAME):
        return
    op.drop_index(INDEX_NAME, table_name=TABLE_NAME)
