"""API routes for Module 3: Public Lawyer Discovery & AI Matching."""

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.schemas.discovery import LawyerDiscoveryRequest, LawyerDiscoveryResponse
from app.services.matching_service import discover_and_match_lawyers

router = APIRouter(prefix="/discovery", tags=["Module 3: Public Lawyer Discovery & AI Matching"])


@router.post("/match", response_model=LawyerDiscoveryResponse)
def match_lawyers_endpoint(
    payload: LawyerDiscoveryRequest,
    db: Session = Depends(get_db),
):
    """Classify a legal problem (with/without login) and return ranked verified lawyers."""
    return discover_and_match_lawyers(db, payload)
