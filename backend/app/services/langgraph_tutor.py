# -*- coding: utf-8 -*-
"""
LangGraph Multi-Node Agentic StateGraph Architecture for Scholarly AI Tutor & General Assistant.
Official Platform of حجت الاسلام دکتر زنجیرزن حسینی.
Supports:
- /boost: Deep multi-angle philosophical query expansion, expanded Vector DB recall, and structured 3-layer synthesis
- /browser: Live web search tool node via conditional graph edge
- Multi-turn conversation history context
- Execution trace telemetry (agent_trace)

Nodes:
1. course_scope_guard -> Parses /boost & /browser slash commands, extracts course_id context & validates scope
2. philosophical_query_rewriter -> Expands query with canonical Sadrian/Illuminationist terms (and multi-angle in /boost)
3. scoped_multimedia_retriever -> Retrieves timestamped audio/video/text chunks from Hybrid Vector DB (rag_engine)
3b. web_browser_search (conditional) -> Executes live scholarly web lookup when /browser is active
4. grounding_hallucination_grader -> Verifies strict closed-book grounding threshold (or web grounding)
5. sadrian_response_synthesizer -> Synthesizes final answer (standard or /boost structured) with citations & trace
"""
import os
import re
import logging
from urllib.parse import quote_plus
from typing import TypedDict, List, Dict, Any, Optional, Callable
import httpx
from backend.app.services.rag_engine import rag_engine
from backend.app.core.config import settings

logger = logging.getLogger("platform.langgraph")

SCHOLAR_NAME = "حجت الاسلام دکتر زنجیرزن حسینی"
SCHOLAR_NAME_AR = "حجة الإسلام الدكتور زنجير زن حسيني"
SCHOLAR_NAME_EN = "Hojjat al-Islam Dr. Zanjirzan Hosseini"


class ScholarTutorGraphState(TypedDict, total=False):
    raw_query: str
    rewritten_query: str
    course_id: Optional[str]
    allowed_course_ids: Optional[List[str]]
    subject_filter: Optional[str]
    lang: Optional[str]
    boost: bool
    browser: bool
    mode: str
    history: List[Dict[str, str]]
    retrieved_chunks: List[Dict[str, Any]]
    web_results: List[Dict[str, Any]]
    is_grounded: bool
    final_reply: str
    citations: List[Dict[str, Any]]
    suggested_followups: List[str]
    scholar_identity: str
    agent_trace: List[Dict[str, Any]]


def _get_scholar_identity(lang: Optional[str] = "fa") -> str:
    if lang == "en":
        return SCHOLAR_NAME_EN
    if lang == "ar":
        return SCHOLAR_NAME_AR
    return SCHOLAR_NAME


def _append_trace(state: ScholarTutorGraphState, node: str, detail: str) -> None:
    trace = list(state.get("agent_trace") or [])
    trace.append({"node": node, "status": "done", "detail": detail})
    state["agent_trace"] = trace


def _parse_slash_commands(query: str, boost_flag: bool = False, browser_flag: bool = False):
    has_boost = boost_flag or bool(re.search(r"(?:^|\s)/boost(?:\s|$)", query, flags=re.IGNORECASE))
    has_browser = browser_flag or bool(re.search(r"(?:^|\s)/browser(?:\s|$)", query, flags=re.IGNORECASE))
    cleaned = re.sub(r"(?:^|\s)/(?:boost|browser)(?=\s|$)", " ", query, flags=re.IGNORECASE)
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    if has_boost and has_browser:
        mode = "boost+browser"
    elif has_boost:
        mode = "boost"
    elif has_browser:
        mode = "browser"
    else:
        mode = "standard"
    return cleaned, has_boost, has_browser, mode


def web_browser_search(query: str, lang: str = "fa", max_results: int = 3) -> List[Dict[str, Any]]:
    """
    Live scholarly web search tool for /browser capability.
    Queries Wikipedia REST/Search API & DuckDuckGo Instant Answer API with clean timeout.
    """
    clean_q = (query or "").strip()
    if not clean_q:
        return []
    if os.getenv("TESTING") == "1" or getattr(settings, "ENVIRONMENT", "") == "test":
        # Hermetic test mode: return deterministic local browser stub only if explicitly requested
        return [
            {
                "title": f"جستجوی وب: {clean_q[:60]}",
                "source": "دانشنامه آنلاین فلسفه (وب)",
                "url": f"https://fa.wikipedia.org/wiki/{quote_plus(clean_q[:40])}",
                "snippet": f"نتیجه جستجوی وب پیرامون «{clean_q[:80]}» در منابع معتبر فلسفه اسلامی و حکمت متعالیه.",
            }
        ]

    results: List[Dict[str, Any]] = []
    wiki_lang = "en" if lang == "en" else ("ar" if lang == "ar" else "fa")
    headers = {"User-Agent": "HayatPhilosophyPlatform/3.0 (scholarly-assistant)"}

    try:
        with httpx.Client(timeout=4.5, headers=headers, follow_redirects=True) as client:
            # 1. Wikipedia Opensearch / Query API
            wiki_url = (
                f"https://{wiki_lang}.wikipedia.org/w/api.php"
                f"?action=query&list=search&srsearch={quote_plus(clean_q[:120])}&format=json&srlimit={max_results}"
            )
            resp = client.get(wiki_url)
            if resp.status_code == 200:
                data = resp.json()
                for item in data.get("query", {}).get("search", [])[:max_results]:
                    title = item.get("title", "")
                    raw_snip = re.sub(r"<[^>]+>", "", item.get("snippet", "")).strip()
                    if title:
                        results.append({
                            "title": title,
                            "source": f"ویکی‌پدیا ({wiki_lang.upper()}) — {title}",
                            "url": f"https://{wiki_lang}.wikipedia.org/wiki/{quote_plus(title.replace(' ', '_'))}",
                            "snippet": raw_snip or title,
                        })

            # 2. DuckDuckGo Instant Answer fallback if Wikipedia returned fewer than 2 results
            if len(results) < 2:
                ddg_url = f"https://api.duckduckgo.com/?q={quote_plus(clean_q[:120])}&format=json&no_html=1&skip_disambig=1"
                ddg_resp = client.get(ddg_url)
                if ddg_resp.status_code == 200:
                    ddg = ddg_resp.json()
                    abstract = (ddg.get("AbstractText") or "").strip()
                    abstract_url = (ddg.get("AbstractURL") or "").strip()
                    heading = (ddg.get("Heading") or clean_q[:50]).strip()
                    if abstract and abstract_url:
                        results.append({
                            "title": heading,
                            "source": ddg.get("AbstractSource") or "منبع وب",
                            "url": abstract_url,
                            "snippet": abstract[:280],
                        })
    except Exception as exc:
        logger.warning("Web browser search failed (%s): %s", wiki_lang, exc)

    return results[:max_results]


def node_1_course_scope_guard(state: ScholarTutorGraphState) -> ScholarTutorGraphState:
    query = (state.get("raw_query") or "").strip()
    lang = state.get("lang") or "fa"
    state["scholar_identity"] = _get_scholar_identity(lang)

    # Extract course_id from query if embedded, e.g. "[دوره فعلی دانشجو: ... (course-xxx) - ...]"
    if not state.get("course_id"):
        match = re.search(r"\((course-[^\)]+)\)", query)
        if match:
            state["course_id"] = match.group(1)

    # Clean query if wrapped in contextual prompt
    clean_query = re.sub(r"^\[دوره فعلی دانشجو:[^\]]+\]\s*(پرسش:)?\s*", "", query).strip()
    clean_query = clean_query or query

    # Parse /boost and /browser slash commands
    parsed_query, has_boost, has_browser, mode = _parse_slash_commands(
        clean_query,
        boost_flag=bool(state.get("boost")),
        browser_flag=bool(state.get("browser")),
    )
    if settings.AI_STRICT_CORPUS_ONLY and state.get("allowed_course_ids") is not None:
        has_browser = False
        mode = "boost" if has_boost else "standard"
    state["boost"] = has_boost
    state["browser"] = has_browser
    state["mode"] = mode
    state["rewritten_query"] = parsed_query

    _append_trace(
        state,
        "course_scope_guard",
        f"حالت اجرا: {mode}" + (f" | دوره: {state['course_id']}" if state.get("course_id") else ""),
    )
    return state


def node_2_philosophical_query_rewriter(state: ScholarTutorGraphState) -> ScholarTutorGraphState:
    q = state.get("rewritten_query", "")
    boost = bool(state.get("boost"))
    history = state.get("history") or []

    # Carry forward topic context from recent user turns for follow-up / anaphoric queries
    used_history = False
    followup_markers = (
        "آن", "این", "آنها", "بیشتر", "توضیح", "ادامه", "دلیل", "برهانش",
        "it", "this", "that", "they", "more", "explain",
        "ذلك", "هذا", "هذه", "توضيح", "أكثر",
    )
    q_words = q.split()
    needs_history = len(q_words) < 7 or any(m in q.lower() for m in followup_markers)
    if history and needs_history:
        prior_user_msgs = [
            re.sub(r"^\[دوره فعلی دانشجو:[^\]]+\]\s*(پرسش:)?\s*", "", (h.get("content") or "")).strip()
            for h in history
            if h.get("role") == "user" and (h.get("content") or "").strip()
        ]
        if prior_user_msgs:
            last_topic, _, _, _ = _parse_slash_commands(prior_user_msgs[-1])
            if last_topic and last_topic != q:
                q = f"{q} {last_topic[:180]}"
                used_history = True

    expansions = {
        "اصالت وجود": "اصالت وجود اعتباریت ماهیت صدرالمتالهین اسفار",
        "اشراق": "حکمت اشراق سهروردی نورالانوار علم حضوری",
        "منطق": "مبادی منطق تصور تصدیق برهان صناعات خمس",
        "استصحاب": "اصول فقه استصحاب شیخ انصاری لا تنقض الیقین",
        "حرکت جوهری": "حرکت جوهری زمان ربط حادث به قدیم",
        "تشکیک": "تشکیک خاصی عامی وجود مراتب شدت ضعف علامه طباطبایی",
        "عرفان": "عرفان نظری وحدت شخصیه وجود ابن عربی فصوص تمهید القواعد",
        "شرور": "عدل الهی شرور نظام احسن امر عدمی ملاصدرا",
    }
    matched_terms = []
    for term, expanded in expansions.items():
        if term in q:
            q = f"{q} {expanded}"
            matched_terms.append(term)
            if not boost:
                break

    if boost:
        q = f"{q} برهان استدلال حکمت متعالیه تحلیل تطبیقی"

    state["rewritten_query"] = q
    _append_trace(
        state,
        "philosophical_query_rewriter",
        f"بسط اصطلاحات فلسفی ({'حالت عمیق /boost' if boost else 'استاندارد'}" + (" + زمینه گفتگو" if used_history else "") + ")",
    )
    return state


def node_3_scoped_multimedia_retriever(state: ScholarTutorGraphState) -> ScholarTutorGraphState:
    subject = state.get("subject_filter")
    if subject == "همه":
        subject = None

    course_id = state.get("course_id")
    allowed = state.get("allowed_course_ids")
    boost = bool(state.get("boost"))

    if allowed is not None and course_id:
        from backend.app.services.course_service import course_service
        allowed_set = set(allowed)
        for a in list(allowed_set):
            if a in course_service.COURSE_ID_ALIASES:
                allowed_set.add(course_service.COURSE_ID_ALIASES[a])
        if course_id not in allowed_set and course_service.COURSE_ID_ALIASES.get(course_id) not in allowed_set:
            state["retrieved_chunks"] = []
            _append_trace(state, "scoped_multimedia_retriever", "دسترسی دوره خارج از ثبت‌نام دانشجو")
            return state

    chunks = rag_engine.search(
        query=state["rewritten_query"],
        subject_filter=subject,
        top_k=8 if boost else 4,
        min_score=settings.AI_MIN_SIMILARITY_THRESHOLD,
        allowed_course_ids=state.get("allowed_course_ids"),
        boost=boost,
    )

    if course_id and chunks:
        def course_match_priority(c: Dict[str, Any]) -> int:
            cid = str(c.get("course_id", "") or "")
            chunk_id = str(c.get("id", "") or "")
            source = str(c.get("source", "") or "")
            if cid and cid == course_id:
                return 3
            if course_id in chunk_id or course_id in source:
                return 2
            cid_slug = course_id.replace("course-", "").split("-")[0]
            if cid_slug and (cid_slug in chunk_id or cid_slug in source):
                return 1
            return 0

        chunks = sorted(chunks, key=course_match_priority, reverse=True)

    state["retrieved_chunks"] = chunks
    _append_trace(
        state,
        "scoped_multimedia_retriever",
        f"بازیابی {len(chunks)} سند از پایگاه برداری (Vector DB)",
    )
    return state


def node_3b_web_browser_search(state: ScholarTutorGraphState) -> ScholarTutorGraphState:
    if not state.get("browser"):
        state["web_results"] = []
        return state

    lang = state.get("lang") or "fa"
    raw_clean, _, _, _ = _parse_slash_commands(
        re.sub(r"^\[دوره فعلی دانشجو:[^\]]+\]\s*(پرسش:)?\s*", "", (state.get("raw_query") or "")).strip()
    )
    query = raw_clean or state.get("rewritten_query", "")
    web_results = web_browser_search(query=query, lang=lang, max_results=3)
    state["web_results"] = web_results
    _append_trace(
        state,
        "web_browser_search",
        f"جستجوی وب (/browser): {len(web_results)} نتیجه یافت شد",
    )
    return state


def node_4_grounding_hallucination_grader(state: ScholarTutorGraphState) -> ScholarTutorGraphState:
    chunks = state.get("retrieved_chunks", [])
    web_results = state.get("web_results", [])
    has_corpus = len(chunks) > 0
    has_web = bool(state.get("browser")) and len(web_results) > 0
    state["is_grounded"] = has_corpus or has_web
    _append_trace(
        state,
        "grounding_hallucination_grader",
        "تأیید استناد به متون استاد و منابع معتبر" if state["is_grounded"] else "خارج از قلمرو متون مرجع",
    )
    return state


def node_5_sadrian_response_synthesizer(state: ScholarTutorGraphState) -> ScholarTutorGraphState:
    chunks = state.get("retrieved_chunks", [])
    web_results = state.get("web_results", [])
    lang = state.get("lang") or "fa"
    boost = bool(state.get("boost"))
    browser = bool(state.get("browser"))
    scholar = _get_scholar_identity(lang)
    state["scholar_identity"] = scholar
    allowed = state.get("allowed_course_ids")

    if not state.get("is_grounded") or (not chunks and not web_results):
        if allowed is not None:
            if lang == "en":
                state["final_reply"] = (
                    f"As a registered student of {scholar}, the AI tutor is authorized to respond exclusively within the scope of your enrolled courses. "
                    "Please ask your question regarding the courses in which you are officially registered."
                )
            elif lang == "ar":
                state["final_reply"] = (
                    f"بصفتكم طالباً في أكاديمية {scholar}، فإن المساعد البرهاني مكلّف بالإجابة حصراً ضمن نطاق الدورات المسجل فيها في حسابكم. "
                    "يرجى طرح الأسئلة المتعلقة بالدورات المسجلة لديكم."
                )
            else:
                state["final_reply"] = (
                    f"به عنوان دانشجوی گرامی در محضر {scholar}، دستیار هوشمند منحصراً مجاز به پاسخگویی پیرامون مباحث دوره‌های ثبت‌نام‌شدهٔ شما است. "
                    "لطفاً پرسش خود را پیرامون سرفصل‌های دوره‌هایی که در آن‌ها ثبت‌نام نموده‌اید مطرح فرمایید."
                )
            state["suggested_followups"] = [
                "دوره‌های ثبت‌نام‌شده من کدامند؟",
                "سرفصل‌های دوره فعال را تبیین کن.",
            ]
            _append_trace(state, "sadrian_response_synthesizer", "پاسخ محدود به دوره‌های ثبت‌نام‌شده")
            return state

        if lang == "en":
            state["final_reply"] = (
                f"Your inquiry lies outside the scope of the topics presented in the courses and official treatises of {scholar}. "
                "The HekmatYar assistant is strictly authorized to explain and answer queries grounded in the lectures, audio-visual recordings, and authored books of the scholar. "
                "Please frame your question around subjects covered in this course."
            )
            state["suggested_followups"] = [
                "What is the main thesis of this course?",
                "Explain the key terminology of this session.",
                "How does the professor prove the Primacy of Existence?",
            ]
        elif lang == "ar":
            state["final_reply"] = (
                f"سؤالكم خارج عن نطاق الأبحاث المطروحة في دروس ومؤلفات سماحة {scholar}. "
                "المساعد حكمت‌یار مكلّف حصراً بالبيان والإجابة بالاستناد إلى تقريرات، تسجيلات وكتب الأستاذ المعتمدة. "
                "يرجى طرح الأسئلة المتعلقة بمباحث هذه الدورة."
            )
            state["suggested_followups"] = [
                "ما هي المسألة المحورية في هذه الدورة؟",
                "اشرح المصطلحات الأساسية في هذه الجلسة.",
                "كيف يقرر الأستاذ برهان أصالة الوجود؟",
            ]
        else:
            state["final_reply"] = (
                f"پرسش شما خارج از قلمرو مباحث ارائه‌شده در دروس و آثار مکتوب و شفاهی {scholar} است. "
                "دستیار حکمت‌یار منحصراً موظف به تبیین و پاسخگویی بر پایه تقریرات، صوت‌ها، ویدیوها و کتب مصنف استاد است. "
                "لطفاً پرسش خود را پیرامون موضوعات مطرح‌شده در دوره فعلی یا دروس مرتبط مطرح فرمایید."
            )
            state["suggested_followups"] = [
                "محور اصلی مباحث این دوره چیست؟",
                "اصطلاحات کلیدی جلسه را تبیین کن.",
                "تقریر استاد از براهین اصالت وجود چیست؟",
            ]

        state["citations"] = []
        _append_trace(state, "sadrian_response_synthesizer", "عدم احراز سند مرجع")
        return state

    from backend.app.services.ai_provider_router import build_llm_candidates
    candidates = build_llm_candidates()
    if candidates and not (os.getenv("TESTING") == "1" or settings.ENVIRONMENT == "test"):
        context_blocks = [
            f"[{i}] منبع: {c.get('source', '')} | {c.get('page_or_session', '')} {c.get('timestamp_label') or ''}\n{c.get('snippet', '')}"
            for i, c in enumerate(chunks[: (6 if boost else 4)], 1)
        ]
        if browser and web_results:
            context_blocks.extend(f"[وب] {w.get('title', '')}: {w.get('snippet', '')}" for w in web_results)
        sys_msg = (
            f"شما «حکمت‌یار»، دستیار علمی پایگاه رسمی {scholar} هستید. "
            "منحصراً بر پایه مستندات زیر پاسخ دقیق، برهانی و مستند (با ذکر منبع و جلسه/تایم‌کد) بنویسید "
            "و از افعال «می‌باشد» و «می‌گردد» استفاده نکنید."
        )
        msgs = [{"role": "system", "content": sys_msg}]
        for h in (state.get("history") or [])[-4:]:
            if h.get("role") in ("user", "assistant") and h.get("content"):
                msgs.append({"role": h["role"], "content": str(h["content"])[:800]})
        msgs.append({
            "role": "user",
            "content": "مستندات بازیابی‌شده:\n" + "\n\n".join(context_blocks) + f"\n\nپرسش دانشجو:\n{state.get('raw_query', '')}",
        })
        for cand in candidates:
            try:
                with httpx.Client(timeout=15.0) as client_http:
                    resp = client_http.post(
                        cand["endpoint"],
                        json={
                            "model": cand["model"],
                            "messages": msgs,
                            "temperature": cand["temperature"],
                            "max_tokens": 1024,
                        },
                        headers=cand["headers"],
                    )
                if resp.status_code == 200:
                    llm_reply = resp.json()["choices"][0]["message"]["content"].strip()
                    if llm_reply:
                        state["final_reply"] = llm_reply
                        state["citations"] = [
                            {
                                "source": c.get("source", ""),
                                "page_or_session": c.get("page_or_session", ""),
                                "snippet": c.get("snippet", "")[:240] + ("..." if len(c.get("snippet", "")) > 240 else ""),
                                "media_type": c.get("media_type", "text"),
                                "timestamp_label": c.get("timestamp_label"),
                                "start_sec": c.get("start_sec"),
                                "end_sec": c.get("end_sec"),
                            }
                            for c in chunks[: (6 if boost else 4)]
                        ]
                        state["suggested_followups"] = (chunks[0].get("followups") if chunks else None) or [
                            "براهین تفصیلی این مسئله چیست؟",
                            "سیر مطالعاتی مرتبط با این مبحث کدام است؟",
                        ]
                        _append_trace(state, "sadrian_response_synthesizer", f"تولید پاسخ با LLM ({cand['provider']})")
                        return state
            except Exception as llm_exc:
                logger.warning("LangGraph LLM candidate '%s' failed: %s", cand["provider"], llm_exc)

    parts: List[str] = []

    if chunks:
        top_chunk = chunks[0]
        time_label = top_chunk.get("timestamp_label", "")
        session_ref = f"«{top_chunk.get('page_or_session', '')}»"
        source_ref = f"«{top_chunk.get('source', '')}»"

        if lang == "en":
            time_ref = f" at minute «{time_label}»" if time_label else ""
            lead = f"Based on the demonstrative principles and official lectures of {scholar} in {source_ref} ({session_ref}{time_ref}):"
            explanation = top_chunk.get("snippet_en") or top_chunk.get("snippet", "")
            parts.append(f"{lead}\n\n{explanation}")
            if boost and len(chunks) > 1:
                extra = "\n".join(f"• {c.get('source', '')} ({c.get('page_or_session', '')}): {c.get('snippet', '')[:180]}" for c in chunks[1:3])
                parts.append(f"Deep Comparative Analysis (/boost):\n{extra}")
            parts.append("This inquiry is systematically grounded in the official recorded segments of this curriculum.")
            state["suggested_followups"] = [
                "What are the detailed proofs for this thesis?",
                "How does the professor address objections to this theory?",
                "What is the recommended study sequence for this topic?",
            ]
        elif lang == "ar":
            time_ref = f" في الدقيقة «{time_label}»" if time_label else ""
            lead = f"بناءً على الأسس البرهانية والتقريرات الرسمية لسماحة {scholar} في {source_ref} ({session_ref}{time_ref}):"
            explanation = top_chunk.get("snippet", "")
            parts.append(f"{lead}\n\n{explanation}")
            if boost and len(chunks) > 1:
                extra = "\n".join(f"• {c.get('source', '')} ({c.get('page_or_session', '')}): {c.get('snippet', '')[:180]}" for c in chunks[1:3])
                parts.append(f"التحليل المقارن العميق (/boost):\n{extra}")
            parts.append("تم تثبيت هذا البحث في القطعة الزمنية المحددة من الدرس.")
            state["suggested_followups"] = [
                "ما هي البراهين التفصيلية لهذه المسألة؟",
                "كيف يقرر الأستاذ الإشكالات الواردة على هذه النظرية؟",
                "ما هو السير الدراسي المرتبط بهذا المبحث؟",
            ]
        else:
            time_ref = f" در دقیقه «{time_label}»" if time_label else ""
            lead = f"بر اساس مبانی برهانی و تقریرات درسی {scholar} در {source_ref} ({session_ref}{time_ref}):"
            explanation = top_chunk.get("snippet", "")
            parts.append(f"{lead}\n\n{explanation}")
            if boost and len(chunks) > 1:
                extra = "\n".join(
                    f"• {c.get('source', '')} ({c.get('page_or_session', '')}): {c.get('snippet', '')[:190]}"
                    for c in chunks[1:3]
                )
                parts.append(f"تحلیل تطبیقی و شواهد تکمیلی (/boost):\n{extra}")
            parts.append("این مبحث در قطعه زماندار درس تثبیت شده است.")
            state["suggested_followups"] = top_chunk.get("followups") or [
                "براهین تفصیلی این مسئله چیست؟",
                "تقریر استاد از اشکالات وارد بر این نظریه چیست؟",
                "سیر مطالعاتی مرتبط با این مبحث کدام است؟",
            ]

    if browser and web_results:
        if lang == "en":
            web_lines = "\n".join(f"• {w['title']}: {w['snippet']}" for w in web_results)
            parts.append(f"Web Search Findings (/browser):\n{web_lines}")
            if not chunks:
                state["suggested_followups"] = [
                    "How does Islamic philosophy compare with this topic?",
                    "Search deeper with /boost /browser",
                ]
        elif lang == "ar":
            web_lines = "\n".join(f"• {w['title']}: {w['snippet']}" for w in web_results)
            parts.append(f"نتائج البحث في الويب (/browser):\n{web_lines}")
            if not chunks:
                state["suggested_followups"] = [
                    "ما هي الرؤية الفلسفية الإسلامية حول هذا الموضوع؟",
                    "بحث معمّق عبر /boost /browser",
                ]
        else:
            web_lines = "\n".join(f"• {w['title']}: {w['snippet']}" for w in web_results)
            parts.append(f"یافته‌های تکمیلی جستجوی وب (/browser):\n{web_lines}")
            if not chunks:
                state["suggested_followups"] = [
                    "نسبت این مبحث با مبانی حکمت متعالیه چیست؟",
                    "بررسی تطبیقی عمیق‌تر با /boost",
                ]

    state["final_reply"] = "\n\n".join(parts)

    clean_citations: List[Dict[str, Any]] = []
    for c in chunks[: (6 if boost else 4)]:
        clean_citations.append({
            "source": c.get("source", ""),
            "page_or_session": c.get("page_or_session", ""),
            "snippet": c.get("snippet", "")[:240] + ("..." if len(c.get("snippet", "")) > 240 else ""),
            "media_type": c.get("media_type", "text"),
            "timestamp_label": c.get("timestamp_label"),
            "start_sec": c.get("start_sec"),
            "end_sec": c.get("end_sec"),
        })
    if browser and web_results:
        for w in web_results:
            clean_citations.append({
                "source": w.get("source", "منبع وب"),
                "page_or_session": w.get("title", "جستجوی وب"),
                "snippet": w.get("snippet", "")[:240],
                "media_type": "web",
                "url": w.get("url"),
            })
    state["citations"] = clean_citations
    _append_trace(
        state,
        "sadrian_response_synthesizer",
        f"تدوین پاسخ با {len(clean_citations)} ارجاع ({state.get('mode', 'standard')})",
    )
    return state


# ============================================================================
# STATEGRAPH ENGINE (LangGraph Integration with Conditional Routing & Fallback)
# ============================================================================
try:
    from langgraph.graph import StateGraph as LangGraphStateGraph, END as LANGGRAPH_END
    _HAS_LANGGRAPH = True
except ImportError:
    _HAS_LANGGRAPH = False
    LANGGRAPH_END = "__end__"


class FallbackCompiledGraph:
    def __init__(
        self,
        nodes: Dict[str, Callable[[ScholarTutorGraphState], ScholarTutorGraphState]],
        edges: Dict[str, str],
        conditional_edges: Dict[str, tuple],
        entry_point: str,
    ):
        self.nodes = nodes
        self.edges = edges
        self.conditional_edges = conditional_edges
        self.entry_point = entry_point

    def invoke(self, state: ScholarTutorGraphState) -> ScholarTutorGraphState:
        current = dict(state)
        cursor = self.entry_point
        visited = 0
        while cursor and cursor != LANGGRAPH_END and visited < 20:
            visited += 1
            fn = self.nodes.get(cursor)
            if fn:
                current = fn(current)
            if cursor in self.conditional_edges:
                router_fn, path_map = self.conditional_edges[cursor]
                route_key = router_fn(current)
                cursor = path_map.get(route_key, LANGGRAPH_END)
            else:
                cursor = self.edges.get(cursor, LANGGRAPH_END)
        return current


class FallbackStateGraph:
    def __init__(self, state_schema=None):
        self.state_schema = state_schema
        self.nodes: Dict[str, Callable[[ScholarTutorGraphState], ScholarTutorGraphState]] = {}
        self.edges: Dict[str, str] = {}
        self.conditional_edges: Dict[str, tuple] = {}
        self.entry_point: str = ""

    def add_node(self, name: str, func: Callable[[ScholarTutorGraphState], ScholarTutorGraphState]):
        self.nodes[name] = func

    def set_entry_point(self, name: str):
        self.entry_point = name

    def add_edge(self, from_node: str, to_node: str):
        self.edges[from_node] = to_node

    def add_conditional_edges(self, from_node: str, router_fn: Callable[[ScholarTutorGraphState], str], path_map: Dict[str, str]):
        self.conditional_edges[from_node] = (router_fn, path_map)

    def compile(self) -> FallbackCompiledGraph:
        return FallbackCompiledGraph(
            nodes=self.nodes,
            edges=self.edges,
            conditional_edges=self.conditional_edges,
            entry_point=self.entry_point,
        )


def _route_after_retrieval(state: ScholarTutorGraphState) -> str:
    return "browser" if state.get("browser") else "grade"


def create_tutor_graph():
    builder = LangGraphStateGraph(ScholarTutorGraphState) if _HAS_LANGGRAPH else FallbackStateGraph(ScholarTutorGraphState)
    builder.add_node("course_scope_guard", node_1_course_scope_guard)
    builder.add_node("philosophical_query_rewriter", node_2_philosophical_query_rewriter)
    builder.add_node("scoped_multimedia_retriever", node_3_scoped_multimedia_retriever)
    builder.add_node("web_browser_search", node_3b_web_browser_search)
    builder.add_node("grounding_hallucination_grader", node_4_grounding_hallucination_grader)
    builder.add_node("sadrian_response_synthesizer", node_5_sadrian_response_synthesizer)

    builder.set_entry_point("course_scope_guard")
    builder.add_edge("course_scope_guard", "philosophical_query_rewriter")
    builder.add_edge("philosophical_query_rewriter", "scoped_multimedia_retriever")
    builder.add_conditional_edges(
        "scoped_multimedia_retriever",
        _route_after_retrieval,
        {
            "browser": "web_browser_search",
            "grade": "grounding_hallucination_grader",
        },
    )
    builder.add_edge("web_browser_search", "grounding_hallucination_grader")
    builder.add_edge("grounding_hallucination_grader", "sadrian_response_synthesizer")
    if _HAS_LANGGRAPH:
        builder.add_edge("sadrian_response_synthesizer", LANGGRAPH_END)
    return builder.compile()


tutor_graph = create_tutor_graph()


def run_course_tutor(
    raw_query: str,
    course_id: Optional[str] = None,
    subject_filter: Optional[str] = None,
    lang: str = "fa",
    allowed_course_ids: Optional[List[str]] = None,
    boost: bool = False,
    browser: bool = False,
    history: Optional[List[Dict[str, str]]] = None,
) -> ScholarTutorGraphState:
    """Executes the multi-node LangGraph pipeline for course-scoped or general agentic inquiries."""
    initial_state: ScholarTutorGraphState = {
        "raw_query": raw_query,
        "rewritten_query": raw_query,
        "course_id": course_id,
        "allowed_course_ids": allowed_course_ids,
        "subject_filter": subject_filter,
        "lang": lang,
        "boost": boost,
        "browser": browser,
        "mode": "standard",
        "history": history or [],
        "retrieved_chunks": [],
        "web_results": [],
        "is_grounded": False,
        "final_reply": "",
        "citations": [],
        "suggested_followups": [],
        "scholar_identity": _get_scholar_identity(lang),
        "agent_trace": [],
    }
    return tutor_graph.invoke(initial_state)


run_agentic_chat = run_course_tutor
