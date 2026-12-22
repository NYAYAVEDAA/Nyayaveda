"""Uploaded file validation: safe filename sanitization, extension allowlisting, and magic-byte content checks."""

from pathlib import Path

from fastapi import HTTPException, status

_EXECUTABLE_MAGICS = (
    b"MZ",          # PE / Windows EXE / DLL
    b"\x7fELF",     # ELF binary
    b"#!",          # Shell / script shebang
    b"\xfe\xed\xfa",
    b"\xcf\xfa\xed\xfe",
)

_ACTIVE_MARKUP_MARKERS = (
    b"<script",
    b"<svg",
    b"<!doctype html",
    b"<html",
)


def validate_uploaded_file(
    *,
    filename: str | None,
    content: bytes,
    allowed_extensions: set[str],
    max_size_mb: int,
) -> tuple[str, str]:
    """Validate uploaded filename, size, executable absence, and content magic bytes.

    Returns (safe_basename, lowercase_ext).
    """
    raw_name = (filename or "").strip()
    if "\x00" in raw_name or ".." in raw_name.replace("\\", "/").split("/"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid filename.",
        )

    safe_name = Path(raw_name.replace("\\", "/")).name or "document"
    ext = Path(safe_name).suffix.lower()
    if ext not in allowed_extensions:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unsupported file type '{ext}'. Allowed: {', '.join(sorted(allowed_extensions))}",
        )

    if not content:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Uploaded file is empty.")

    if len(content) > max_size_mb * 1024 * 1024:
        raise HTTPException(
            status_code=status.HTTP_413_CONTENT_TOO_LARGE,
            detail=f"File exceeds maximum size of {max_size_mb} MB.",
        )

    if any(content.startswith(sig) for sig in _EXECUTABLE_MAGICS):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Executable or script binaries are not permitted.",
        )

    head_lower = content[:4096].lower()
    if any(marker in head_lower for marker in _ACTIVE_MARKUP_MARKERS):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Active HTML or SVG markup is not permitted in uploads.",
        )

    if ext == ".pdf":
        if b"%PDF-" not in content[:16]:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="File content does not match PDF signature.",
            )
    elif ext == ".png":
        if not content.startswith(b"\x89PNG\r\n\x1a\n"):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="File content does not match PNG signature.",
            )
    elif ext in {".jpg", ".jpeg"}:
        if not content.startswith(b"\xff\xd8\xff"):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="File content does not match JPEG signature.",
            )
    elif ext == ".docx":
        if not content.startswith(b"PK\x03\x04"):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="File content does not match DOCX archive signature.",
            )
    elif ext in {".txt", ".md"}:
        if b"\x00" in content:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Text upload contains invalid binary bytes.",
            )
        try:
            content.decode("utf-8")
        except UnicodeDecodeError as exc:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Text upload must be valid UTF-8.",
            ) from exc

    return safe_name, ext
