# -*- coding: utf-8 -*-
"""
Tests for Persistent AI Chat History Threads, Hybrid Vector DB, and LangGraph /boost & /browser capabilities.
"""
import json
import pytest
from sqlalchemy import select
from backend.app.core.config import settings
from backend.app.models.models import AIChatThread, AIChatMessage, VectorDocument
from backend.app.models.database import async_session
from backend.app.services.rag_engine import rag_engine


@pytest.fixture(autouse=True)
def _enable_ai_for_ai_module(monkeypatch):
    monkeypatch.setattr(settings, "AI_FEATURES_ENABLED", True)


def test_ai_threads_require_authentication(client):
    assert client.get("/api/v1/ai/threads").status_code == 401
    assert client.post("/api/v1/ai/threads", json={"title": "تست"}).status_code == 401
    assert client.get("/api/v1/ai/threads/thr-nonexistent").status_code == 401
    assert client.patch("/api/v1/ai/threads/thr-nonexistent", json={"title": "جدید"}).status_code == 401
    assert client.delete("/api/v1/ai/threads/thr-nonexistent").status_code == 401
    assert client.post("/api/v1/ai/messages/msg-nonexistent/feedback", json={"feedback": "up"}).status_code == 401


def test_ai_chat_thread_persistence_and_crud(client, student_token, admin_token):
    headers = {"Authorization": f"Bearer {student_token}"}
    admin_headers = {"Authorization": f"Bearer {admin_token}"}

    # 1. First chat without thread_id auto-creates a persistent thread
    r1 = client.post(
        "/api/v1/ai/chat",
        headers=headers,
        json={"message": "اصالت وجود در اسفار اربعه چیست؟"},
    )
    assert r1.status_code == 200
    d1 = r1.json()
    assert d1["thread_id"] is not None
    assert d1["message_id"] is not None
    thread_id = d1["thread_id"]
    msg_id = d1["message_id"]

    # 2. Follow-up message in same thread
    r2 = client.post(
        "/api/v1/ai/chat",
        headers=headers,
        json={"message": "براهین آن را توضیح دهید", "thread_id": thread_id, "boost": True},
    )
    assert r2.status_code == 200
    d2 = r2.json()
    assert d2["thread_id"] == thread_id
    assert d2["mode"] == "boost"
    assert len(d2["agent_trace"]) >= 4

    # 3. List threads
    r_list = client.get("/api/v1/ai/threads", headers=headers)
    assert r_list.status_code == 200
    threads = r_list.json()["threads"]
    assert any(t["id"] == thread_id and t["message_count"] == 4 for t in threads)

    # 4. Get thread detail
    r_get = client.get(f"/api/v1/ai/threads/{thread_id}", headers=headers)
    assert r_get.status_code == 200
    detail = r_get.json()
    assert len(detail["messages"]) == 4
    assert detail["messages"][0]["role"] == "user"
    assert detail["messages"][1]["role"] == "assistant"

    # 5. Rename thread
    r_rename = client.patch(
        f"/api/v1/ai/threads/{thread_id}",
        headers=headers,
        json={"title": "مبحث اصالت وجود"},
    )
    assert r_rename.status_code == 200
    assert r_rename.json()["title"] == "مبحث اصالت وجود"

    # 6. Feedback on assistant message
    r_fb = client.post(
        f"/api/v1/ai/messages/{msg_id}/feedback",
        headers=headers,
        json={"feedback": "up"},
    )
    assert r_fb.status_code == 200
    assert r_fb.json()["feedback"] == "up"

    r_bad_fb = client.post(
        f"/api/v1/ai/messages/{msg_id}/feedback",
        headers=headers,
        json={"feedback": "invalid"},
    )
    assert r_bad_fb.status_code == 400

    # 7. Ownership check: student cannot access admin's thread
    r_adm_thr = client.post("/api/v1/ai/threads", headers=admin_headers, json={"title": "رشته مدیر"})
    assert r_adm_thr.status_code == 200
    adm_thr_id = r_adm_thr.json()["id"]
    assert client.get(f"/api/v1/ai/threads/{adm_thr_id}", headers=headers).status_code == 403
    assert client.delete(f"/api/v1/ai/threads/{adm_thr_id}", headers=headers).status_code == 403

    # 8. Delete own thread
    r_del = client.delete(f"/api/v1/ai/threads/{thread_id}", headers=headers)
    assert r_del.status_code == 200
    assert client.get(f"/api/v1/ai/threads/{thread_id}", headers=headers).status_code == 404


def test_langgraph_slash_boost_and_browser_modes(client, admin_token):
    headers = {"Authorization": f"Bearer {admin_token}"}

    # /boost via slash command
    r_boost = client.post(
        "/api/v1/ai/chat",
        headers=headers,
        json={"message": "/boost نظام انوار در حکمت اشراق چیست؟"},
    )
    assert r_boost.status_code == 200
    d_boost = r_boost.json()
    assert d_boost["mode"] == "boost"
    assert any(step["node"] == "philosophical_query_rewriter" and "/boost" in step["detail"] for step in d_boost["agent_trace"])
    assert "شواهد تکمیلی (/boost)" in d_boost["reply"] or len(d_boost["citations"]) >= 1

    # /browser via slash command
    r_browser = client.post(
        "/api/v1/ai/chat",
        headers=headers,
        json={"message": "/browser اصالت وجود در حکمت متعالیه"},
    )
    assert r_browser.status_code == 200
    d_browser = r_browser.json()
    assert d_browser["mode"] == "browser"
    assert any(step["node"] == "web_browser_search" for step in d_browser["agent_trace"])
    assert any(c.get("media_type") == "web" and c.get("url") for c in d_browser["citations"])

    # Combined boost + browser flags
    r_both = client.post(
        "/api/v1/ai/chat",
        headers=headers,
        json={"message": "حرکت جوهری", "boost": True, "browser": True},
    )
    assert r_both.status_code == 200
    assert r_both.json()["mode"] == "boost+browser"

    # /browser on non-corpus topic should still return grounded web results & followups
    r_non_corpus = client.post(
        "/api/v1/ai/chat",
        headers=headers,
        json={"message": "/browser کانت و نقد عقل محض"},
    )
    assert r_non_corpus.status_code == 200
    d_nc = r_non_corpus.json()
    assert d_nc["mode"] == "browser"
    assert any(c.get("media_type") == "web" and c.get("url") for c in d_nc["citations"])
    assert len(d_nc["suggested_followups"]) >= 1


def test_stream_chat_persists_thread_and_returns_trace(client, admin_token):
    headers = {"Authorization": f"Bearer {admin_token}"}
    r = client.post(
        "/api/v1/ai/chat/stream",
        headers=headers,
        json={"message": "/boost تشکیک وجود چیست؟"},
    )
    assert r.status_code == 200
    events = []
    for line in r.text.splitlines():
        if line.startswith("data: "):
            events.append(json.loads(line[6:]))
    done_events = [e for e in events if e.get("done") is True]
    assert len(done_events) == 1
    term = done_events[0]
    assert term["mode"] == "boost"
    assert term["thread_id"] is not None
    assert term["message_id"] is not None
    assert len(term["agent_trace"]) >= 4

    # Verify persisted in thread endpoint
    r_thr = client.get(f"/api/v1/ai/threads/{term['thread_id']}", headers=headers)
    assert r_thr.status_code == 200
    assert len(r_thr.json()["messages"]) == 2


def test_vector_db_search_and_sync(client, admin_token):
    headers = {"Authorization": f"Bearer {admin_token}"}
    # Trigger sync via chat
    r = client.post("/api/v1/ai/chat", headers=headers, json={"message": "اصالت وجود"})
    assert r.status_code == 200

    # Verify VectorDocument rows exist in DB & dense vector search returns vector_score
    import asyncio
    async def _check():
        async with async_session() as db:
            res = await db.execute(select(VectorDocument))
            docs = res.scalars().all()
            assert len(docs) >= 10
            assert docs[0].embedding_json is not None
            assert len(docs[0].embedding_json) == 128

    asyncio.run(_check())
    results = rag_engine.search("اصالت وجود", boost=True)
    assert len(results) > 0
    assert "vector_score" in results[0]

    # Admin reindex preserves DB-synced vectors
    r_re = client.post("/api/v1/ai/reindex", headers=headers)
    assert r_re.status_code == 200
    assert r_re.json()["total_chunks"] >= 10


def test_langgraph_multiturn_history_carryover(client, admin_token):
    headers = {"Authorization": f"Bearer {admin_token}"}
    r1 = client.post(
        "/api/v1/ai/chat",
        headers=headers,
        json={
            "message": "اصالت وجود در اسفار اربعه چیست؟",
            "course_id": "course-asfar",
        },
    )
    assert r1.status_code == 200
    thread_id = r1.json()["thread_id"]

    # Anaphoric follow-up that relies on thread history to resolve topic
    r2 = client.post(
        "/api/v1/ai/chat",
        headers=headers,
        json={
            "message": "براهین آن را توضیح دهید",
            "thread_id": thread_id,
            "course_id": "course-asfar",
        },
    )
    assert r2.status_code == 200
    d2 = r2.json()
    assert any(
        step["node"] == "philosophical_query_rewriter" and "زمینه گفتگو" in step["detail"]
        for step in d2["agent_trace"]
    )
    assert len(d2["citations"]) >= 1
