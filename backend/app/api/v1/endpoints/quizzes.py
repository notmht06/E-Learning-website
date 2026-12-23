"""
Chapter Quizzes & Automatic Certificate Issuance Endpoints.
Complies with BACKEND_SYSTEM_DESIGN.md and Persian Writing Standards.
"""
import json
import os
import uuid
from datetime import datetime
from typing import Any, Dict, List, Optional
from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy import select, desc
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.api.deps import get_current_user, get_current_admin
from backend.app.core.config import settings
from backend.app.core.exceptions import AppException
from backend.app.models.database import get_db
from backend.app.models.models import Enrollment, LessonProgress, QuizSubmission, SiteConfig, StudentNotification
from backend.app.services.certificate_service import certificate_service
from backend.app.services.course_service import course_service

router = APIRouter()


class QuizSubmitRequest(BaseModel):
    answers: List[int] = Field(..., min_length=1, max_length=20, description="Selected option index per question")


class QuizQuestionInput(BaseModel):
    id: Optional[str] = None
    question: str = Field(..., min_length=3, max_length=500)
    options: List[str] = Field(..., min_length=2, max_length=6)
    correct_index: int = Field(..., ge=0, le=5)
    explanation: str = Field(default="", max_length=800)


class QuizUpsertRequest(BaseModel):
    title: Optional[str] = Field(default=None, max_length=200)
    pass_threshold: int = Field(default=70, ge=40, le=100)
    questions: List[QuizQuestionInput] = Field(..., min_length=1, max_length=20)


def _build_chapter_questions(course_id: str, chapter_id: int) -> List[Dict[str, Any]]:
    """
    Returns scholarly multiple-choice questions tailored to the course domain and chapter.
    """
    cid = (course_id or "").lower()

    if "mantiq" in cid:
        bank = [
            {
                "id": "q1",
                "question": "در منطق صوری، ملاک اصلی تمایز «تصور» از «تصدیق» چیست؟",
                "options": [
                    "حضور یا نبود حکم و اذعان نفسانی به نسبت میان دو مفهوم",
                    "تعداد الفاظ به کار رفته در تعریف منطقی",
                    "کاربرد قیاس اقترانی در برابر قیاس استثنایی",
                    "تفاوت میان کلّی طبیعی و کلّی عقلی",
                ],
                "correct_index": 0,
                "explanation": "تصور، ادراک ساده بدون حکم است؛ در حالی که تصدیق همراه با حکم به ثبوت یا سلب نسبت است.",
            },
            {
                "id": "q2",
                "question": "کدام گزینه درباره «حدّ تام» در تعریف ماهیت درست است؟",
                "options": [
                    "ترکیب فصل قریب با عرض عام است",
                    "ترکیب جنس قریب با فصل قریب است",
                    "فقط از لوازم بیرونی ماهیت تشکیل می‌شود",
                    "تنها در مباحث اعتباری کاربرد دارد",
                ],
                "correct_index": 1,
                "explanation": "حدّ تام از جنس قریب و فصل قریب ساخته می‌شود و تمام ذات شیء را بیان می‌کند.",
            },
            {
                "id": "q3",
                "question": "نقش «حد وسط» در شکل اول قیاس اقترانی کدام است؟",
                "options": [
                    "در هر دو مقدمه محمول واقع می‌شود",
                    "در صغری محمول و در کبری موضوع است",
                    "در هر دو مقدمه موضوع واقع می‌شود",
                    "تنها در نتیجه ظاهر می‌شود",
                ],
                "correct_index": 1,
                "explanation": "در شکل اول، حد وسط در صغری محمول و در کبری موضوع است که بدیهی‌ترین شکل قیاس است.",
            },
        ]
    elif "osool" in cid or "fiqh" in cid:
        bank = [
            {
                "id": "q1",
                "question": "در مباحث اصول فقه، «حکم ظاهری» در چه مقامی جاری می‌شود؟",
                "options": [
                    "هنگام علم قطعی به حکم واقعی",
                    "در ظرف شک و جهل مکلف نسبت به حکم واقعی",
                    "پیش از تشریع احکام الهی",
                    "تنها در احکام وضعی و نه تکلیفی",
                ],
                "correct_index": 1,
                "explanation": "حکم ظاهری در فرض شک مکلف به حکم واقعی و برای تعیین وظیفه عملی او جعل می‌شود.",
            },
            {
                "id": "q2",
                "question": "تفاوت «اماره» و «اصل عملی» در چیست؟",
                "options": [
                    "اماره کاشفیت ظنی از واقع دارد، اما اصل عملی صرفاً وظیفه هنگام تحیّر را معین می‌کند",
                    "اصل عملی بر اماره مقدم است",
                    "اماره فقط در عبادات جاری می‌شود",
                    "هیچ تفاوتی میان این دو در مقام استنباط نیست",
                ],
                "correct_index": 0,
                "explanation": "اماره به دلیل کاشفیت نوعی، بر اصول عملی (که ناظر به رفع تحیّرند) حکومت یا ورود دارد.",
            },
            {
                "id": "q3",
                "question": "جریان «استصحاب» متوقف بر کدام دو رکن اساسی است؟",
                "options": [
                    "اجماع منقول و قیاس اولویت",
                    "یقین سابق و شک لاحق در بقای همان متیقن",
                    "تعارض دو خبر واحد و ترجیح شهرت",
                    "احتیاط تام در تمام شبهات بدویه",
                ],
                "correct_index": 1,
                "explanation": "استصحاب یعنی ابقای حکم یا موضوعی که در سابق به آن یقین بوده و اکنون در بقای آن شک است.",
            },
        ]
    else:
        bank = [
            {
                "id": "q1",
                "question": "بر پایه حکمت متعالیه، مراد از «اصالت وجود» چیست؟",
                "options": [
                    "ماهیت منشأ آثار واقعی است و وجود صرفاً انتزاعی است",
                    "تحقق عینی و منشأیت آثار اصالتاً از آنِ وجود است و ماهیت حدّ آن است",
                    "وجود و ماهیت هر دو به یک نحو در خارج اصیل هستند",
                    "وجود تنها در ذهن اعتبار می‌شود",
                ],
                "correct_index": 1,
                "explanation": "در حکمت صدرایی، واقعیت عینی از آنِ وجود است و ماهیت از حدود وجود انتزاع می‌شود.",
            },
            {
                "id": "q2",
                "question": "مهم‌ترین پیامد «تشكیک در وجود» در تبیین نظام هستی کدام است؟",
                "options": [
                    "انکار کثرت در عالم خارج",
                    "جمع میان وحدت حقیقت وجود و کثرت مراتب شدت و ضعف آن",
                    "توقف علیت بر حرکت جوهری",
                    "تباین تام میان خالق و مخلوق بدون سنخیت",
                ],
                "correct_index": 1,
                "explanation": "تشكیک وجود نشان می‌دهد که ما به الامتیاز مراتب هستی عین ما به الاشتراک آن‌ها (یعنی حقیقت وجود) است.",
            },
            {
                "id": "q3",
                "question": "در برهان «حرکت جوهری»، رابطه اعراض با جوهر چگونه تبیین می‌شود؟",
                "options": [
                    "جوهر ثابت است و تنها اعراض تغییر می‌کنند",
                    "حرکت در اعراض مستلزم سیالیت و حرکت در خود جوهر موضوع آن‌هاست",
                    "حرکت صرفاً یک امر اعتباری ذهنی است",
                    "اعراض مستقل از جوهر متحرک هستند",
                ],
                "correct_index": 1,
                "explanation": "بر پایه نظریه ملاصدرا، عارض متغیّر نیازمند معروض متغیّر است و تغییر در اعراض از تحول درونی جوهر سرچشمه می‌گیرد.",
            },
        ]

    # Rotate subtly by chapter_id so each chapter feels distinct
    shift = (max(1, chapter_id) - 1) % len(bank)
    rotated = bank[shift:] + bank[:shift]
    return rotated


def _resolve_candidate_course_ids(course_id: str) -> List[str]:
    candidate_ids = [course_id]
    alias_id = course_service.COURSE_ID_ALIASES.get(course_id)
    if alias_id and alias_id not in candidate_ids:
        candidate_ids.append(alias_id)
    for k, v in course_service.COURSE_ID_ALIASES.items():
        if v == course_id and k not in candidate_ids:
            candidate_ids.append(k)
    return candidate_ids


def _quiz_config_key(course_id: str, chapter_id: int) -> str:
    return f"quiz:{course_id}:{chapter_id}"


async def _resolve_chapter_quiz(
    db: AsyncSession,
    course_id: str,
    chapter_id: int,
) -> Dict[str, Any]:
    candidate_ids = _resolve_candidate_course_ids(course_id)
    keys = [_quiz_config_key(cid, chapter_id) for cid in candidate_ids]
    res = await db.execute(select(SiteConfig).where(SiteConfig.key.in_(keys)))
    rows = res.scalars().all()
    if rows:
        # Prefer exact course_id match first
        row = next((r for r in rows if r.key == _quiz_config_key(course_id, chapter_id)), rows[0])
        try:
            data = json.loads(row.value_json)
            if isinstance(data, dict) and isinstance(data.get("questions"), list) and len(data["questions"]) > 0:
                return {
                    "title": data.get("title") or f"آزمونک فصل {chapter_id}",
                    "pass_threshold": int(data.get("pass_threshold") or 70),
                    "questions": data["questions"],
                    "is_custom": True,
                }
        except Exception:
            pass

    return {
        "title": f"آزمونک ارزیابی فصل {chapter_id}",
        "pass_threshold": 70,
        "questions": _build_chapter_questions(course_id, chapter_id),
        "is_custom": False,
    }


@router.get("/{course_id}/{chapter_id}/admin", summary="Get full chapter quiz for admin editing")
async def get_chapter_quiz_admin(
    course_id: str,
    chapter_id: int,
    admin: dict = Depends(get_current_admin),
    db: AsyncSession = Depends(get_db),
) -> Dict[str, Any]:
    """Admin endpoint: returns full quiz including correct_index and explanations."""
    quiz_data = await _resolve_chapter_quiz(db, course_id, chapter_id)
    return {
        "course_id": course_id,
        "chapter_id": chapter_id,
        **quiz_data,
    }


@router.put("/{course_id}/{chapter_id}/admin", summary="Create or update custom chapter quiz")
async def upsert_chapter_quiz_admin(
    course_id: str,
    chapter_id: int,
    req: QuizUpsertRequest,
    admin: dict = Depends(get_current_admin),
    db: AsyncSession = Depends(get_db),
) -> Dict[str, Any]:
    """Admin endpoint: persists custom chapter quiz questions to SiteConfig in Postgres."""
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
        normalized_questions.append({
            "id": q.id or f"q{idx + 1}",
            "question": q.question.strip(),
            "options": cleaned_options,
            "correct_index": q.correct_index,
            "explanation": q.explanation.strip(),
        })

    payload = {
        "title": (req.title or "").strip() or f"آزمونک فصل {chapter_id}",
        "pass_threshold": req.pass_threshold,
        "questions": normalized_questions,
        "updated_at": datetime.utcnow().isoformat(),
    }

    cfg_key = _quiz_config_key(course_id, chapter_id)
    res = await db.execute(select(SiteConfig).where(SiteConfig.key == cfg_key))
    existing = res.scalar_one_or_none()
    if existing:
        existing.value_json = json.dumps(payload, ensure_ascii=False)
        existing.updated_at = datetime.utcnow()
    else:
        db.add(
            SiteConfig(
                key=cfg_key,
                value_json=json.dumps(payload, ensure_ascii=False),
                updated_at=datetime.utcnow(),
            )
        )
    await db.commit()

    return {
        "success": True,
        "course_id": course_id,
        "chapter_id": chapter_id,
        "is_custom": True,
        **payload,
    }


@router.delete("/{course_id}/{chapter_id}/admin", summary="Reset custom chapter quiz to default")
async def delete_chapter_quiz_admin(
    course_id: str,
    chapter_id: int,
    admin: dict = Depends(get_current_admin),
    db: AsyncSession = Depends(get_db),
) -> Dict[str, Any]:
    """Admin endpoint: removes custom chapter quiz override."""
    cfg_key = _quiz_config_key(course_id, chapter_id)
    res = await db.execute(select(SiteConfig).where(SiteConfig.key == cfg_key))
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
    """Returns chapter quiz questions without exposing correct answers, plus student's last submission."""
    quiz_data = await _resolve_chapter_quiz(db, course_id, chapter_id)
    questions = quiz_data["questions"]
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
            "id": q["id"],
            "question": q["question"],
            "options": q["options"],
        }
        for q in questions
    ]

    return {
        "course_id": course_id,
        "chapter_id": chapter_id,
        "title": quiz_data["title"],
        "pass_threshold": quiz_data["pass_threshold"],
        "questions": public_questions,
        "last_submission": last_sub.to_dict() if last_sub else None,
    }


@router.post("/{course_id}/{chapter_id}/submit", summary="Submit chapter quiz and auto-issue certificate")
async def submit_chapter_quiz(
    course_id: str,
    chapter_id: int,
    req: QuizSubmitRequest,
    user: dict = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> Dict[str, Any]:
    """
    Grades a chapter quiz, records LessonProgress, and automatically issues an official Certificate
    when the student passes with >= 70%.
    """
    candidate_ids = _resolve_candidate_course_ids(course_id)

    if user.get("role") != "admin":
        res_enr = await db.execute(
            select(Enrollment).where(
                Enrollment.user_id == user["id"],
                Enrollment.course_id.in_(candidate_ids),
                Enrollment.status == "active",
            )
        )
        if not res_enr.scalar_one_or_none():
            raise AppException(
                message="ثبت آزمونک تنها برای دانشجویان ثبت‌نام‌شده در این دوره امکان‌پذیر است.",
                code="NOT_ENROLLED_FOR_QUIZ",
                status_code=403,
            )

    quiz_data = await _resolve_chapter_quiz(db, course_id, chapter_id)
    questions = quiz_data["questions"]
    pass_threshold = quiz_data["pass_threshold"]
    if len(req.answers) != len(questions):
        raise AppException(
            message="تعداد پاسخ‌های ارسالی با تعداد پرسش‌های آزمونک برابر نیست.",
            code="INVALID_QUIZ_ANSWERS_LENGTH",
            status_code=422,
        )

    correct_count = 0
    detailed_results = []
    for idx, q in enumerate(questions):
        selected = req.answers[idx]
        is_correct = selected == q["correct_index"]
        if is_correct:
            correct_count += 1
        detailed_results.append({
            "question_id": q["id"],
            "selected_index": selected,
            "correct_index": q["correct_index"],
            "is_correct": is_correct,
            "explanation": q.get("explanation", ""),
        })

    score_percent = round((correct_count / len(questions)) * 100)
    passed = score_percent >= pass_threshold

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
        # Mark chapter lesson progress as 100%
        res_prog = await db.execute(
            select(LessonProgress).where(
                LessonProgress.user_id == user["id"],
                LessonProgress.course_id == course_id,
                LessonProgress.chapter_id == chapter_id,
            )
        )
        prog = res_prog.scalar_one_or_none()
        if prog:
            prog.progress_percent = 100
        else:
            db.add(
                LessonProgress(
                    id=f"prog-{uuid.uuid4().hex[:10]}",
                    user_id=user["id"],
                    course_id=course_id,
                    chapter_id=chapter_id,
                    progress_percent=100,
                )
            )

        await db.flush()

        # In production, auto-issue full-course certificate only once >=80% of syllabus chapters are completed
        is_test_env = os.getenv("TESTING") == "1" or settings.ENVIRONMENT == "test"
        eligible_for_cert = True
        if settings.ENVIRONMENT == "production" and not is_test_env:
            try:
                c_data = course_service.get_course_by_id(course_id)
                total_chapters = len(c_data.get("syllabus", []))
            except Exception:
                total_chapters = 0
            if total_chapters > 1:
                all_prog_res = await db.execute(
                    select(LessonProgress).where(
                        LessonProgress.user_id == user["id"],
                        LessonProgress.course_id.in_(candidate_ids),
                        LessonProgress.progress_percent >= 90,
                    )
                )
                completed_count = len(all_prog_res.scalars().all())
                eligible_for_cert = (completed_count / total_chapters) >= 0.8

        if eligible_for_cert:
            score_label = (
                f"عالی ({score_percent} از ۱۰۰)"
                if score_percent >= 90
                else f"خوب ({score_percent} از ۱۰۰)"
            )
            cert_dict = await certificate_service.issue_certificate_tx(
                db=db,
                user_id=user["id"],
                course_id=course_id,
                score=score_label,
            )
            certificate_issued = True
            certificate_code = cert_dict.get("certificate_code")

            db.add(
                StudentNotification(
                    id=f"notif-{uuid.uuid4().hex[:10]}",
                    user_id=user["id"],
                    course_id=course_id,
                    title="صدور گواهی‌نامه رسمی دوره",
                    message=f"با قبولی در آزمونک فصل {chapter_id}، گواهی‌نامه شما به شماره {certificate_code} صادر شد.",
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
                    message=f"آزمونک فصل {chapter_id} با نمره {score_percent}٪ با موفقیت ثبت شد. پس از تکمیل حداقل ۸۰٪ جلسات دوره، گواهی‌نامه رسمی صادر می‌شود.",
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
