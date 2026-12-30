# -*- coding: utf-8 -*-
"""Wave 0 regression tests for strict Toman pricing parsing and DB SSOT."""
import pytest

from backend.app.core.pricing import PriceParseError, format_toman_price_fa, parse_toman_price
from backend.app.services.book_service import book_service
from backend.app.services.course_service import course_service


def test_parse_toman_price_persian_digits_units_and_rejects_unknown():
    assert parse_toman_price("۸۹۰,۰۰۰ تومان") == 890000
    assert parse_toman_price("۱۲۰٬۰۰۰ تومن") == 120000
    assert parse_toman_price("۳۲۰,۰۰۰") == 320000
    assert parse_toman_price("450000 IRT") == 450000
    assert parse_toman_price("رایگان") == 0
    assert parse_toman_price("رایگان (وقف عام علم)") == 0
    assert parse_toman_price("Free Access") == 0
    assert parse_toman_price(0) == 0
    assert parse_toman_price(250000) == 250000
    assert format_toman_price_fa(0) == "رایگان"
    assert format_toman_price_fa(20000) == "۲۰,۰۰۰ تومان"
    assert format_toman_price_fa(890000) == "۸۹۰,۰۰۰ تومان"

    for bad in ("توافقی", "نامشخص", "", "   ", None, "-500", -1, "100 ریال", "500 IRR", True, 12.5):
        with pytest.raises(PriceParseError):
            parse_toman_price(bad)


def test_admin_course_price_and_creation_persist_in_db_without_memory_state(client, admin_token, student_token):
    admin_headers = {"Authorization": f"Bearer {admin_token}"}
    student_headers = {"Authorization": f"Bearer {student_token}"}

    # Invalid price must return 422 rather than silently coercing to 0
    bad_res = client.post(
        "/api/v1/admin/courses/create",
        headers=admin_headers,
        json={"title": "دوره با قیمت نامعتبر", "price": "توافقی"},
    )
    assert bad_res.status_code == 422, bad_res.text

    # Create a new paid course persisted in DB
    create_res = client.post(
        "/api/v1/admin/courses/create",
        headers=admin_headers,
        json={"title": "دوره آزمایشی قیمت‌پایه", "price": "۴۵۰,۰۰۰ تومان", "course_type": "offline"},
    )
    assert create_res.status_code == 200, create_res.text
    created = create_res.json()["course"]
    new_cid = created["id"]
    assert created["price_tomans"] == 450000

    # Update existing course price in DB
    upd_res = client.put(
        "/api/v1/admin/courses/course-ishraq",
        headers=admin_headers,
        json={"price": "۸۹۰,۰۰۰ تومان"},
    )
    assert upd_res.status_code == 200, upd_res.text
    assert upd_res.json()["course"]["price_tomans"] == 890000

    saved_courses = list(course_service.courses)
    try:
        # Simulate Worker 2 / process restart with empty RAM catalog
        course_service.courses.clear()

        get_new = client.get(f"/api/v1/courses/{new_cid}")
        assert get_new.status_code == 200, get_new.text
        assert get_new.json()["price_tomans"] == 450000
        assert get_new.json()["price"] == "۴۵۰,۰۰۰ تومان"

        get_ish = client.get("/api/v1/courses/course-ishraq")
        assert get_ish.status_code == 200, get_ish.text
        assert get_ish.json()["price_tomans"] == 890000
        assert get_ish.json()["price"] == "۸۹۰,۰۰۰ تومان"

        # Direct free enrollment must be blocked with 402 PAYMENT_REQUIRED
        enr = client.post(f"/api/v1/courses/{new_cid}/enroll", headers=student_headers)
        assert enr.status_code == 402, enr.text

        # Tampered client price=0 must still charge exact DB price (890,000) for a student who doesn't own the course yet
        import uuid
        from backend.tests.auth_helpers import register_and_verify_student
        buyer_phone = f"0914{uuid.uuid4().int % 10000000:07d}"
        buyer_reg = register_and_verify_student(client, "خریدار آزمون قیمت", buyer_phone, "PriceTest#2026")
        assert buyer_reg.status_code == 200, buyer_reg.text
        buyer_headers = {"Authorization": f"Bearer {buyer_reg.json()['access_token']}"}
        ord_res = client.post(
            "/api/v1/orders/create",
            headers=buyer_headers,
            json={
                "items": [
                    {
                        "item_id": "course-ishraq",
                        "item_type": "course",
                        "title": "حکمت اشراق",
                        "price": 0,
                        "quantity": 1,
                    }
                ],
                "recipient_phone": buyer_phone,
            },
        )
        assert ord_res.status_code == 200, ord_res.text
        assert ord_res.json()["total_amount"] == 890000
    finally:
        course_service.courses[:] = saved_courses
        # Restore baseline free price for subsequent tests in the same session
        client.put(
            "/api/v1/admin/courses/course-ishraq",
            headers=admin_headers,
            json={"price": "رایگان"},
        )


def test_book_price_persists_in_db_and_rejects_substring_id_tampering(client, admin_token, student_token):
    admin_headers = {"Authorization": f"Bearer {admin_token}"}
    student_headers = {"Authorization": f"Bearer {student_token}"}

    upd = client.put(
        "/api/v1/admin/books/book-bidayat",
        headers=admin_headers,
        json={"price": "۲۲۰,۰۰۰ تومان", "physical_price": "۲۹۵,۰۰۰ تومان"},
    )
    assert upd.status_code == 200, upd.text
    assert upd.json()["book"]["price_tomans"] == 220000
    assert upd.json()["book"]["physical_price_tomans"] == 295000

    saved_books = list(book_service.books)
    try:
        book_service.books.clear()

        ord_ok = client.post(
            "/api/v1/orders/create",
            headers=student_headers,
            json={
                "items": [
                    {
                        "item_id": "book-bidayat",
                        "item_type": "book_print",
                        "title": "بدایه",
                        "price": 1,
                        "quantity": 1,
                    }
                ],
                "recipient_phone": "09123456789",
            },
        )
        assert ord_ok.status_code == 200, ord_ok.text
        assert ord_ok.json()["total_amount"] == 295000

        for spoofed in ("book", "book-ishraq-1-fake", "book-bidayat-evil"):
            ord_bad = client.post(
                "/api/v1/orders/create",
                headers=student_headers,
                json={
                    "items": [
                        {
                            "item_id": spoofed,
                            "item_type": "book",
                            "title": "تست",
                            "price": 1,
                            "quantity": 1,
                        }
                    ],
                    "recipient_phone": "09123456789",
                },
            )
            assert ord_bad.status_code == 404, f"Expected 404 for {spoofed}, got {ord_bad.status_code}: {ord_bad.text}"
    finally:
        book_service.books[:] = saved_books
        client.put(
            "/api/v1/admin/books/book-bidayat",
            headers=admin_headers,
            json={"price": "۱۲۰,۰۰۰", "physical_price": "۱۸۰,۰۰۰"},
        )
