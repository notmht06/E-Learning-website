"""Persist course and book pricing and catalog metadata in database

Revision ID: 0003_course_book_pricing_meta
Revises: 0002_queue_outbox_schema
Create Date: 2026-12-27 00:08:00.000000

"""
import json
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple, Union

from alembic import context, op
import sqlalchemy as sa

from backend.app.core.pricing import PriceParseError, parse_toman_price

# revision identifiers, used by Alembic.
revision: str = "0003_course_book_pricing_meta"
down_revision: Union[str, None] = "0002_queue_outbox_schema"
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


def _has_column(
    inspector: Optional[sa.Inspector],
    table_name: str,
    column_name: str,
    default: bool = False,
) -> bool:
    if inspector is None:
        return default
    if not _has_table(inspector, table_name, default=default):
        return default
    return any(col["name"] == column_name for col in inspector.get_columns(table_name))


def _add_column_if_missing(
    inspector: Optional[sa.Inspector],
    table_name: str,
    column: sa.Column,
) -> None:
    if not _has_column(inspector, table_name, column.name, default=False):
        op.add_column(table_name, column)


def _load_seed_course_metadata() -> Dict[str, Dict[str, Any]]:
    """Collects price & metadata definitions from baseline seed sources without mutating DB."""
    merged: Dict[str, Dict[str, Any]] = {}

    # 1. Baseline course_service catalog
    try:
        from backend.app.services.course_service import course_service

        for c in course_service.courses:
            cid = str(c.get("id") or "").strip()
            if not cid:
                continue
            merged[cid] = {
                "price_raw": c.get("price"),
                "original_price_raw": c.get("original_price"),
                "discount_percent": int(c.get("discount_percent") or 0),
                "badge": c.get("badge"),
                "media_type": c.get("media_type") or "hybrid",
                "content_kind": c.get("content_kind") or "lecture_session",
                "tags": c.get("tags") or [],
            }
    except Exception:
        # Keep migration resilient if catalog import fails; JSON seed below is authoritative.
        pass

    # 2. Comprehensive seed_courses_data.json
    seed_json_path = Path(__file__).resolve().parents[2] / "app" / "models" / "seed_courses_data.json"
    if seed_json_path.exists():
        raw_json = json.loads(seed_json_path.read_text(encoding="utf-8"))
        for cid, cdata in raw_json.items():
            if not isinstance(cdata, dict):
                continue
            existing = dict(merged.get(cid, {}))
            price_val = cdata.get("price_fa")
            if price_val is None:
                price_val = cdata.get("price")
            if price_val is None:
                price_val = cdata.get("price_en")
            if price_val is None:
                price_val = existing.get("price_raw")

            orig_val = cdata.get("original_price_fa")
            if orig_val is None:
                orig_val = cdata.get("original_price")
            if orig_val is None:
                orig_val = existing.get("original_price_raw", "۰")

            merged[cid] = {
                "price_raw": price_val,
                "original_price_raw": orig_val,
                "discount_percent": int(cdata.get("discount_percent") or existing.get("discount_percent") or 0),
                "badge": cdata.get("badge_fa") or cdata.get("badge") or existing.get("badge"),
                "media_type": cdata.get("media_type") or existing.get("media_type") or "hybrid",
                "content_kind": cdata.get("content_kind") or existing.get("content_kind") or "lecture_session",
                "tags": cdata.get("tags") or existing.get("tags") or [],
            }

    return merged


def upgrade() -> None:
    bind = op.get_bind()
    inspector = _get_inspector(bind)

    # 1. Schema additions on courses
    _add_column_if_missing(
        inspector,
        "courses",
        sa.Column("price_tomans", sa.Integer(), nullable=False, server_default="0"),
    )
    _add_column_if_missing(
        inspector,
        "courses",
        sa.Column("original_price_tomans", sa.Integer(), nullable=False, server_default="0"),
    )
    _add_column_if_missing(
        inspector,
        "courses",
        sa.Column("discount_percent", sa.Integer(), nullable=False, server_default="0"),
    )
    _add_column_if_missing(
        inspector,
        "courses",
        sa.Column("badge", sa.String(120), nullable=True),
    )
    _add_column_if_missing(
        inspector,
        "courses",
        sa.Column("media_type", sa.String(20), nullable=False, server_default="hybrid"),
    )
    _add_column_if_missing(
        inspector,
        "courses",
        sa.Column("content_kind", sa.String(30), nullable=False, server_default="lecture_session"),
    )
    _add_column_if_missing(
        inspector,
        "courses",
        sa.Column("tags_json", sa.JSON(), nullable=True),
    )

    # 2. Schema additions on books
    _add_column_if_missing(
        inspector,
        "books",
        sa.Column("price_tomans", sa.Integer(), nullable=False, server_default="0"),
    )
    _add_column_if_missing(
        inspector,
        "books",
        sa.Column("physical_price_tomans", sa.Integer(), nullable=False, server_default="0"),
    )

    # 3. Data migration (strict parsing: never coerce unknown price to 0)
    if context.is_offline_mode():
        return

    invalid_prices: List[Tuple[str, str, str, Any]] = []
    seed_courses = _load_seed_course_metadata()

    # Validate all seed course prices upfront before updating existing DB rows
    parsed_seed_courses: Dict[str, Dict[str, Any]] = {}
    for cid, meta in seed_courses.items():
        try:
            price_tomans = parse_toman_price(meta.get("price_raw"))
        except PriceParseError:
            invalid_prices.append(("seed_courses", cid, "price", meta.get("price_raw")))
            continue
        try:
            orig_tomans = parse_toman_price(meta.get("original_price_raw", "۰"))
        except PriceParseError:
            invalid_prices.append(("seed_courses", cid, "original_price", meta.get("original_price_raw")))
            continue
        parsed_seed_courses[cid] = {
            "price_tomans": price_tomans,
            "original_price_tomans": orig_tomans,
            "discount_percent": int(meta.get("discount_percent") or 0),
            "badge": meta.get("badge"),
            "media_type": meta.get("media_type") or "hybrid",
            "content_kind": meta.get("content_kind") or "lecture_session",
            "tags_json": meta.get("tags") or [],
        }

    # Parse existing books in DB
    parsed_books: List[Tuple[str, int, int]] = []
    if _has_table(inspector, "books", default=True):
        book_rows = bind.execute(sa.text("SELECT id, price, physical_price FROM books")).fetchall()
        for b_id, raw_price, raw_phys in book_rows:
            p_ok = True
            p_val = 0
            ph_val = 0
            try:
                p_val = parse_toman_price(raw_price)
            except PriceParseError:
                invalid_prices.append(("books", str(b_id), "price", raw_price))
                p_ok = False
            try:
                ph_val = parse_toman_price(raw_phys)
            except PriceParseError:
                invalid_prices.append(("books", str(b_id), "physical_price", raw_phys))
                p_ok = False
            if p_ok:
                parsed_books.append((str(b_id), p_val, ph_val))

    if invalid_prices:
        details = "; ".join(
            f"{tbl}:{rid}.{col}={val!r}" for tbl, rid, col, val in invalid_prices
        )
        raise RuntimeError(
            f"Migration 0003 aborted: unparseable/unknown prices detected ({len(invalid_prices)}): {details}"
        )

    # Apply course metadata & prices to matching existing rows
    if _has_table(inspector, "courses", default=True):
        existing_course_ids = {
            str(r[0]) for r in bind.execute(sa.text("SELECT id FROM courses")).fetchall()
        }
        courses_table = sa.table(
            "courses",
            sa.column("id", sa.String),
            sa.column("price_tomans", sa.Integer),
            sa.column("original_price_tomans", sa.Integer),
            sa.column("discount_percent", sa.Integer),
            sa.column("badge", sa.String),
            sa.column("media_type", sa.String),
            sa.column("content_kind", sa.String),
            sa.column("tags_json", sa.JSON),
        )
        for cid, vals in parsed_seed_courses.items():
            if cid in existing_course_ids:
                bind.execute(
                    courses_table.update()
                    .where(courses_table.c.id == cid)
                    .values(**vals)
                )

    # Apply parsed prices to existing books
    if parsed_books:
        books_table = sa.table(
            "books",
            sa.column("id", sa.String),
            sa.column("price_tomans", sa.Integer),
            sa.column("physical_price_tomans", sa.Integer),
        )
        for b_id, p_val, ph_val in parsed_books:
            bind.execute(
                books_table.update()
                .where(books_table.c.id == b_id)
                .values(price_tomans=p_val, physical_price_tomans=ph_val)
            )


def downgrade() -> None:
    bind = op.get_bind()
    is_sqlite = bind.dialect.name == "sqlite"

    if is_sqlite:
        with op.batch_alter_table("books") as batch_op:
            batch_op.drop_column("physical_price_tomans")
            batch_op.drop_column("price_tomans")
        with op.batch_alter_table("courses") as batch_op:
            batch_op.drop_column("tags_json")
            batch_op.drop_column("content_kind")
            batch_op.drop_column("media_type")
            batch_op.drop_column("badge")
            batch_op.drop_column("discount_percent")
            batch_op.drop_column("original_price_tomans")
            batch_op.drop_column("price_tomans")
    else:
        op.drop_column("books", "physical_price_tomans")
        op.drop_column("books", "price_tomans")
        op.drop_column("courses", "tags_json")
        op.drop_column("courses", "content_kind")
        op.drop_column("courses", "media_type")
        op.drop_column("courses", "badge")
        op.drop_column("courses", "discount_percent")
        op.drop_column("courses", "original_price_tomans")
        op.drop_column("courses", "price_tomans")
