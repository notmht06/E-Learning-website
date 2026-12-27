"""Add quizzes and quiz_questions tables and migrate SiteConfig quiz:* entries

Revision ID: 0006_quiz_tables
Revises: 0005_payment_state_machine
Create Date: 2026-12-27 17:45:00.000000

"""
import json
import uuid
from datetime import datetime
from typing import Sequence, Union

from alembic import context, op
import sqlalchemy as sa

revision: str = "0006_quiz_tables"
down_revision: Union[str, None] = "0005_payment_state_machine"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    if context.is_offline_mode():
        op.create_table(
            "quizzes",
            sa.Column("id", sa.String(length=80), primary_key=True),
            sa.Column("course_id", sa.String(length=120), nullable=False),
            sa.Column("chapter_id", sa.Integer(), nullable=False),
            sa.Column("title", sa.String(length=255), nullable=False),
            sa.Column("pass_threshold", sa.Integer(), nullable=False, server_default="70"),
            sa.Column("created_at", sa.DateTime(), nullable=False),
            sa.Column("updated_at", sa.DateTime(), nullable=False),
            sa.UniqueConstraint("course_id", "chapter_id", name="uq_quiz_course_chapter"),
        )
        op.create_index("ix_quizzes_course_id", "quizzes", ["course_id"])
        op.create_table(
            "quiz_questions",
            sa.Column("id", sa.String(length=80), primary_key=True),
            sa.Column(
                "quiz_id",
                sa.String(length=80),
                sa.ForeignKey("quizzes.id", ondelete="CASCADE"),
                nullable=False,
            ),
            sa.Column("question_key", sa.String(length=64), nullable=False),
            sa.Column("order_index", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("question_text", sa.Text(), nullable=False),
            sa.Column("options_json", sa.JSON(), nullable=False),
            sa.Column("correct_index", sa.Integer(), nullable=False),
            sa.Column("explanation", sa.Text(), nullable=False, server_default=""),
        )
        op.create_index("ix_quiz_questions_quiz_id", "quiz_questions", ["quiz_id"])
        return

    bind = op.get_bind()
    inspector = sa.inspect(bind)
    existing_tables = set(inspector.get_table_names())

    if "quizzes" not in existing_tables:
        op.create_table(
            "quizzes",
            sa.Column("id", sa.String(length=80), primary_key=True),
            sa.Column("course_id", sa.String(length=120), nullable=False),
            sa.Column("chapter_id", sa.Integer(), nullable=False),
            sa.Column("title", sa.String(length=255), nullable=False),
            sa.Column("pass_threshold", sa.Integer(), nullable=False, server_default="70"),
            sa.Column("created_at", sa.DateTime(), nullable=False),
            sa.Column("updated_at", sa.DateTime(), nullable=False),
            sa.UniqueConstraint("course_id", "chapter_id", name="uq_quiz_course_chapter"),
        )
        op.create_index("ix_quizzes_course_id", "quizzes", ["course_id"])

    if "quiz_questions" not in existing_tables:
        op.create_table(
            "quiz_questions",
            sa.Column("id", sa.String(length=80), primary_key=True),
            sa.Column(
                "quiz_id",
                sa.String(length=80),
                sa.ForeignKey("quizzes.id", ondelete="CASCADE"),
                nullable=False,
            ),
            sa.Column("question_key", sa.String(length=64), nullable=False),
            sa.Column("order_index", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("question_text", sa.Text(), nullable=False),
            sa.Column("options_json", sa.JSON(), nullable=False),
            sa.Column("correct_index", sa.Integer(), nullable=False),
            sa.Column("explanation", sa.Text(), nullable=False, server_default=""),
        )
        op.create_index("ix_quiz_questions_quiz_id", "quiz_questions", ["quiz_id"])

    # Migrate any admin-saved quizzes from site_configs (key = 'quiz:{course_id}:{chapter_id}')
    if "site_configs" not in existing_tables:
        return

    site_configs = sa.table(
        "site_configs",
        sa.column("key", sa.String()),
        sa.column("value_json", sa.Text()),
    )
    quizzes_tbl = sa.table(
        "quizzes",
        sa.column("id", sa.String()),
        sa.column("course_id", sa.String()),
        sa.column("chapter_id", sa.Integer()),
        sa.column("title", sa.String()),
        sa.column("pass_threshold", sa.Integer()),
        sa.column("created_at", sa.DateTime()),
        sa.column("updated_at", sa.DateTime()),
    )
    questions_tbl = sa.table(
        "quiz_questions",
        sa.column("id", sa.String()),
        sa.column("quiz_id", sa.String()),
        sa.column("question_key", sa.String()),
        sa.column("order_index", sa.Integer()),
        sa.column("question_text", sa.Text()),
        sa.column("options_json", sa.JSON()),
        sa.column("correct_index", sa.Integer()),
        sa.column("explanation", sa.Text()),
    )

    rows = bind.execute(
        sa.select(site_configs.c.key, site_configs.c.value_json).where(
            site_configs.c.key.like("quiz:%")
        )
    ).fetchall()

    now_dt = datetime.utcnow()
    for key, value_json in rows:
        raw_suffix = str(key)[len("quiz:"):]
        if ":" not in raw_suffix:
            continue
        course_id, ch_str = raw_suffix.rsplit(":", 1)
        course_id = course_id.strip()
        try:
            chapter_id = int(ch_str.strip())
        except ValueError:
            continue
        if not course_id:
            continue

        already = bind.execute(
            sa.select(quizzes_tbl.c.id).where(
                quizzes_tbl.c.course_id == course_id,
                quizzes_tbl.c.chapter_id == chapter_id,
            )
        ).first()
        if already:
            continue

        try:
            data = json.loads(value_json or "{}")
        except Exception:
            continue
        raw_questions = data.get("questions") if isinstance(data, dict) else None
        if not isinstance(raw_questions, list) or not raw_questions:
            continue

        quiz_id = f"qz-{uuid.uuid4().hex[:12]}"
        title = str(data.get("title") or f"آزمونک فصل {chapter_id}").strip()[:255]
        try:
            pass_threshold = max(40, min(100, int(data.get("pass_threshold") or 70)))
        except (ValueError, TypeError):
            pass_threshold = 70

        bind.execute(
            quizzes_tbl.insert().values(
                id=quiz_id,
                course_id=course_id,
                chapter_id=chapter_id,
                title=title,
                pass_threshold=pass_threshold,
                created_at=now_dt,
                updated_at=now_dt,
            )
        )

        for idx, q in enumerate(raw_questions):
            if not isinstance(q, dict):
                continue
            opts = [str(o).strip() for o in (q.get("options") or []) if str(o).strip()]
            q_text = str(q.get("question") or "").strip()
            if not q_text or len(opts) < 2:
                continue
            try:
                c_idx = int(q.get("correct_index", 0))
            except (ValueError, TypeError):
                continue
            if c_idx < 0 or c_idx >= len(opts):
                continue

            bind.execute(
                questions_tbl.insert().values(
                    id=f"qq-{uuid.uuid4().hex[:12]}",
                    quiz_id=quiz_id,
                    question_key=str(q.get("id") or f"q{idx + 1}")[:64],
                    order_index=idx,
                    question_text=q_text,
                    options_json=opts,
                    correct_index=c_idx,
                    explanation=str(q.get("explanation") or "").strip(),
                )
            )


def downgrade() -> None:
    if context.is_offline_mode():
        op.drop_index("ix_quiz_questions_quiz_id", table_name="quiz_questions")
        op.drop_table("quiz_questions")
        op.drop_index("ix_quizzes_course_id", table_name="quizzes")
        op.drop_table("quizzes")
        return

    bind = op.get_bind()
    inspector = sa.inspect(bind)
    existing_tables = set(inspector.get_table_names())
    if "quiz_questions" in existing_tables:
        op.drop_index("ix_quiz_questions_quiz_id", table_name="quiz_questions")
        op.drop_table("quiz_questions")
    if "quizzes" in existing_tables:
        op.drop_index("ix_quizzes_course_id", table_name="quizzes")
        op.drop_table("quizzes")
