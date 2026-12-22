"""API routes for Module 12: Private & Shared Case Notes + Note ACLs."""

import re

from fastapi import APIRouter, Depends, Request, Response, status
from sqlalchemy.orm import Session

from app.core.encryption import decrypt_text
from app.core.permissions import Role, require_roles
from app.db.models import User
from app.db.session import get_db
from app.schemas.rag_draft_report import (
    NoteCreateRequest,
    NotePermissionResponse,
    NotePermissionSetRequest,
    NoteResponse,
    NoteUpdateRequest,
)
from app.services.note_service import (
    create_note,
    delete_note,
    get_note_with_acl,
    list_case_notes,
    list_note_permissions,
    set_note_permission,
    to_note_response,
    update_note,
)

router = APIRouter(prefix="/notes", tags=["Module 12: Private & Shared Case Notes"])


@router.post("/case/{case_id}", response_model=NoteResponse, status_code=status.HTTP_201_CREATED)
def add_case_note(
    case_id: int,
    payload: NoteCreateRequest,
    request: Request,
    current_user: User = Depends(require_roles(Role.ADVOCATE, Role.SENIOR, Role.JUNIOR, Role.ADMIN)),
    db: Session = Depends(get_db),
):
    note, access = create_note(db, case_id=case_id, user=current_user, payload=payload, request=request)
    return to_note_response(note, access)


@router.get("/case/{case_id}", response_model=list[NoteResponse])
def get_case_notes(
    case_id: int,
    current_user: User = Depends(require_roles(Role.ADVOCATE, Role.SENIOR, Role.JUNIOR, Role.ADMIN)),
    db: Session = Depends(get_db),
):
    rows = list_case_notes(db, case_id=case_id, user=current_user)
    return [to_note_response(note, access) for note, access in rows]


@router.get("/{note_id}", response_model=NoteResponse)
def get_note_detail(
    note_id: int,
    request: Request,
    current_user: User = Depends(require_roles(Role.ADVOCATE, Role.SENIOR, Role.JUNIOR, Role.ADMIN)),
    db: Session = Depends(get_db),
):
    note, access = get_note_with_acl(db, note_id=note_id, user=current_user, request=request)
    return to_note_response(note, access)


@router.get("/{note_id}/download")
def download_note_text(
    note_id: int,
    request: Request,
    current_user: User = Depends(require_roles(Role.ADVOCATE, Role.SENIOR, Role.JUNIOR, Role.ADMIN)),
    db: Session = Depends(get_db),
):
    note, _access = get_note_with_acl(
        db, note_id=note_id, user=current_user, request=request, action="NOTE_DOWNLOADED"
    )
    plain = decrypt_text(note.note_text) or ""
    body = f"# {note.title}\nVisibility: {note.visibility}\nOwner: {note.owner.name}\n\n{plain}\n"
    slug = re.sub(r"[^A-Za-z0-9._-]+", "_", note.title).strip("_") or f"note_{note.note_id}"
    return Response(
        content=body.encode("utf-8"),
        media_type="text/plain; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{slug}.txt"'},
    )


@router.delete("/{note_id}")
def delete_note_endpoint(
    note_id: int,
    request: Request,
    current_user: User = Depends(require_roles(Role.ADVOCATE, Role.SENIOR, Role.JUNIOR, Role.ADMIN)),
    db: Session = Depends(get_db),
):
    delete_note(db, note_id=note_id, user=current_user, request=request)
    return {"status": "deleted", "note_id": note_id}


@router.patch("/{note_id}", response_model=NoteResponse)
def patch_note(
    note_id: int,
    payload: NoteUpdateRequest,
    request: Request,
    current_user: User = Depends(require_roles(Role.ADVOCATE, Role.SENIOR, Role.JUNIOR, Role.ADMIN)),
    db: Session = Depends(get_db),
):
    note, access = update_note(db, note_id=note_id, user=current_user, payload=payload, request=request)
    return to_note_response(note, access)


@router.get("/{note_id}/permissions", response_model=list[NotePermissionResponse])
def get_note_acl(
    note_id: int,
    current_user: User = Depends(require_roles(Role.ADVOCATE, Role.SENIOR, Role.JUNIOR, Role.ADMIN)),
    db: Session = Depends(get_db),
):
    return list_note_permissions(db, note_id=note_id, actor=current_user)


@router.put("/{note_id}/permissions", response_model=list[NotePermissionResponse])
def upsert_note_acl(
    note_id: int,
    payload: NotePermissionSetRequest,
    request: Request,
    current_user: User = Depends(require_roles(Role.ADVOCATE, Role.SENIOR, Role.JUNIOR, Role.ADMIN)),
    db: Session = Depends(get_db),
):
    return set_note_permission(db, note_id=note_id, actor=current_user, payload=payload, request=request)
