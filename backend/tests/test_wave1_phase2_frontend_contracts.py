# -*- coding: utf-8 -*-
"""Wave 1 Phase 2 Item 8 static contract checks: F-01, F-02, F-05, SEO-03."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def test_f01_courses_catalog_keeps_filter_and_links_to_lectures_when_empty():
    src = (ROOT / "frontend/src/components/catalog/CourseCatalogView.tsx").read_text(encoding="utf-8")
    assert "c.content_kind === 'studio_course'" in src
    assert "uniqueCourses.length === 0" in src
    assert "localizeHref('/lectures')" in src


def test_f02_books_page_uses_server_redirect():
    src = (ROOT / "frontend/src/app/books/page.tsx").read_text(encoding="utf-8")
    assert "'use client'" not in src
    assert "redirect('/courses')" in src


def test_f05_course_and_article_pages_use_not_found_and_live_ssr():
    course_src = (ROOT / "frontend/src/app/courses/[id]/page.tsx").read_text(encoding="utf-8")
    assert "notFound()" in course_src
    assert "coursesDatabase['course-mantiq-mabadi']" not in course_src
    assert "force-dynamic" in course_src

    article_src = (ROOT / "frontend/src/app/articles/[slug]/page.tsx").read_text(encoding="utf-8")
    assert "public-articles" in article_src
    assert "force-dynamic" in article_src
    assert "notFound()" in article_src


def test_seo03_layout_keeps_persian_default_for_googlebot():
    layout_src = (ROOT / "frontend/src/app/layout.tsx").read_text(encoding="utf-8")
    assert "Intl.DateTimeFormat" not in layout_src
    assert "timeZone" not in layout_src
    assert "document.documentElement.lang='fa'" in layout_src
    assert "document.documentElement.dir='rtl'" in layout_src
