# -*- coding: utf-8 -*-
"""
Chapter Quiz API Endpoints — strictly database-backed (Quiz / QuizQuestion tables).
No hardcoded fallback question bank. Never leaks correct_index/explanation before passing.
Enforces active enrollment and daily attempt cap per student.
"""
import uuid
from datetime import datetime
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy import desc, func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from backend.app.api.deps import get_current_admin, get_current_user
from backend.app.core.config import settings
from backend.app.core.exceptions import AppException
from backend.app.models.database import get_db
from backend.app.models.models import (
    LessonProgress,
    Quiz,
    QuizQuestion,
    QuizSubmission,
    StudentNotification,
)
from backend.app.services.course_service import course_service

router = APIRouter()


class QuizSubmitRequest(BaseModel):
    answers: List[int] = Field(..., description="لیست اندیس گزینه‌های انتخاب‌شده توسط دانشجو")


class QuizQuestionInput(BaseModel):
    id: Optional[str] = None
    question: str = Field(..., min_length=3, max_length=1000)
    options: List[str] = Field(..., min_length=2, max_length=6)
    correct_index: int = Field(..., ge=0)
    explanation: str = Field(default="", max_length=1500)


class QuizUpsertRequest(BaseModel):
    title: Optional[str] = Field(default=None, max_length=200)
    pass_threshold: int = Field(default=70, ge=40, le=100)
    questions: List[QuizQuestionInput] = Field(..., min_length=1, max_length=30)


def _resolve_candidate_course_ids(course_id: str) -> List[str]:
    return sorted(course_service.resolve_course_alias_ids(course_id))


async def _load_db_quiz(
    db: AsyncSession,
    course_id: str,
    chapter_id: int,
) -> Optional[Quiz]:
    candidate_ids = _resolve_candidate_course_ids(course_id)
    if not candidate_ids:
        return None
    res = await db.execute(
        select(Quiz)
        .options(selectinload(Quiz.questions))
        .where(
            Quiz.course_id.in_(candidate_ids),
            Quiz.chapter_id == chapter_id,
        )
    )
    rows = res.scalars().all()
    if not rows:
        return None
    return next((r for r in rows if r.course_id == course_id), rows[0])


@router.get("/{course_id}/{chapter_id}/admin", summary="Get full chapter quiz for admin editing")
async def get_chapter_quiz_admin(
    course_id: str,
    chapter_id: int,
    admin: dict = Depends(get_current_admin),
    db: AsyncSession = Depends(get_db),
) -> Dict[str, Any]:
    """Admin endpoint: returns DB quiz including correct_index and explanations, or empty list if none exists."""
    quiz = await _load_db_quiz(db, course_id, chapter_id)
    if not quiz or not quiz.questions:
        return {
            "course_id": course_id,
            "chapter_id": chapter_id,
            "title": f"آزمونک فصل {chapter_id}",
            "pass_threshold": 70,
            "is_custom": False,
            "has_quiz": False,
            "questions": [],
        }

    return {
        "course_id": course_id,
        "chapter_id": chapter_id,
        "title": quiz.title,
        "pass_threshold": int(quiz.pass_threshold),
        "is_custom": True,
        "has_quiz": True,
        "questions": [
            {
                "id": q.question_key,
                "question": q.question_text,
                "options": list(q.options_json or []),
                "correct_index": int(q.correct_index),
                "explanation": q.explanation or "",
            }
            for q in quiz.questions
        ],
    }


@router.put("/{course_id}/{chapter_id}/admin", summary="Create or update custom chapter quiz")
async def upsert_chapter_quiz_admin(
    course_id: str,
    chapter_id: int,
    req: QuizUpsertRequest,
    admin: dict = Depends(get_current_admin),
    db: AsyncSession = Depends(get_db),
) -> Dict[str, Any]:
    """Admin endpoint: persists quiz and questions strictly into quizzes/quiz_questions tables."""
    normalized_questions: List[Dict[str, Any]] = []
    for idx, q in enumerate(req.questions):
        cleaned_options = [opt.strip() for opt in q.options if opt.strip()]
        if len(cleaned_options) < 2:
            raise AppException(
                message=f"پرسش شماره {idx + 1} باید حداقل دو گزینه معتبر داشته باشد.",
                code="INVALID_QUIZ_OPTIONS",
                status_code=422,
            )
        if q.correct_index < 0 or q.correct_index >= len(cleaned_options):
            raise AppException(
                message=f"گزینه صحیح پرسش شماره {idx + 1} نامعتبر است.",
                code="INVALID_CORRECT_INDEX",
                status_code=422,
            )
        normalized_questions.append(
            {
                "question_key": (q.id or f"q{idx + 1}")[:64],
                "order_index": idx,
                "question_text": q.question.strip(),
                "options_json": cleaned_options,
                "correct_index": int(q.correct_index),
                "explanation": (q.explanation or "").strip(),
            }
        )

    title = (req.title or "").strip() or f"آزمونک فصل {chapter_id}"
    now_dt = datetime.utcnow()

    res = await db.execute(
        select(Quiz)
        .options(selectinload(Quiz.questions))
        .where(Quiz.course_id == course_id, Quiz.chapter_id == chapter_id)
    )
    existing = res.scalar_one_or_none()
    if existing:
        existing.title = title
        existing.pass_threshold = int(req.pass_threshold)
        existing.updated_at = now_dt
        existing.questions.clear()
        await db.flush()
        quiz = existing
    else:
        quiz = Quiz(
            id=f"qz-{uuid.uuid4().hex[:12]}",
            course_id=course_id,
            chapter_id=chapter_id,
            title=title,
            pass_threshold=int(req.pass_threshold),
            created_at=now_dt,
            updated_at=now_dt,
        )
        db.add(quiz)
        await db.flush()

    for q_data in normalized_questions:
        db.add(
            QuizQuestion(
                id=f"qq-{uuid.uuid4().hex[:12]}",
                quiz_id=quiz.id,
                **q_data,
            )
        )
    await db.commit()

    return {
        "success": True,
        "course_id": course_id,
        "chapter_id": chapter_id,
        "title": title,
        "pass_threshold": int(req.pass_threshold),
        "is_custom": True,
        "has_quiz": True,
        "questions": [
            {
                "id": q["question_key"],
                "question": q["question_text"],
                "options": q["options_json"],
                "correct_index": q["correct_index"],
                "explanation": q["explanation"],
            }
            for q in normalized_questions
        ],
    }


@router.delete("/{course_id}/{chapter_id}/admin", summary="Delete chapter quiz")
async def delete_chapter_quiz_admin(
    course_id: str,
    chapter_id: int,
    admin: dict = Depends(get_current_admin),
    db: AsyncSession = Depends(get_db),
) -> Dict[str, Any]:
    """Admin endpoint: permanently removes chapter quiz and its questions from DB."""
    res = await db.execute(
        select(Quiz).where(Quiz.course_id == course_id, Quiz.chapter_id == chapter_id)
    )
    existing = res.scalar_one_or_none()
    if existing:
        await db.delete(existing)
        await db.commit()
    return {"success": True, "course_id": course_id, "chapter_id": chapter_id}


@router.get("/{course_id}/{chapter_id}", summary="Get chapter quiz questions")
async def get_chapter_quiz(
    course_id: str,
    chapter_id: int,
    user: dict = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> Dict[str, Any]:
    """Returns chapter quiz questions without correct answers for enrolled students, or has_quiz=False when empty."""
    if not await course_service.is_user_enrolled_tx(db=db, user=user, course_id=course_id):
        raise AppException(
            message="مشاهده آزمونک تنها برای دانشجویان ثبت‌نام‌شده در این دوره مجاز است.",
            code="NOT_ENROLLED_FOR_QUIZ",
            status_code=403,
        )

    quiz = await _load_db_quiz(db, course_id, chapter_id)
    if not quiz or not quiz.questions:
        return {
            "course_id": course_id,
            "chapter_id": chapter_id,
            "has_quiz": False,
            "title": None,
            "pass_threshold": 70,
            "questions": [],
            "last_submission": None,
        }

    candidate_ids = _resolve_candidate_course_ids(course_id)
    res_sub = await db.execute(
        select(QuizSubmission)
        .where(
            QuizSubmission.user_id == user["id"],
            QuizSubmission.course_id.in_(candidate_ids),
            QuizSubmission.chapter_id == chapter_id,
        )
        .order_by(desc(QuizSubmission.created_at))
        .limit(1)
    )
    last_sub = res_sub.scalar_one_or_none()

    public_questions = [
        {
            "id": q.question_key,
            "question": q.question_text,
            "options": list(q.options_json or []),
        }
        for q in quiz.questions
    ]

    return {
        "course_id": course_id,
        "chapter_id": chapter_id,
        "has_quiz": True,
        "title": quiz.title,
        "pass_threshold": int(quiz.pass_threshold),
        "questions": public_questions,
        "last_submission": last_sub.to_dict() if last_sub else None,
    }


@router.post("/{course_id}/{chapter_id}/submit", summary="Submit chapter quiz for server-side grading")
async def submit_chapter_quiz(
    course_id: str,
    chapter_id: int,
    req: QuizSubmitRequest,
    user: dict = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> Dict[str, Any]:
    """
    Grades a DB-backed chapter quiz server-side.
    Never exposes correct_index or explanation on failed attempts.
    Enforces active enrollment and per-user daily attempt cap.
    """
    candidate_ids = _resolve_candidate_course_ids(course_id)

    if not await course_service.is_user_enrolled_tx(db=db, user=user, course_id=course_id):
        raise AppException(
            message="ثبت آزمونک تنها برای دانشجویان ثبت‌نام‌شده در این دوره امکان‌پذیر است.",
            code="NOT_ENROLLED_FOR_QUIZ",
            status_code=403,
        )

    quiz = await _load_db_quiz(db, course_id, chapter_id)
    if not quiz or not quiz.questions:
        raise AppException(
            message="برای این جلسه هنوز آزمونکی ثبت نشده است.",
            code="QUIZ_NOT_FOUND",
            status_code=404,
        )

    # Enforce daily attempt cap for students
    if str(user.get("role", "")).lower() != "admin":
        now_dt = datetime.utcnow()
        start_today = datetime(now_dt.year, now_dt.month, now_dt.day)
        attempts_today = int(
            await db.scalar(
                select(func.count(QuizSubmission.id)).where(
                    QuizSubmission.user_id == user["id"],
                    QuizSubmission.course_id.in_(candidate_ids),
                    QuizSubmission.chapter_id == chapter_id,
                    QuizSubmission.created_at >= start_today,
                )
            )
            or 0
        )
        if attempts_today >= settings.QUIZ_DAILY_ATTEMPT_LIMIT:
            raise AppException(
                message=f"سقف مجاز تلاش روزانه ({settings.QUIZ_DAILY_ATTEMPT_LIMIT} بار) برای این آزمونک به پایان رسیده است. لطفاً فردا دوباره تلاش کنید.",
                code="QUIZ_DAILY_LIMIT_EXCEEDED",
                status_code=429,
            )

    questions = list(quiz.questions)
    pass_threshold = int(quiz.pass_threshold)
    if len(req.answers) != len(questions):
        raise AppException(
            message="تعداد پاسخ‌های ارسالی با تعداد پرسش‌های آزمونک برابر نیست.",
            code="INVALID_QUIZ_ANSWERS_LENGTH",
            status_code=422,
        )

    correct_count = 0
    raw_results: List[Dict[str, Any]] = []
    for idx, q in enumerate(questions):
        selected = req.answers[idx]
        is_correct = selected == int(q.correct_index)
        if is_correct:
            correct_count += 1
        raw_results.append(
            {
                "question_id": q.question_key,
                "selected_index": selected,
                "is_correct": is_correct,
                "correct_index": int(q.correct_index),
                "explanation": q.explanation or "",
            }
        )

    score_percent = round((correct_count / len(questions)) * 100)
    passed = score_percent >= pass_threshold

    # Never leak correct answers or explanations before the student actually passes
    if passed:
        detailed_results = raw_results
    else:
        detailed_results = [
            {
                "question_id": r["question_id"],
                "selected_index": r["selected_index"],
                "is_correct": r["is_correct"],
            }
            for r in raw_results
        ]

    submission = QuizSubmission(
        id=f"quiz-{uuid.uuid4().hex[:10]}",
        user_id=user["id"],
        course_id=course_id,
        chapter_id=chapter_id,
        score_percent=score_percent,
        passed=passed,
        answers_json=req.answers,
        created_at=datetime.utcnow(),
    )
    db.add(submission)

    certificate_issued = False
    certificate_code: Optional[str] = None

    if passed:
        res_prog = await db.execute(
            select(LessonProgress).where(
                LessonProgress.user_id == user["id"],
                LessonProgress.course_id == course_id,
                LessonProgress.chapter_id == chapter_id,
            )
        )
        prog = res_prog.scalar_one_or_none()
        if prog:
            prog.progress_percent = max(int(prog.progress_percent or 0), 100)
            prog.updated_at = datetime.utcnow()
        else:
            db.add(
                LessonProgress(
                    id=f"prog-{uuid.uuid4().hex[:10]}",
                    user_id=user["id"],
                    course_id=course_id,
                    chapter_id=chapter_id,
                    progress_percent=100,
                    updated_at=datetime.utcnow(),
                )
            )
        await db.flush()

        from backend.app.services.certificate_service import certificate_service

        issued, cert_dict, _ = await certificate_service.issue_if_eligible_tx(
            db=db,
            user_id=user["id"],
            course_id=course_id,
        )
        if issued and cert_dict:
            certificate_issued = True
            certificate_code = cert_dict.get("certificate_code")
            db.add(
                StudentNotification(
                    id=f"notif-{uuid.uuid4().hex[:10]}",
                    user_id=user["id"],
                    course_id=course_id,
                    title="صدور گواهی‌نامه رسمی دوره",
                    message=f"با تکمیل جلسات و قبولی در آزمونک‌های دوره، گواهی‌نامه شما به شماره {certificate_code} صادر شد.",
                    channel="in_app",
                    is_read=False,
                    created_at=datetime.utcnow(),
                )
            )
        else:
            db.add(
                StudentNotification(
                    id=f"notif-{uuid.uuid4().hex[:10]}",
                    user_id=user["id"],
                    course_id=course_id,
                    title=f"قبولی در آزمونک فصل {chapter_id}",
                    message=f"آزمونک فصل {chapter_id} با نمره {score_percent}٪ با موفقیت ثبت شد.",
                    channel="in_app",
                    is_read=False,
                    created_at=datetime.utcnow(),
                )
            )

    await db.commit()

    return {
        "course_id": course_id,
        "chapter_id": chapter_id,
        "score_percent": score_percent,
        "passed": passed,
        "correct_count": correct_count,
        "total_questions": len(questions),
        "results": detailed_results,
        "certificate_issued": certificate_issued,
        "certificate_code": certificate_code,
    }
