"""Add payment state machine columns, lease tokens, refund flags, and active order unique index

Revision ID: 0005_payment_state_machine
Revises: 0004_payment_active_order_uq
Create Date: 2026-12-27 03:20:00.000000

"""
from typing import Any, Optional, Sequence, Union

from alembic import context, op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision: str = "0005_payment_state_machine"
down_revision: Union[str, None] = "0004_payment_active_order_uq"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

TABLE_NAME = "payment_transactions"
ACTIVE_INDEX = "uq_payment_active_order"
RECONCILE_INDEX = "ix_payment_tx_reconcile"

NEW_ACTIVE_PREDICATE = "status IN ('initiating', 'pending', 'verifying', 'needs_reconciliation', 'paid')"
OLD_ACTIVE_PREDICATE = "status IN ('pending', 'verifying', 'paid')"

NEW_COLUMNS = [
    sa.Column("lease_token", sa.String(length=64), nullable=True),
    sa.Column("lease_expires_at", sa.DateTime(), nullable=True),
    sa.Column("expires_at", sa.DateTime(), nullable=True),
    sa.Column("updated_at", sa.DateTime(), nullable=True),
    sa.Column("gateway_status", sa.String(length=40), nullable=True),
    sa.Column("last_error", sa.Text(), nullable=True),
    sa.Column("reconcile_attempts", sa.Integer(), nullable=False, server_default="0"),
    sa.Column("next_reconcile_at", sa.DateTime(), nullable=True),
    sa.Column("needs_refund", sa.Boolean(), nullable=False, server_default=sa.false()),
    sa.Column("refund_reason", sa.Text(), nullable=True),
    sa.Column("resolved_by_admin_id", sa.String(length=50), nullable=True),
    sa.Column("admin_note", sa.Text(), nullable=True),
]


def _get_inspector(bind: Any) -> Optional[sa.Inspector]:
    if context.is_offline_mode():
        return None
    try:
        return sa.inspect(bind)
    except Exception:
        return None


def _has_column(inspector: Optional[sa.Inspector], table_name: str, col_name: str) -> bool:
    if inspector is None:
        return False
    if table_name not in inspector.get_table_names():
        return False
    return any(c.get("name") == col_name for c in inspector.get_columns(table_name))


def _has_index(inspector: Optional[sa.Inspector], table_name: str, index_name: str) -> bool:
    if inspector is None:
        return False
    if table_name not in inspector.get_table_names():
        return False
    return any(idx.get("name") == index_name for idx in inspector.get_indexes(table_name))


def upgrade() -> None:
    bind = op.get_bind()
    inspector = _get_inspector(bind)
    if inspector is not None and TABLE_NAME not in inspector.get_table_names():
        return

    for col in NEW_COLUMNS:
        if not _has_column(inspector, TABLE_NAME, col.name):
            op.add_column(TABLE_NAME, col)

    if inspector is None or _has_index(inspector, TABLE_NAME, ACTIVE_INDEX):
        op.drop_index(ACTIVE_INDEX, table_name=TABLE_NAME)

    op.create_index(
        ACTIVE_INDEX,
        TABLE_NAME,
        ["order_id"],
        unique=True,
        postgresql_where=sa.text(NEW_ACTIVE_PREDICATE),
        sqlite_where=sa.text(NEW_ACTIVE_PREDICATE),
    )

    if not _has_index(inspector, TABLE_NAME, RECONCILE_INDEX):
        op.create_index(
            RECONCILE_INDEX,
            TABLE_NAME,
            ["status", "next_reconcile_at", "lease_expires_at"],
            unique=False,
        )


def downgrade() -> None:
    bind = op.get_bind()
    inspector = _get_inspector(bind)
    if inspector is not None and TABLE_NAME not in inspector.get_table_names():
        return

    if inspector is None or _has_index(inspector, TABLE_NAME, RECONCILE_INDEX):
        op.drop_index(RECONCILE_INDEX, table_name=TABLE_NAME)

    if inspector is None or _has_index(inspector, TABLE_NAME, ACTIVE_INDEX):
        op.drop_index(ACTIVE_INDEX, table_name=TABLE_NAME)

    op.create_index(
        ACTIVE_INDEX,
        TABLE_NAME,
        ["order_id"],
        unique=True,
        postgresql_where=sa.text(OLD_ACTIVE_PREDICATE),
        sqlite_where=sa.text(OLD_ACTIVE_PREDICATE),
    )

    for col in reversed(NEW_COLUMNS):
        if inspector is None or _has_column(inspector, TABLE_NAME, col.name):
            op.drop_column(TABLE_NAME, col.name)
