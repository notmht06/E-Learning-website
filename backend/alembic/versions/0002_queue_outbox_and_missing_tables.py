"""Add queue/outbox lease columns and synchronize schema with models

Revision ID: 0002_queue_outbox_and_missing_tables
Revises: 0001_initial_schema
Create Date: 2026-12-06 03:52:00.000000

"""
from typing import Any, Optional, Sequence, Union
from alembic import context, op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision: str = "0002_queue_outbox_and_missing_tables"
down_revision: Union[str, None] = "0001_initial_schema"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def _get_inspector(bind: Any) -> Optional[sa.Inspector]:
    if context.is_offline_mode():
        return None
    try:
        return sa.inspect(bind)
    except Exception:
        return None


def _has_table(inspector: Optional[sa.Inspector], table_name: str, default: bool = False) -> bool:
    if inspector is None:
        return default
    return table_name in inspector.get_table_names()


def _has_column(inspector: Optional[sa.Inspector], table_name: str, column_name: str, default: bool = False) -> bool:
    if inspector is None:
        return default
    return any(col["name"] == column_name for col in inspector.get_columns(table_name))


def _has_index(inspector: Optional[sa.Inspector], table_name: str, index_name: str, default: bool = False) -> bool:
    if inspector is None:
        return default
    return any(idx["name"] == index_name for idx in inspector.get_indexes(table_name))


def upgrade() -> None:
    bind = op.get_bind()
    inspector = _get_inspector(bind)

    # Synchronize columns/indexes added to 0001 tables in models.py
    if _has_table(inspector, "users", default=True) and not _has_column(inspector, "users", "is_comment_banned", default=False):
        with op.batch_alter_table("users") as batch_op:
            batch_op.add_column(sa.Column("is_comment_banned", sa.Boolean(), nullable=True, server_default=sa.false()))

    if _has_table(inspector, "lessons", default=True) and not _has_index(inspector, "lessons", "ix_lessons_course_session", default=False):
        op.create_index("ix_lessons_course_session", "lessons", ["course_id", "session_number"])

    if _has_table(inspector, "enrollments", default=True) and not _has_index(inspector, "enrollments", "ix_enrollments_user_course", default=False):
        op.create_index("ix_enrollments_user_course", "enrollments", ["user_id", "course_id"])

    if _has_table(inspector, "user_favorites", default=True) and not _has_index(inspector, "user_favorites", "ix_user_favorites_user_course", default=False):
        op.create_index("ix_user_favorites_user_course", "user_favorites", ["user_id", "course_id"])

    # Create any tables added after 0001_initial_schema if not yet present
    if not _has_table(inspector, "books"):
        op.create_table(
            "books",
            sa.Column("id", sa.String(50), primary_key=True, index=True),
            sa.Column("title", sa.String(255), nullable=False, index=True),
            sa.Column("subtitle", sa.String(255), nullable=True),
            sa.Column("author", sa.String(255), nullable=True),
            sa.Column("publisher", sa.String(255), nullable=True),
            sa.Column("print_edition", sa.String(100), nullable=True),
            sa.Column("pages_count", sa.Integer(), nullable=True),
            sa.Column("isbn", sa.String(50), nullable=True),
            sa.Column("price", sa.String(50), nullable=True),
            sa.Column("physical_price", sa.String(50), nullable=True),
            sa.Column("stock", sa.Integer(), nullable=True),
            sa.Column("cover_image", sa.String(500), nullable=True),
            sa.Column("synopsis", sa.Text(), nullable=True),
            sa.Column("is_coming_soon", sa.Boolean(), nullable=True),
            sa.Column("created_at", sa.DateTime(), nullable=True),
        )

    if not _has_table(inspector, "lesson_progress"):
        op.create_table(
            "lesson_progress",
            sa.Column("id", sa.String(50), primary_key=True, index=True),
            sa.Column("user_id", sa.String(50), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True),
            sa.Column("course_id", sa.String(50), nullable=False, index=True),
            sa.Column("chapter_id", sa.Integer(), nullable=False),
            sa.Column("progress_percent", sa.Integer(), nullable=True),
            sa.Column("last_pos_sec", sa.Integer(), nullable=True),
            sa.Column("updated_at", sa.DateTime(), nullable=True),
            sa.UniqueConstraint("user_id", "course_id", "chapter_id", name="uq_user_course_chapter_progress"),
        )
        op.create_index("ix_lesson_progress_user_course", "lesson_progress", ["user_id", "course_id"])

    if not _has_table(inspector, "study_notes"):
        op.create_table(
            "study_notes",
            sa.Column("id", sa.String(50), primary_key=True, index=True),
            sa.Column("user_id", sa.String(50), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True),
            sa.Column("course_id", sa.String(50), nullable=False, index=True),
            sa.Column("chapter_id", sa.Integer(), nullable=True),
            sa.Column("title", sa.String(255), nullable=False),
            sa.Column("content", sa.Text(), nullable=False),
            sa.Column("timestamp_sec", sa.Integer(), nullable=True),
            sa.Column("created_at", sa.DateTime(), nullable=True, index=True),
        )

    if not _has_table(inspector, "qa_discussions"):
        op.create_table(
            "qa_discussions",
            sa.Column("id", sa.String(50), primary_key=True, index=True),
            sa.Column("course_id", sa.String(50), nullable=False, index=True),
            sa.Column("chapter_id", sa.Integer(), nullable=True),
            sa.Column("user_id", sa.String(50), nullable=True, index=True),
            sa.Column("user_name", sa.String(100), nullable=False),
            sa.Column("title", sa.String(255), nullable=False),
            sa.Column("question_text", sa.Text(), nullable=False),
            sa.Column("answer_text", sa.Text(), nullable=True),
            sa.Column("is_resolved", sa.Boolean(), nullable=True, index=True),
            sa.Column("created_at", sa.DateTime(), nullable=True, index=True),
        )

    if not _has_table(inspector, "coupons"):
        op.create_table(
            "coupons",
            sa.Column("code", sa.String(50), primary_key=True, index=True),
            sa.Column("discount_percent", sa.Integer(), nullable=False),
            sa.Column("max_uses", sa.Integer(), nullable=True),
            sa.Column("used_count", sa.Integer(), nullable=True),
            sa.Column("expires_at", sa.String(50), nullable=True),
            sa.Column("is_active", sa.Boolean(), nullable=True, index=True),
            sa.Column("created_at", sa.DateTime(), nullable=True),
        )

    if not _has_table(inspector, "certificates"):
        op.create_table(
            "certificates",
            sa.Column("id", sa.String(50), primary_key=True, index=True),
            sa.Column("user_id", sa.String(50), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True),
            sa.Column("course_id", sa.String(50), nullable=False, index=True),
            sa.Column("certificate_code", sa.String(60), unique=True, nullable=False, index=True),
            sa.Column("score", sa.String(50), nullable=True),
            sa.Column("issued_at", sa.DateTime(), nullable=True),
        )

    if not _has_table(inspector, "subscribers"):
        op.create_table(
            "subscribers",
            sa.Column("id", sa.String(50), primary_key=True, index=True),
            sa.Column("contact", sa.String(120), unique=True, nullable=False, index=True),
            sa.Column("created_at", sa.DateTime(), nullable=True),
        )

    if not _has_table(inspector, "payment_transactions"):
        op.create_table(
            "payment_transactions",
            sa.Column("authority", sa.String(100), primary_key=True, index=True),
            sa.Column("order_id", sa.String(50), nullable=False, index=True),
            sa.Column("user_id", sa.String(50), nullable=True, index=True),
            sa.Column("gateway", sa.String(50), nullable=True),
            sa.Column("amount", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("return_url", sa.String(500), nullable=False),
            sa.Column("status", sa.String(20), nullable=False, server_default="pending", index=True),
            sa.Column("reference_id", sa.String(100), nullable=True, index=True),
            sa.Column("tracking_code", sa.String(100), unique=True, nullable=True, index=True),
            sa.Column("card_mask", sa.String(50), nullable=True),
            sa.Column("created_at", sa.DateTime(), nullable=True),
            sa.Column("paid_at", sa.DateTime(), nullable=True),
        )

    if not _has_table(inspector, "site_configs"):
        op.create_table(
            "site_configs",
            sa.Column("key", sa.String(100), primary_key=True, index=True),
            sa.Column("value_json", sa.Text(), nullable=False),
            sa.Column("updated_at", sa.DateTime(), nullable=True),
        )

    if not _has_table(inspector, "articles"):
        op.create_table(
            "articles",
            sa.Column("id", sa.String(50), primary_key=True, index=True),
            sa.Column("slug", sa.String(100), unique=True, nullable=False, index=True),
            sa.Column("title_fa", sa.String(255), nullable=False),
            sa.Column("title_ar", sa.String(255), nullable=True),
            sa.Column("title_en", sa.String(255), nullable=True),
            sa.Column("category_fa", sa.String(100), nullable=True),
            sa.Column("category_ar", sa.String(100), nullable=True),
            sa.Column("category_en", sa.String(100), nullable=True),
            sa.Column("read_time_fa", sa.String(50), nullable=True),
            sa.Column("read_time_ar", sa.String(50), nullable=True),
            sa.Column("read_time_en", sa.String(50), nullable=True),
            sa.Column("publish_date_fa", sa.String(50), nullable=True),
            sa.Column("publish_date_ar", sa.String(50), nullable=True),
            sa.Column("publish_date_en", sa.String(50), nullable=True),
            sa.Column("abstract_fa", sa.Text(), nullable=True),
            sa.Column("abstract_ar", sa.Text(), nullable=True),
            sa.Column("abstract_en", sa.Text(), nullable=True),
            sa.Column("content_fa", sa.Text(), nullable=True),
            sa.Column("content_ar", sa.Text(), nullable=True),
            sa.Column("content_en", sa.Text(), nullable=True),
            sa.Column("pdf_url", sa.String(500), nullable=True),
            sa.Column("author", sa.String(255), nullable=True),
            sa.Column("created_at", sa.DateTime(), nullable=True),
        )

    if not _has_table(inspector, "course_reviews"):
        op.create_table(
            "course_reviews",
            sa.Column("id", sa.String(50), primary_key=True, index=True),
            sa.Column("course_id", sa.String(50), sa.ForeignKey("courses.id", ondelete="CASCADE"), nullable=False, index=True),
            sa.Column("user_id", sa.String(50), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True),
            sa.Column("rating", sa.Integer(), nullable=False),
            sa.Column("comment", sa.Text(), nullable=False),
            sa.Column("created_at", sa.DateTime(), nullable=True),
            sa.Column("updated_at", sa.DateTime(), nullable=True),
            sa.UniqueConstraint("user_id", "course_id", name="uq_user_course_review"),
        )
        op.create_index("ix_reviews_course_created", "course_reviews", ["course_id", "created_at"])

    if not _has_table(inspector, "student_notifications"):
        op.create_table(
            "student_notifications",
            sa.Column("id", sa.String(50), primary_key=True, index=True),
            sa.Column("user_id", sa.String(50), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=True, index=True),
            sa.Column("course_id", sa.String(50), nullable=True, index=True),
            sa.Column("title", sa.String(255), nullable=False),
            sa.Column("message", sa.Text(), nullable=False),
            sa.Column("channel", sa.String(30), nullable=True),
            sa.Column("scheduled_for", sa.String(120), nullable=True),
            sa.Column("is_read", sa.Boolean(), nullable=False, server_default=sa.false()),
            sa.Column("created_at", sa.DateTime(), nullable=True),
        )
        op.create_index("ix_notif_user_created", "student_notifications", ["user_id", "created_at"])

    if not _has_table(inspector, "quiz_submissions"):
        op.create_table(
            "quiz_submissions",
            sa.Column("id", sa.String(50), primary_key=True, index=True),
            sa.Column("user_id", sa.String(50), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True),
            sa.Column("course_id", sa.String(50), nullable=False, index=True),
            sa.Column("chapter_id", sa.Integer(), nullable=False),
            sa.Column("score_percent", sa.Integer(), nullable=False),
            sa.Column("passed", sa.Boolean(), nullable=False, server_default=sa.false()),
            sa.Column("answers_json", sa.JSON(), nullable=False),
            sa.Column("created_at", sa.DateTime(), nullable=True),
        )
        op.create_index("ix_quiz_user_course_chap", "quiz_submissions", ["user_id", "course_id", "chapter_id"])

    if not _has_table(inspector, "ai_chat_threads"):
        op.create_table(
            "ai_chat_threads",
            sa.Column("id", sa.String(50), primary_key=True, index=True),
            sa.Column("user_id", sa.String(50), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True),
            sa.Column("course_id", sa.String(50), nullable=True, index=True),
            sa.Column("title", sa.String(255), nullable=False),
            sa.Column("mode", sa.String(30), nullable=False, server_default="standard"),
            sa.Column("created_at", sa.DateTime(), nullable=True),
            sa.Column("updated_at", sa.DateTime(), nullable=True),
        )
        op.create_index("ix_ai_threads_user_updated", "ai_chat_threads", ["user_id", "updated_at"])

    if not _has_table(inspector, "ai_chat_messages"):
        op.create_table(
            "ai_chat_messages",
            sa.Column("id", sa.String(50), primary_key=True, index=True),
            sa.Column("thread_id", sa.String(50), sa.ForeignKey("ai_chat_threads.id", ondelete="CASCADE"), nullable=False, index=True),
            sa.Column("role", sa.String(20), nullable=False),
            sa.Column("content", sa.Text(), nullable=False),
            sa.Column("citations_json", sa.JSON(), nullable=True),
            sa.Column("followups_json", sa.JSON(), nullable=True),
            sa.Column("mode", sa.String(30), nullable=False, server_default="standard"),
            sa.Column("agent_trace_json", sa.JSON(), nullable=True),
            sa.Column("feedback", sa.String(10), nullable=True),
            sa.Column("created_at", sa.DateTime(), nullable=True),
        )
        op.create_index("ix_ai_messages_thread_created", "ai_chat_messages", ["thread_id", "created_at"])

    if not _has_table(inspector, "vector_documents"):
        op.create_table(
            "vector_documents",
            sa.Column("id", sa.String(100), primary_key=True, index=True),
            sa.Column("course_id", sa.String(50), nullable=True, index=True),
            sa.Column("title", sa.String(255), nullable=False),
            sa.Column("source", sa.String(255), nullable=False),
            sa.Column("page_or_session", sa.String(255), nullable=True),
            sa.Column("media_type", sa.String(20), nullable=False, server_default="text"),
            sa.Column("start_sec", sa.Integer(), nullable=True),
            sa.Column("end_sec", sa.Integer(), nullable=True),
            sa.Column("timestamp_label", sa.String(50), nullable=True),
            sa.Column("subject", sa.String(100), nullable=True, index=True),
            sa.Column("keywords_json", sa.JSON(), nullable=True),
            sa.Column("snippet", sa.Text(), nullable=False),
            sa.Column("followups_json", sa.JSON(), nullable=True),
            sa.Column("embedding_json", sa.JSON(), nullable=True),
            sa.Column("created_at", sa.DateTime(), nullable=True),
        )
        op.create_index("ix_vector_docs_course_subject", "vector_documents", ["course_id", "subject"])

    if not _has_table(inspector, "session_summaries"):
        op.create_table(
            "session_summaries",
            sa.Column("id", sa.String(120), primary_key=True, index=True),
            sa.Column("course_id", sa.String(50), nullable=False, index=True),
            sa.Column("chapter_id", sa.Integer(), nullable=False, index=True),
            sa.Column("chapter_title", sa.String(255), nullable=False),
            sa.Column("summary_fa", sa.Text(), nullable=False),
            sa.Column("subtitles_json", sa.JSON(), nullable=False),
            sa.Column("transcript_length", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("auto_indexed", sa.Boolean(), nullable=False, server_default=sa.true()),
            sa.Column("updated_at", sa.DateTime(), nullable=True),
        )

    # BackgroundJob: create if missing, otherwise add lease columns
    if not _has_table(inspector, "background_jobs"):
        op.create_table(
            "background_jobs",
            sa.Column("id", sa.String(100), primary_key=True, index=True),
            sa.Column("queue_name", sa.String(80), nullable=False, index=True),
            sa.Column("task_name", sa.String(120), nullable=False, index=True),
            sa.Column("idempotency_key", sa.String(200), unique=True, nullable=True, index=True),
            sa.Column("payload_json", sa.JSON(), nullable=False),
            sa.Column("status", sa.String(30), nullable=False, server_default="pending", index=True),
            sa.Column("attempts", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("max_retries", sa.Integer(), nullable=False, server_default="5"),
            sa.Column("last_error", sa.Text(), nullable=True),
            sa.Column("result_json", sa.JSON(), nullable=True),
            sa.Column("correlation_id", sa.String(100), nullable=True, index=True),
            sa.Column("locked_at", sa.DateTime(), nullable=True, index=True),
            sa.Column("lease_expires_at", sa.DateTime(), nullable=True, index=True),
            sa.Column("locked_by", sa.String(120), nullable=True),
            sa.Column("created_at", sa.DateTime(), nullable=True, index=True),
            sa.Column("started_at", sa.DateTime(), nullable=True),
            sa.Column("completed_at", sa.DateTime(), nullable=True),
            sa.Column("next_retry_at", sa.DateTime(), nullable=True),
        )
        op.create_index("ix_bg_jobs_queue_status", "background_jobs", ["queue_name", "status"])
        op.create_index("ix_bg_jobs_status_lease", "background_jobs", ["status", "lease_expires_at"])
    else:
        with op.batch_alter_table("background_jobs") as batch_op:
            if not _has_column(inspector, "background_jobs", "locked_at"):
                batch_op.add_column(sa.Column("locked_at", sa.DateTime(), nullable=True))
            if not _has_column(inspector, "background_jobs", "lease_expires_at"):
                batch_op.add_column(sa.Column("lease_expires_at", sa.DateTime(), nullable=True))
            if not _has_column(inspector, "background_jobs", "locked_by"):
                batch_op.add_column(sa.Column("locked_by", sa.String(120), nullable=True))
        if not _has_index(inspector, "background_jobs", "ix_bg_jobs_status_lease"):
            op.create_index("ix_bg_jobs_status_lease", "background_jobs", ["status", "lease_expires_at"])
        if not _has_index(inspector, "background_jobs", "ix_background_jobs_locked_at"):
            op.create_index("ix_background_jobs_locked_at", "background_jobs", ["locked_at"])
        if not _has_index(inspector, "background_jobs", "ix_background_jobs_lease_expires_at"):
            op.create_index("ix_background_jobs_lease_expires_at", "background_jobs", ["lease_expires_at"])

    # OutboxEvent: create if missing, otherwise add lease/attempt columns
    if not _has_table(inspector, "outbox_events"):
        op.create_table(
            "outbox_events",
            sa.Column("id", sa.String(100), primary_key=True, index=True),
            sa.Column("event_type", sa.String(100), nullable=False, index=True),
            sa.Column("aggregate_type", sa.String(80), nullable=False, index=True),
            sa.Column("aggregate_id", sa.String(100), nullable=False, index=True),
            sa.Column("idempotency_key", sa.String(200), unique=True, nullable=False, index=True),
            sa.Column("payload_json", sa.JSON(), nullable=False),
            sa.Column("status", sa.String(30), nullable=False, server_default="pending", index=True),
            sa.Column("attempts", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("last_error", sa.Text(), nullable=True),
            sa.Column("locked_at", sa.DateTime(), nullable=True, index=True),
            sa.Column("lease_expires_at", sa.DateTime(), nullable=True, index=True),
            sa.Column("last_attempt_at", sa.DateTime(), nullable=True),
            sa.Column("created_at", sa.DateTime(), nullable=True, index=True),
            sa.Column("published_at", sa.DateTime(), nullable=True),
        )
        op.create_index("ix_outbox_status_created", "outbox_events", ["status", "created_at"])
        op.create_index("ix_outbox_status_lease", "outbox_events", ["status", "lease_expires_at"])
    else:
        with op.batch_alter_table("outbox_events") as batch_op:
            if not _has_column(inspector, "outbox_events", "locked_at"):
                batch_op.add_column(sa.Column("locked_at", sa.DateTime(), nullable=True))
            if not _has_column(inspector, "outbox_events", "lease_expires_at"):
                batch_op.add_column(sa.Column("lease_expires_at", sa.DateTime(), nullable=True))
            if not _has_column(inspector, "outbox_events", "last_attempt_at"):
                batch_op.add_column(sa.Column("last_attempt_at", sa.DateTime(), nullable=True))
        if not _has_index(inspector, "outbox_events", "ix_outbox_status_lease"):
            op.create_index("ix_outbox_status_lease", "outbox_events", ["status", "lease_expires_at"])
        if not _has_index(inspector, "outbox_events", "ix_outbox_events_locked_at"):
            op.create_index("ix_outbox_events_locked_at", "outbox_events", ["locked_at"])
        if not _has_index(inspector, "outbox_events", "ix_outbox_events_lease_expires_at"):
            op.create_index("ix_outbox_events_lease_expires_at", "outbox_events", ["lease_expires_at"])


def downgrade() -> None:
    bind = op.get_bind()
    inspector = _get_inspector(bind)

    # Drop tables introduced in 0002 in reverse FK dependency order
    tables_to_drop = (
        "outbox_events",
        "session_summaries",
        "background_jobs",
        "vector_documents",
        "ai_chat_messages",
        "ai_chat_threads",
        "quiz_submissions",
        "student_notifications",
        "course_reviews",
        "articles",
        "site_configs",
        "payment_transactions",
        "subscribers",
        "certificates",
        "coupons",
        "qa_discussions",
        "study_notes",
        "lesson_progress",
        "books",
    )
    for tbl in tables_to_drop:
        if _has_table(inspector, tbl, default=True):
            op.drop_table(tbl)

    if _has_table(inspector, "user_favorites", default=True) and _has_index(inspector, "user_favorites", "ix_user_favorites_user_course", default=True):
        op.drop_index("ix_user_favorites_user_course", table_name="user_favorites")
    if _has_table(inspector, "enrollments", default=True) and _has_index(inspector, "enrollments", "ix_enrollments_user_course", default=True):
        op.drop_index("ix_enrollments_user_course", table_name="enrollments")
    if _has_table(inspector, "lessons", default=True) and _has_index(inspector, "lessons", "ix_lessons_course_session", default=True):
        op.drop_index("ix_lessons_course_session", table_name="lessons")
    if _has_table(inspector, "users", default=True) and _has_column(inspector, "users", "is_comment_banned", default=True):
        with op.batch_alter_table("users") as batch_op:
            batch_op.drop_column("is_comment_banned")
