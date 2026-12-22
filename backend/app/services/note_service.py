"""Business logic for Module 12: Private & Shared Case Notes + Note ACLs."""

from fastapi import HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.core.audit import record_audit
from app.core.encryption import decrypt_text, encrypt_text
from app.core.permissions import Role
from app.db.models import Case, CaseMember, DocumentEmbedding, Note, NotePermission, User
from app.schemas.rag_draft_report import (
    NoteAccessFlags,
    NoteCreateRequest,
    NotePermissionResponse,
    NotePermissionSetRequest,
    NoteResponse,
    NoteUpdateRequest,
)
from app.services.case_service import assert_case_access, load_case_or_404


def resolve_note_access(db: Session, note: Note, case: Case, user: User) -> NoteAccessFlags:
    """Compute effective permissions for a user on a case note (Tables 4.8 & 4.9)."""
    if user.role == Role.ADMIN.value or note.owner_id == user.user_id:
        return NoteAccessFlags(can_view=True, can_edit=True, can_share=True)

    cm = db.scalar(
        select(CaseMember).where(
            CaseMember.case_id == case.case_id,
            CaseMember.user_id == user.user_id,
        )
    )
    if cm is not None and cm.access_status == "revoked":
        return NoteAccessFlags(can_view=False, can_edit=False, can_share=False)

    explicit = db.scalar(
        select(NotePermission).where(
            NotePermission.note_id == note.note_id,
            NotePermission.user_id == user.user_id,
        )
    )
    if explicit is not None:
        return NoteAccessFlags(
            can_view=explicit.can_view,
            can_edit=explicit.can_edit,
            can_share=explicit.can_share,
        )

    if note.visibility == "shared":
        if case.owner_id == user.user_id:
            return NoteAccessFlags(can_view=True, can_edit=False, can_share=False)
        if cm is not None and cm.access_status == "active":
            return NoteAccessFlags(can_view=True, can_edit=False, can_share=False)

    return NoteAccessFlags(can_view=False, can_edit=False, can_share=False)


def to_note_response(note: Note, access: NoteAccessFlags) -> NoteResponse:
    return NoteResponse(
        note_id=note.note_id,
        case_id=note.case_id,
        owner_id=note.owner_id,
        owner_name=note.owner.name,
        title=note.title,
        note_text=decrypt_text(note.note_text) if access.can_view else "",
        visibility=note.visibility,
        created_at=note.created_at,
        updated_at=note.updated_at,
        my_permissions=access,
    )


def create_note(
    db: Session,
    *,
    case_id: int,
    user: User,
    payload: NoteCreateRequest,
    request: Request | None = None,
) -> tuple[Note, NoteAccessFlags]:
    case = assert_case_access(db, load_case_or_404(db, case_id), user)
    note = Note(
        case_id=case.case_id,
        owner_id=user.user_id,
        title=payload.title.strip(),
        note_text=encrypt_text(payload.note_text.strip()) or "",
        visibility=payload.visibility,
    )
    db.add(note)
    db.commit()

    loaded = db.scalar(
        select(Note).options(joinedload(Note.owner)).where(Note.note_id == note.note_id)
    )
    access = resolve_note_access(db, loaded, case, user)

    record_audit(
        db,
        user_id=user.user_id,
        action="NOTE_CREATED",
        resource_id=f"case:{case.case_id}/note:{loaded.note_id}",
        details=f"visibility={loaded.visibility}",
        request=request,
    )
    return loaded, access


def list_case_notes(db: Session, *, case_id: int, user: User) -> list[tuple[Note, NoteAccessFlags]]:
    case = assert_case_access(db, load_case_or_404(db, case_id), user)
    notes = db.scalars(
        select(Note)
        .options(joinedload(Note.owner))
        .where(Note.case_id == case.case_id)
        .order_by(Note.updated_at.desc())
    ).all()

    visible: list[tuple[Note, NoteAccessFlags]] = []
    for n in notes:
        access = resolve_note_access(db, n, case, user)
        if access.can_view:
            visible.append((n, access))
    return visible


def get_note_with_acl(
    db: Session,
    *,
    note_id: int,
    user: User,
    request: Request | None = None,
    action: str = "NOTE_ACCESSED",
) -> tuple[Note, NoteAccessFlags]:
    note = db.scalar(select(Note).options(joinedload(Note.owner)).where(Note.note_id == note_id))
    if note is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Note not found.")
    case = load_case_or_404(db, note.case_id)
    access = resolve_note_access(db, note, case, user)
    if not access.can_view:
        record_audit(
            db,
            user_id=user.user_id,
            action="NOTE_ACCESS_DENIED",
            resource_id=note.note_id,
            details=f"case_id={note.case_id}",
            request=request,
        )
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access Denied: cannot access note.")
    record_audit(
        db,
        user_id=user.user_id,
        action=action,
        resource_id=note.note_id,
        details=f"case_id={note.case_id}",
        request=request,
    )
    return note, access


def update_note(
    db: Session,
    *,
    note_id: int,
    user: User,
    payload: NoteUpdateRequest,
    request: Request | None = None,
) -> tuple[Note, NoteAccessFlags]:
    note = db.scalar(select(Note).options(joinedload(Note.owner)).where(Note.note_id == note_id))
    if note is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Note not found.")
    case = load_case_or_404(db, note.case_id)
    access = resolve_note_access(db, note, case, user)
    if not access.can_edit:
        record_audit(
            db,
            user_id=user.user_id,
            action="NOTE_ACCESS_DENIED",
            resource_id=note.note_id,
            details=f"case_id={note.case_id}, reason=no_edit",
            request=request,
        )
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Cannot edit this note.")

    if payload.title is not None:
        note.title = payload.title.strip()
    if payload.note_text is not None:
        note.note_text = encrypt_text(payload.note_text.strip()) or ""
    if payload.visibility is not None:
        if note.owner_id != user.user_id and user.role != Role.ADMIN.value:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Only the note owner can change visibility.",
            )
        note.visibility = payload.visibility

    db.commit()
    db.refresh(note)

    record_audit(
        db,
        user_id=user.user_id,
        action="NOTE_UPDATED",
        resource_id=note.note_id,
        details=f"visibility={note.visibility}",
        request=request,
    )
    return note, access


def delete_note(
    db: Session,
    *,
    note_id: int,
    user: User,
    request: Request | None = None,
) -> None:
    note = db.get(Note, note_id)
    if note is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Note not found.")
    case = load_case_or_404(db, note.case_id)
    if user.role != Role.ADMIN.value and user.user_id not in {note.owner_id, case.owner_id}:
        record_audit(
            db,
            user_id=user.user_id,
            action="NOTE_ACCESS_DENIED",
            resource_id=note.note_id,
            details=f"case_id={note.case_id}, reason=delete_forbidden",
            request=request,
        )
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only the note owner, case owner, or admin can delete this note.",
        )

    for emb in db.scalars(
        select(DocumentEmbedding).where(DocumentEmbedding.note_id == note.note_id)
    ).all():
        db.delete(emb)

    deleted_id = note.note_id
    case_id = note.case_id
    db.delete(note)
    db.commit()
    record_audit(
        db,
        user_id=user.user_id,
        action="NOTE_DELETED",
        resource_id=deleted_id,
        details=f"case_id={case_id}",
        request=request,
    )


def set_note_permission(
    db: Session,
    *,
    note_id: int,
    actor: User,
    payload: NotePermissionSetRequest,
    request: Request | None = None,
) -> list[NotePermissionResponse]:
    note = db.scalar(select(Note).options(joinedload(Note.owner)).where(Note.note_id == note_id))
    if note is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Note not found.")
    case = load_case_or_404(db, note.case_id)
    access = resolve_note_access(db, note, case, actor)
    if not access.can_share:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Cannot manage note permissions.")

    target = db.get(User, payload.user_id)
    if target is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Target user not found.")
    if target.user_id == note.owner_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Note owner permissions cannot be restricted.",
        )

    perm = db.scalar(
        select(NotePermission).where(
            NotePermission.note_id == note.note_id,
            NotePermission.user_id == payload.user_id,
        )
    )
    if perm is None:
        db.add(
            NotePermission(
                note_id=note.note_id,
                user_id=payload.user_id,
                can_view=payload.can_view,
                can_edit=payload.can_edit,
                can_share=payload.can_share,
            )
        )
    else:
        perm.can_view = payload.can_view
        perm.can_edit = payload.can_edit
        perm.can_share = payload.can_share

    db.commit()

    record_audit(
        db,
        user_id=actor.user_id,
        action="NOTE_PERMISSION_UPDATED",
        resource_id=f"note:{note.note_id}/user:{payload.user_id}",
        details=f"view={payload.can_view}, edit={payload.can_edit}",
        request=request,
    )
    return list_note_permissions(db, note_id=note.note_id, actor=actor)


def list_note_permissions(db: Session, *, note_id: int, actor: User) -> list[NotePermissionResponse]:
    note = db.get(Note, note_id)
    if note is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Note not found.")
    case = load_case_or_404(db, note.case_id)
    access = resolve_note_access(db, note, case, actor)
    if not access.can_share:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Cannot view note permissions.")

    rows = db.scalars(
        select(NotePermission)
        .options(joinedload(NotePermission.user))
        .where(NotePermission.note_id == note.note_id)
        .order_by(NotePermission.note_permission_id.asc())
    ).all()
    return [
        NotePermissionResponse(
            note_permission_id=r.note_permission_id,
            note_id=r.note_id,
            user_id=r.user_id,
            user_name=r.user.name,
            user_email=r.user.email,
            can_view=r.can_view,
            can_edit=r.can_edit,
            can_share=r.can_share,
            granted_at=r.granted_at,
        )
        for r in rows
    ]
