"""API v1 router aggregator."""

from fastapi import APIRouter

from app.api.v1 import (
    admin,
    knowledge,
    agents,
    auth,
    cases,
    compliance,
    consultations,
    discovery,
    documents,
    drafts,
    evidence,
    firms,
    lawyers,
    multilingual,
    notes,
    observability,
    onboarding,
    orchestrator,
    rag,
    reports,
    workflow,
)

api_router = APIRouter()
api_router.include_router(auth.router)
api_router.include_router(lawyers.router)
api_router.include_router(onboarding.router)
api_router.include_router(discovery.router)
api_router.include_router(consultations.router)
api_router.include_router(firms.router)
api_router.include_router(cases.router)
api_router.include_router(documents.router)
api_router.include_router(evidence.router)
api_router.include_router(notes.router)
api_router.include_router(rag.router)
api_router.include_router(agents.router)
api_router.include_router(orchestrator.router)
api_router.include_router(drafts.router)
api_router.include_router(reports.router)
api_router.include_router(workflow.router)
api_router.include_router(compliance.router)
api_router.include_router(observability.router)
api_router.include_router(multilingual.router)
api_router.include_router(admin.router)
api_router.include_router(knowledge.router)
