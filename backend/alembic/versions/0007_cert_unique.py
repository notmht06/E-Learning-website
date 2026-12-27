"""Add unique constraint on certificates(user_id, course_id)

Revision ID: 0007_cert_unique
Revises: 0006_quiz_tables
Create Date: 2026-12-27 17:55:00.000000

"""
from typing import Sequence, Union

from alembic import context, op
import sqlalchemy as sa

revision: str = "0007_cert_unique"
down_revision: Union[str, None] = "0006_quiz_tables"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

UQ_NAME = "uq_cert_user_course"


def upgrade() -> None:
    if context.is_offline_mode():
        op.create_unique_constraint(UQ_NAME, "certificates", ["user_id", "course_id"])
        return

    bind = op.get_bind()
    inspector = sa.inspect(bind)
    if "certificates" not in inspector.get_table_names():
        return

    # Deduplicate any pre-existing (user_id, course_id) rows before adding the constraint
    certs = sa.table(
        "certificates",
        sa.column("id", sa.String()),
        sa.column("user_id", sa.String()),
        sa.column("course_id", sa.String()),
        sa.column("issued_at", sa.DateTime()),
    )
    rows = bind.execute(
        sa.select(certs.c.id, certs.c.user_id, certs.c.course_id).order_by(certs.c.issued_at.desc())
    ).fetchall()
    seen: set[tuple[str, str]] = set()
    to_delete: list[str] = []
    for cid, uid, course_id in rows:
        key = (str(uid), str(course_id))
        if key in seen:
            to_delete.append(str(cid))
        else:
            seen.add(key)
    for dup_id in to_delete:
        bind.execute(certs.delete().where(certs.c.id == dup_id))

    existing_uqs = {uq.get("name") for uq in inspector.get_unique_constraints("certificates")}
    if UQ_NAME not in existing_uqs:
        with op.batch_alter_table("certificates", recreate="auto") as batch_op:
            batch_op.create_unique_constraint(UQ_NAME, ["user_id", "course_id"])


def downgrade() -> None:
    if context.is_offline_mode():
        op.drop_constraint(UQ_NAME, "certificates", type_="unique")
        return

    bind = op.get_bind()
    inspector = sa.inspect(bind)
    if "certificates" not in inspector.get_table_names():
        return
    existing_uqs = {uq.get("name") for uq in inspector.get_unique_constraints("certificates")}
    if UQ_NAME in existing_uqs:
        with op.batch_alter_table("certificates", recreate="auto") as batch_op:
            batch_op.drop_constraint(UQ_NAME, type_="unique")
