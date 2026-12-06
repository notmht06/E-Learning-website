"""Add queue/outbox lease columns and synchronize schema with models

Revision ID: 0002_queue_outbox_and_missing_tables
Revises: 0001_initial_schema
Create Date: 2026-12-06 03:52:00.000000

"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision: str = "0002_queue_outbox_and_missing_tables"
down_revision: Union[str, None] = "0001_initial_schema"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def _has_table(inspector: sa.Inspector, table_name: str) -> bool:
    return table_name in inspector.get_table_names()


def _has_column(inspector: sa.Inspector, table_name: str, column_name: str) -> bool:
    return any(col["name"] == column_name for col in inspector.get_columns(table_name))


def _has_index(inspector: sa.Inspector, table_name: str, index_name: str) -> bool:
    return any(idx["name"] == index_name for idx in inspector.get_indexes(table_name))


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)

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
            sa.Column("is_active", sa.Boolean(), nullable=True, index=True),
            sa.Column("created_at", sa.DateTime(), nullable=True),
        )

    if not _has_table(inspector, "certificates"):
        op.create_table(
            "certificates",
            sa.Column("id", sa.String(50), primary_key=True, index=True),
            sa.Column("user_id", sa.String(50), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True),
            sa.Column("course_id", sa.String(50), nullable=False, index=True),
            sa.Column("course_title", sa.String(255), nullable=False),
            sa.Column("student_name", sa.String(150), nullable=False),
            sa.Column("score", sa.String(50), nullable=True),
            sa.Column("issued_at", sa.DateTime(), nullable=True),
            sa.UniqueConstraint("user_id", "course_id", name="uq_user_course_certificate"),
        )

    if not _has_table(inspector, "subscribers"):
        op.create_table(
            "subscribers",
            sa.Column("id", sa.String(50), primary_key=True, index=True),
            sa.Column("contact", sa.String(120), unique=True, nullable=False, index=True),
            sa.Column("contact_type", sa.String(20), nullable=True),
            sa.Column("subscribed_at", sa.DateTime(), nullable=True),
        )

    if not _has_table(inspector, "payment_transactions"):
        op.create_table(
            "payment_transactions",
            sa.Column("authority", sa.String(100), primary_key=True, index=True),
            sa.Column("order_id", sa.String(50), nullable=False, index=True),
            sa.Column("user_id", sa.String(50), nullable=True, index=True),
            sa.Column("gateway", sa.String(30), nullable=True),
            sa.Column("amount", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("status", sa.String(30), nullable=True, index=True),
            sa.Column("ref_id", sa.String(100), nullable=True),
            sa.Column("created_at", sa.DateTime(), nullable=True),
            sa.Column("verified_at", sa.DateTime(), nullable=True),
        )

    if not _has_table(inspector, "site_configs"):
        op.create_table(
            "site_configs",
            sa.Column("key", sa.String(50), primary_key=True, index=True),
            sa.Column("value_json", sa.JSON(), nullable=False),
            sa.Column("updated_at", sa.DateTime(), nullable=True),
        )

    if not _has_table(inspector, "articles"):
        op.create_table(
            "articles",
            sa.Column("id", sa.String(50), primary_key=True, index=True),
            sa.Column("slug", sa.String(255), unique=True, nullable=False, index=True),
            sa.Column("title", sa.String(255), nullable=False, index=True),
            sa.Column("subtitle", sa.String(500), nullable=True),
            sa.Column("category", sa.String(100), nullable=False, index=True),
            sa.Column("author_name", sa.String(255), nullable=True),
            sa.Column("author_title", sa.String(255), nullable=True),
            sa.Column("published_date_fa", sa.String(50), nullable=True),
            sa.Column("read_time_minutes", sa.Integer(), nullable=True),
            sa.Column("cover_image", sa.String(500), nullable=True),
            sa.Column("abstract", sa.Text(), nullable=True),
            sa.Column("content_html", sa.Text(), nullable=True),
            sa.Column("tags_json", sa.JSON(), nullable=True),
            sa.Column("is_published", sa.Boolean(), nullable=True, index=True),
            sa.Column("views_count", sa.Integer(), nullable=True),
            sa.Column("created_at", sa.DateTime(), nullable=True, index=True),
            sa.Column("updated_at", sa.DateTime(), nullable=True),
        )

    if not _has_table(inspector, "course_reviews"):
        op.create_table(
            "course_reviews",
            sa.Column("id", sa.String(50), primary_key=True, index=True),
            sa.Column("course_id", sa.String(50), nullable=False, index=True),
            sa.Column("user_id", sa.String(50), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True),
            sa.Column("user_name", sa.String(120), nullable=False),
            sa.Column("rating", sa.Integer(), nullable=False),
            sa.Column("comment", sa.Text(), nullable=False),
            sa.Column("is_approved", sa.Boolean(), nullable=True, index=True),
            sa.Column("created_at", sa.DateTime(), nullable=True, index=True),
            sa.UniqueConstraint("user_id", "course_id", name="uq_user_course_review"),
        )

    if not _has_table(inspector, "student_notifications"):
        op.create_table(
            "student_notifications",
            sa.Column("id", sa.String(50), primary_key=True, index=True),
            sa.Column("user_id", sa.String(50), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True),
            sa.Column("title", sa.String(255), nullable=False),
            sa.Column("body", sa.Text(), nullable=False),
            sa.Column("category", sa.String(30), nullable=True),
            sa.Column("link_url", sa.String(500), nullable=True),
            sa.Column("is_read", sa.Boolean(), nullable=True, index=True),
            sa.Column("created_at", sa.DateTime(), nullable=True, index=True),
        )

    if not _has_table(inspector, "quiz_submissions"):
        op.create_table(
            "quiz_submissions",
            sa.Column("id", sa.String(50), primary_key=True, index=True),
            sa.Column("user_id", sa.String(50), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True),
            sa.Column("course_id", sa.String(50), nullable=False, index=True),
            sa.Column("score_percent", sa.Integer(), nullable=False),
            sa.Column("correct_count", sa.Integer(), nullable=False),
            sa.Column("total_questions", sa.Integer(), nullable=False),
            sa.Column("passed", sa.Boolean(), nullable=True),
            sa.Column("created_at", sa.DateTime(), nullable=True),
        )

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
            sa.Column("auto_indexed", sa.Boolean(), nullable=False, server_default="1"),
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
    inspector = sa.inspect(bind)

    if _has_table(inspector, "outbox_events"):
        for idx_name in (
            "ix_outbox_status_lease",
            "ix_outbox_events_locked_at",
            "ix_outbox_events_lease_expires_at",
        ):
            if _has_index(inspector, "outbox_events", idx_name):
                op.drop_index(idx_name, table_name="outbox_events")
        with op.batch_alter_table("outbox_events") as batch_op:
            for col in ("last_attempt_at", "lease_expires_at", "locked_at"):
                if _has_column(inspector, "outbox_events", col):
                    batch_op.drop_column(col)

    if _has_table(inspector, "background_jobs"):
        for idx_name in (
            "ix_bg_jobs_status_lease",
            "ix_background_jobs_locked_at",
            "ix_background_jobs_lease_expires_at",
        ):
            if _has_index(inspector, "background_jobs", idx_name):
                op.drop_index(idx_name, table_name="background_jobs")
        with op.batch_alter_table("background_jobs") as batch_op:
            for col in ("locked_by", "lease_expires_at", "locked_at"):
                if _has_column(inspector, "background_jobs", col):
                    batch_op.drop_column(col)
