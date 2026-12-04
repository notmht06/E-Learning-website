# -*- coding: utf-8 -*-
"""
LLM Observability Hook (Langfuse & LangSmith).
Records latency, token estimates, LangGraph trace nodes, and citation grounding
without blocking user responses or failing when external keys are absent.
"""
import asyncio
import logging
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional
import httpx

from backend.app.core.config import settings

logger = logging.getLogger("platform.ai.observability")


def _estimate_tokens(text: str) -> int:
    return max(1, len((text or "").split()))


async def _post_langfuse_trace(payload: Dict[str, Any]) -> None:
    if not (settings.LANGFUSE_PUBLIC_KEY and settings.LANGFUSE_SECRET_KEY):
        return
    if settings.TESTING:
        return
    url = f"{settings.LANGFUSE_HOST.rstrip('/')}/api/public/ingestion"
    now_iso = datetime.now(timezone.utc).isoformat()
    trace_id = payload.get("trace_id") or uuid.uuid4().hex
    body = {
        "batch": [
            {
                "id": uuid.uuid4().hex,
                "type": "trace-create",
                "timestamp": now_iso,
                "body": {
                    "id": trace_id,
                    "name": "scholar_langgraph_tutor",
                    "userId": payload.get("user_id"),
                    "sessionId": payload.get("thread_id"),
                    "input": payload.get("query"),
                    "output": payload.get("reply_preview"),
                    "metadata": {
                        "course_id": payload.get("course_id"),
                        "provider": payload.get("provider"),
                        "model": payload.get("model"),
                        "latency_ms": payload.get("latency_ms"),
                        "citations_count": payload.get("citations_count"),
                        "agent_trace": payload.get("agent_trace"),
                    },
                },
            }
        ]
    }
    try:
        async with httpx.AsyncClient(timeout=3.0) as client_http:
            await client_http.post(
                url,
                json=body,
                auth=(settings.LANGFUSE_PUBLIC_KEY, settings.LANGFUSE_SECRET_KEY),
            )
    except Exception as exc:
        logger.debug("Langfuse ingestion skipped/failed: %s", exc)


async def _post_langsmith_run(payload: Dict[str, Any]) -> None:
    if not settings.LANGSMITH_API_KEY:
        return
    if settings.TESTING:
        return
    now_iso = datetime.now(timezone.utc).isoformat()
    body = {
        "id": payload.get("trace_id") or str(uuid.uuid4()),
        "name": "scholar_langgraph_tutor",
        "run_type": "chain",
        "start_time": payload.get("start_time") or now_iso,
        "end_time": now_iso,
        "session_name": settings.LANGSMITH_PROJECT,
        "inputs": {"query": payload.get("query"), "course_id": payload.get("course_id")},
        "outputs": {
            "reply_preview": payload.get("reply_preview"),
            "citations_count": payload.get("citations_count"),
            "agent_trace": payload.get("agent_trace"),
        },
        "extra": {
            "metadata": {
                "provider": payload.get("provider"),
                "model": payload.get("model"),
                "latency_ms": payload.get("latency_ms"),
                "thread_id": payload.get("thread_id"),
            }
        },
    }
    try:
        async with httpx.AsyncClient(timeout=3.0) as client_http:
            await client_http.post(
                "https://api.smith.langchain.com/runs",
                json=body,
                headers={"x-api-key": settings.LANGSMITH_API_KEY},
            )
    except Exception as exc:
        logger.debug("LangSmith run log skipped/failed: %s", exc)


def record_llm_trace(
    *,
    query: str,
    reply: str,
    course_id: Optional[str] = None,
    thread_id: Optional[str] = None,
    user_id: Optional[str] = None,
    provider: str = "local",
    model: str = "langgraph-rag",
    latency_ms: float = 0.0,
    citations_count: int = 0,
    agent_trace: Optional[List[Dict[str, Any]]] = None,
) -> Dict[str, Any]:
    """
    Logs structured LLM observability metrics and dispatches asynchronously
    to Langfuse and/or LangSmith when API keys are configured.
    """
    trace_id = str(uuid.uuid4())
    prompt_tokens = _estimate_tokens(query)
    completion_tokens = _estimate_tokens(reply)
    summary = {
        "trace_id": trace_id,
        "course_id": course_id,
        "thread_id": thread_id,
        "user_id": user_id,
        "provider": provider,
        "model": model,
        "latency_ms": round(latency_ms, 2),
        "prompt_tokens_est": prompt_tokens,
        "completion_tokens_est": completion_tokens,
        "citations_count": citations_count,
        "langfuse_enabled": bool(settings.LANGFUSE_PUBLIC_KEY and settings.LANGFUSE_SECRET_KEY),
        "langsmith_enabled": bool(settings.LANGSMITH_API_KEY),
    }
    logger.info("LLM_OBSERVABILITY %s", summary)

    payload = {
        **summary,
        "query": query[:500],
        "reply_preview": (reply or "")[:500],
        "agent_trace": agent_trace or [],
        "start_time": datetime.now(timezone.utc).isoformat(),
    }
    try:
        loop = asyncio.get_running_loop()
        if summary["langfuse_enabled"]:
            loop.create_task(_post_langfuse_trace(payload))
        if summary["langsmith_enabled"]:
            loop.create_task(_post_langsmith_run(payload))
    except RuntimeError:
        pass

    return summary
