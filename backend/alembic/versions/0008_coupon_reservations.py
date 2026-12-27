"""Make coupons.used_count non-null, add reserved_count, and create coupon_reservations table

Revision ID: 0008_coupon_reservations
Revises: 0007_cert_unique
Create Date: 2026-12-27 18:10:00.000000

"""
from typing import Sequence, Union

from alembic import context, op
import sqlalchemy as sa

revision: str = "0008_coupon_reservations"
down_revision: Union[str, None] = "0007_cert_unique"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    if context.is_offline_mode():
        op.execute("UPDATE coupons SET used_count = 0 WHERE used_count IS NULL")
        op.alter_column("coupons", "used_count", existing_type=sa.Integer(), nullable=False, server_default="0")
        op.add_column("coupons", sa.Column("reserved_count", sa.Integer(), nullable=False, server_default="0"))
        op.create_table(
            "coupon_reservations",
            sa.Column("id", sa.String(length=64), primary_key=True),
            sa.Column("coupon_code", sa.String(length=50), sa.ForeignKey("coupons.code", ondelete="CASCADE"), nullable=False),
            sa.Column("order_id", sa.String(length=50), sa.ForeignKey("orders.id", ondelete="CASCADE"), nullable=False),
            sa.Column("user_id", sa.String(length=50), nullable=True),
            sa.Column("authority", sa.String(length=120), nullable=True),
            sa.Column("status", sa.String(length=24), nullable=False, server_default="reserved"),
            sa.Column("expires_at", sa.DateTime(), nullable=True),
            sa.Column("created_at", sa.DateTime(), nullable=False),
            sa.Column("updated_at", sa.DateTime(), nullable=False),
            sa.UniqueConstraint("order_id", name="uq_coupon_res_order"),
        )
        op.create_index("ix_coupon_res_code", "coupon_reservations", ["coupon_code"])
        op.create_index("ix_coupon_res_status", "coupon_reservations", ["status"])
        op.create_index("ix_coupon_res_authority", "coupon_reservations", ["authority"])
        op.create_index("ix_coupon_res_expires", "coupon_reservations", ["expires_at"])
        return

    bind = op.get_bind()
    inspector = sa.inspect(bind)
    existing_tables = set(inspector.get_table_names())

    if "coupons" in existing_tables:
        bind.execute(sa.text("UPDATE coupons SET used_count = 0 WHERE used_count IS NULL"))
        existing_cols = {c["name"] for c in inspector.get_columns("coupons")}
        with op.batch_alter_table("coupons", recreate="auto") as batch_op:
            batch_op.alter_column(
                "used_count",
                existing_type=sa.Integer(),
                nullable=False,
                server_default="0",
            )
            if "reserved_count" not in existing_cols:
                batch_op.add_column(
                    sa.Column(
                        "reserved_count",
                        sa.Integer(),
                        nullable=False,
                        server_default="0",
                    )
                )

    if "coupon_reservations" not in existing_tables:
        op.create_table(
            "coupon_reservations",
            sa.Column("id", sa.String(length=64), primary_key=True),
            sa.Column(
                "coupon_code",
                sa.String(length=50),
                sa.ForeignKey("coupons.code", ondelete="CASCADE"),
                nullable=False,
            ),
            sa.Column(
                "order_id",
                sa.String(length=50),
                sa.ForeignKey("orders.id", ondelete="CASCADE"),
                nullable=False,
            ),
            sa.Column("user_id", sa.String(length=50), nullable=True),
            sa.Column("authority", sa.String(length=120), nullable=True),
            sa.Column("status", sa.String(length=24), nullable=False, server_default="reserved"),
            sa.Column("expires_at", sa.DateTime(), nullable=True),
            sa.Column("created_at", sa.DateTime(), nullable=False),
            sa.Column("updated_at", sa.DateTime(), nullable=False),
            sa.UniqueConstraint("order_id", name="uq_coupon_res_order"),
        )
        op.create_index("ix_coupon_res_code", "coupon_reservations", ["coupon_code"])
        op.create_index("ix_coupon_res_status", "coupon_reservations", ["status"])
        op.create_index("ix_coupon_res_authority", "coupon_reservations", ["authority"])
        op.create_index("ix_coupon_res_expires", "coupon_reservations", ["expires_at"])


def downgrade() -> None:
    if context.is_offline_mode():
        for idx in ("ix_coupon_res_expires", "ix_coupon_res_authority", "ix_coupon_res_status", "ix_coupon_res_code"):
            op.drop_index(idx, table_name="coupon_reservations")
        op.drop_table("coupon_reservations")
        op.drop_column("coupons", "reserved_count")
        op.alter_column("coupons", "used_count", existing_type=sa.Integer(), nullable=True, server_default=None)
        return

    bind = op.get_bind()
    inspector = sa.inspect(bind)
    existing_tables = set(inspector.get_table_names())

    if "coupon_reservations" in existing_tables:
        for idx in ("ix_coupon_res_expires", "ix_coupon_res_authority", "ix_coupon_res_status", "ix_coupon_res_code"):
            op.drop_index(idx, table_name="coupon_reservations")
        op.drop_table("coupon_reservations")

    if "coupons" in existing_tables:
        existing_cols = {c["name"] for c in inspector.get_columns("coupons")}
        with op.batch_alter_table("coupons", recreate="auto") as batch_op:
            if "reserved_count" in existing_cols:
                batch_op.drop_column("reserved_count")
            batch_op.alter_column(
                "used_count",
                existing_type=sa.Integer(),
                nullable=True,
                server_default=None,
            )
