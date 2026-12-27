"""
Certificate Issuance and Verification Service.
Enforces strict DB-only academic completion (ALL lessons >= 90% AND all course quizzes passed).
Generates unpredictable cryptographic certificate codes (96 bits entropy).
"""
import secrets
import uuid
from datetime import datetime
from typing import Any, Dict, List, Optional, Tuple

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from backend.app.models.models import (
    Certificate,
    Course,
    Lesson,
    LessonProgress,
    Quiz,
    QuizSubmission,
    User,
)
from backend.app.services.course_service import course_service


_FA_DIGITS = str.maketrans("0123456789", "۰۱۲۳۴۵۶۷۸۹")


def _server_score_label(avg_quiz_score: Optional[float]) -> str:
    if avg_quiz_score is None:
        return "تکمیل کامل دوره (۱۰۰٪)"
    rounded = int(round(avg_quiz_score))
    fa_num = str(rounded).translate(_FA_DIGITS)
    if rounded >= 90:
        return f"عالی ({fa_num} از ۱۰۰)"
    if rounded >= 80:
        return f"بسیار خوب ({fa_num} از ۱۰۰)"
    if rounded >= 70:
        return f"خوب ({fa_num} از ۱۰۰)"
    return f"قبول ({fa_num} از ۱۰۰)"


class CertificateService:
    async def evaluate_eligibility_tx(
        self,
        db: AsyncSession,
        user_id: str,
        course_id: str,
    ) -> Dict[str, Any]:
        """
        Evaluates strict certificate eligibility exclusively from database records.
        Never swallows exceptions or falls back to zero chapters.
        """
        candidate_ids = sorted(course_service.resolve_course_alias_ids(course_id))
        if not candidate_ids:
            return {"eligible": False, "reason": "دوره معتبر نیست.", "score_label": None}

        les_res = await db.execute(
            select(Lesson.session_number).where(Lesson.course_id.in_(candidate_ids))
        )
        required_sessions = {int(n) for n in les_res.scalars().all()}
        if not required_sessions:
            return {
                "eligible": False,
                "reason": "این دوره هنوز هیچ جلسه ثبت‌شده‌ای در پایگاه داده ندارد.",
                "score_label": None,
            }

        prog_res = await db.execute(
            select(LessonProgress).where(
                LessonProgress.user_id == user_id,
                LessonProgress.course_id.in_(candidate_ids),
                LessonProgress.progress_percent >= 90,
            )
        )
        completed_sessions = {int(p.chapter_id) for p in prog_res.scalars().all()}
        missing_sessions = sorted(required_sessions - completed_sessions)
        if missing_sessions:
            return {
                "eligible": False,
                "reason": f"برای دریافت گواهی باید همه جلسات دوره حداقل ۹۰٪ مشاهده شوند ({len(completed_sessions)} از {len(required_sessions)} جلسه تکمیل شده است).",
                "score_label": None,
                "completed_sessions": len(completed_sessions),
                "total_sessions": len(required_sessions),
            }

        quiz_res = await db.execute(
            select(Quiz)
            .options(selectinload(Quiz.questions))
            .where(Quiz.course_id.in_(candidate_ids))
        )
        active_quizzes = [
            q for q in quiz_res.scalars().all()
            if q.questions and int(q.chapter_id) in required_sessions
        ]
        avg_quiz_score: Optional[float] = None
        if active_quizzes:
            required_chapters = {int(q.chapter_id) for q in active_quizzes}
            sub_res = await db.execute(
                select(QuizSubmission).where(
                    QuizSubmission.user_id == user_id,
                    QuizSubmission.course_id.in_(candidate_ids),
                    QuizSubmission.passed == True,
                )
            )
            best_by_chapter: Dict[int, int] = {}
            for sub in sub_res.scalars().all():
                ch = int(sub.chapter_id)
                best_by_chapter[ch] = max(best_by_chapter.get(ch, 0), int(sub.score_percent))

            unpassed = sorted(required_chapters - set(best_by_chapter.keys()))
            if unpassed:
                return {
                    "eligible": False,
                    "reason": "برای دریافت گواهی باید در همه آزمونک‌های این دوره نمره قبولی کسب کنید.",
                    "score_label": None,
                }
            scores = [best_by_chapter[ch] for ch in required_chapters]
            avg_quiz_score = sum(scores) / len(scores)

        return {
            "eligible": True,
            "reason": None,
            "score_label": _server_score_label(avg_quiz_score),
            "completed_sessions": len(required_sessions),
            "total_sessions": len(required_sessions),
        }

    async def issue_certificate_tx(
        self,
        db: AsyncSession,
        user_id: str,
        course_id: str,
        score: str = "تکمیل کامل دوره (۱۰۰٪)",
    ) -> Dict[str, Any]:
        """Issues a unique certificate with a cryptographically random non-guessable code."""
        candidate_ids = sorted(course_service.resolve_course_alias_ids(course_id))
        res = await db.execute(
            select(Certificate).where(
                Certificate.user_id == user_id,
                Certificate.course_id.in_(candidate_ids or [course_id]),
            )
        )
        existing = res.scalar_one_or_none()
        if existing:
            return existing.to_dict()

        cert_id = f"cert-{uuid.uuid4().hex[:8]}"
        jalali_year = datetime.utcnow().year - 621
        cert_code = f"ZAN-CERT-{jalali_year}-{secrets.token_hex(12).upper()}"

        new_cert = Certificate(
            id=cert_id,
            user_id=user_id,
            course_id=course_id,
            certificate_code=cert_code,
            score=score,
            issued_at=datetime.utcnow(),
        )
        try:
            async with db.begin_nested():
                db.add(new_cert)
                await db.flush()
        except IntegrityError:
            res_retry = await db.execute(
                select(Certificate).where(
                    Certificate.user_id == user_id,
                    Certificate.course_id.in_(candidate_ids or [course_id]),
                )
            )
            existing_retry = res_retry.scalar_one_or_none()
            if existing_retry:
                return existing_retry.to_dict()
            raise

        return new_cert.to_dict()

    async def issue_if_eligible_tx(
        self,
        db: AsyncSession,
        user_id: str,
        course_id: str,
    ) -> Tuple[bool, Optional[Dict[str, Any]], Optional[str]]:
        """Atomically checks DB eligibility and issues the certificate only when fully qualified."""
        check = await self.evaluate_eligibility_tx(db=db, user_id=user_id, course_id=course_id)
        if not check["eligible"]:
            return False, None, check["reason"]
        cert = await self.issue_certificate_tx(
            db=db,
            user_id=user_id,
            course_id=course_id,
            score=check["score_label"],
        )
        return True, cert, None

    async def verify_certificate_tx(
        self,
        db: AsyncSession,
        certificate_code: str,
    ) -> Dict[str, Any]:
        """Verifies the authenticity of a certificate using its unique code."""
        code_clean = (certificate_code or "").strip()
        if not code_clean:
            return {
                "valid": False,
                "message": "کد استعلام گواهینامه ارائه نشده است.",
            }

        stmt = select(Certificate).where(Certificate.certificate_code == code_clean)
        res = await db.execute(stmt)
        cert = res.scalar_one_or_none()
        if not cert:
            return {
                "valid": False,
                "message": "گواهینامه مورد نظر با این کد در سامانه حیات یافت نشد.",
            }

        user_res = await db.execute(select(User).where(User.id == cert.user_id))
        user = user_res.scalar_one_or_none()

        course_res = await db.execute(select(Course).where(Course.id == cert.course_id))
        course = course_res.scalar_one_or_none()
        course_title = course.title_fa if (course and course.title_fa) else cert.course_id

        is_in_progress = str(cert.score or "").strip().startswith("در حال گذراندن")
        if is_in_progress:
            return {
                "valid": False,
                "status": "in_progress",
                "certificate_code": cert.certificate_code,
                "student_name": user.full_name if (user and user.full_name) else "دانشجوی حیات",
                "course_title": course_title,
                "course_id": cert.course_id,
                "score": cert.score,
                "issued_at": cert.issued_at.isoformat() if cert.issued_at else "",
                "institute": "مؤسسه علمی و پژوهشی حیات (حجت الاسلام دکتر زنجیرزن حسینی)",
                "message": "این گواهی موقت است؛ دانشجو هنوز سرفصل‌های دوره را به پایان نرسانده است.",
            }

        return {
            "valid": True,
            "status": "verified",
            "certificate_code": cert.certificate_code,
            "student_name": user.full_name if (user and user.full_name) else "دانشجوی حیات",
            "course_title": course_title,
            "course_id": cert.course_id,
            "score": cert.score,
            "issued_at": cert.issued_at.isoformat() if cert.issued_at else "",
            "institute": "مؤسسه علمی و پژوهشی حیات (حجت الاسلام دکتر زنجیرزن حسینی)",
            "message": "اصالت این گواهینامه مورد تأیید رسمی است.",
        }

    async def get_certificates_for_user_tx(
        self,
        db: AsyncSession,
        user_id: str,
    ) -> List[Dict[str, Any]]:
        """Retrieves all certificates issued for a user."""
        stmt = (
            select(Certificate)
            .where(Certificate.user_id == user_id)
            .order_by(Certificate.issued_at.desc())
        )
        res = await db.execute(stmt)
        certs = res.scalars().all()
        return [c.to_dict() for c in certs]


certificate_service = CertificateService()
