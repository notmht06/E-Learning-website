# -*- coding: utf-8 -*-
"""
Certificate Issuance & Verification Endpoints (S-14 hardened).
Requires ALL course lessons >= 90% AND all course quizzes passed for EVERY role (including admin).
Never accepts client-supplied scores and never swallows exceptions to bypass completion.
"""
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.api.deps import get_current_user
from backend.app.models.database import get_db
from backend.app.services.certificate_service import certificate_service
from backend.app.services.course_service import course_service

router = APIRouter()


class CertificateIssueRequest(BaseModel):
    course_id: str = Field(..., description="Course ID to issue certificate for")
    score: Optional[str] = Field(default=None, description="Ignored; score is always computed server-side")


@router.get("/verify/{code}", summary="Verify certificate authenticity publicly")
async def verify_certificate(
    code: str,
    db: AsyncSession = Depends(get_db),
) -> Dict[str, Any]:
    """Public verification endpoint using the cryptographically random certificate code."""
    return await certificate_service.verify_certificate_tx(db=db, certificate_code=code)


@router.post("/issue", summary="Issue official course completion certificate")
async def issue_certificate(
    req: CertificateIssueRequest,
    user: dict = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> Dict[str, Any]:
    """
    Issues a certificate strictly when ALL lessons in DB are >= 90% completed AND all active
    course quizzes are passed. Applies to every role (including admin); ignores client req.score.
    """
    if not await course_service.is_user_enrolled_tx(db=db, user=user, course_id=req.course_id):
        raise HTTPException(
            status_code=403,
            detail="صدور گواهی‌نامه تنها برای دانشجویان ثبت‌نام‌شده در این دوره امکان‌پذیر است.",
        )

    issued, cert, reason = await certificate_service.issue_if_eligible_tx(
        db=db,
        user_id=user["id"],
        course_id=req.course_id,
    )
    if not issued or cert is None:
        raise HTTPException(
            status_code=400,
            detail=reason or "شرایط صدور گواهی‌نامه تکمیل نشده است.",
        )

    await db.commit()
    return cert


@router.get("/my", summary="List current student's issued certificates")
async def list_my_certificates(
    user: dict = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> List[Dict[str, Any]]:
    """Retrieves all certificates earned by the authenticated user."""
    return await certificate_service.get_certificates_for_user_tx(db=db, user_id=user["id"])
