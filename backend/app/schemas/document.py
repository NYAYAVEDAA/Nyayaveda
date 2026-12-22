"""Pydantic schemas for Module 7: Legal Document Upload, OCR & Document Permissions."""

from datetime import datetime

from pydantic import BaseModel, ConfigDict, EmailStr, Field


class DocumentAccessFlags(BaseModel):
    can_view: bool = True
    can_download: bool = True
    can_edit: bool = False
    can_share: bool = False


class DocumentPermissionSetRequest(BaseModel):
    user_id: int
    can_view: bool = True
    can_download: bool = True
    can_edit: bool = False
    can_share: bool = False


class DocumentPermissionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    permission_id: int
    document_id: int
    user_id: int
    user_name: str
    user_email: EmailStr
    can_view: bool
    can_download: bool
    can_edit: bool
    can_share: bool
    granted_at: datetime


class DocumentTextUpdateRequest(BaseModel):
    extracted_text: str = Field(min_length=1, max_length=500000)
    language: str | None = Field(default=None, max_length=80)
    change_summary: str | None = Field(default=None, max_length=255)
    expected_revision: int | None = Field(default=None, ge=1)


class DocumentOCRReviewRequest(BaseModel):
    action: str = Field(default="save_correction", max_length=40)  # save_correction | approve | reject | mark_unreadable | restore_raw
    extracted_text: str | None = Field(default=None, max_length=500000)
    review_status: str | None = Field(default=None, max_length=40)
    language: str | None = Field(default=None, max_length=80)
    change_summary: str | None = Field(default=None, max_length=255)
    expected_revision: int | None = Field(default=None, ge=1)
    reindex: bool = True


class DocumentResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    document_id: int
    case_id: int
    owner_id: int
    owner_name: str
    file_name: str
    type: str
    language: str
    status: str
    ocr_engine: str | None = None
    page_count: int
    extracted_text: str | None = None
    uploaded_at: datetime
    my_permissions: DocumentAccessFlags
