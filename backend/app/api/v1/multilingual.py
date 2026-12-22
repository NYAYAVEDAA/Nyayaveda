"""API routes for Module 15: Multilingual AI Support."""

from fastapi import APIRouter, Depends, Request
from sqlalchemy.orm import Session

from app.core.audit import record_audit
from app.core.permissions import get_current_user
from app.db.models import User
from app.db.session import get_db
from app.schemas.onboarding_multilingual import (
    LanguageDetectRequest,
    LanguageDetectResponse,
    TranslateRequest,
    TranslateResponse,
)
from app.services.multilingual_service import translate_legal_text
from app.services.ocr_service import detect_language

router = APIRouter(prefix="/multilingual", tags=["Module 15: Multilingual AI"])


@router.post("/detect", response_model=LanguageDetectResponse)
def detect_text_language(payload: LanguageDetectRequest):
    return LanguageDetectResponse(detected_language=detect_language(payload.text))


@router.post("/translate", response_model=TranslateResponse)
def translate_text(
    payload: TranslateRequest,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    res = translate_legal_text(payload)
    record_audit(
        db,
        user_id=current_user.user_id,
        action="MULTILINGUAL_TRANSLATE",
        resource_id=f"{res.source_language}->{res.target_language}",
        details=f"engine={res.engine_source}",
        request=request,
    )
    return res
