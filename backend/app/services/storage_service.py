"""Private local file storage service with path-traversal and MIME checks."""

import uuid
from pathlib import Path

from fastapi import UploadFile

from app.core.config import get_settings
from app.core.exceptions import BadRequestError, NotFoundError

ALLOWED_EXTENSIONS: dict[str, tuple[bytes, ...]] = {
    ".pdf": (b"%PDF-",),
    ".png": (b"\x89PNG\r\n\x1a\n",),
    ".jpg": (b"\xff\xd8\xff",),
    ".jpeg": (b"\xff\xd8\xff",),
}

ALLOWED_CONTENT_TYPES = {
    "application/pdf",
    "image/png",
    "image/jpeg",
    "image/jpg",
}


def _validate_magic_bytes(ext: str, content: bytes) -> None:
    signatures = ALLOWED_EXTENSIONS.get(ext)
    if signatures is None:
        raise BadRequestError("Unsupported document extension. Allowed: .pdf, .png, .jpg, .jpeg")
    if not any(content.startswith(sig) for sig in signatures):
        raise BadRequestError("Uploaded file content does not match its declared file type")


async def save_private_upload(
    upload: UploadFile,
    *,
    category: str,
    owner_scope_id: int,
) -> str:
    """Validate and save an uploaded file outside any static-served directory.

    Returns the relative path under PRIVATE_STORAGE_DIR.
    """
    settings = get_settings()
    filename = upload.filename or ""
    ext = Path(filename).suffix.lower()
    if ext not in ALLOWED_EXTENSIONS:
        raise BadRequestError("Unsupported file type. Allowed: .pdf, .png, .jpg, .jpeg")

    if upload.content_type and upload.content_type.lower() not in ALLOWED_CONTENT_TYPES:
        raise BadRequestError("Unsupported Content-Type for document upload")

    content = await upload.read(settings.max_upload_size_bytes + 1)
    if len(content) == 0:
        raise BadRequestError("Uploaded file is empty")
    if len(content) > settings.max_upload_size_bytes:
        raise BadRequestError(
            f"File exceeds maximum allowed size of {settings.max_upload_size_bytes} bytes"
        )

    _validate_magic_bytes(ext, content)

    safe_category = "".join(ch for ch in category if ch.isalnum() or ch in ("_", "-"))
    if not safe_category:
        raise BadRequestError("Invalid storage category")

    storage_root = settings.resolved_private_storage_dir
    target_dir = (storage_root / safe_category / str(owner_scope_id)).resolve()
    if not target_dir.is_relative_to(storage_root):
        raise BadRequestError("Invalid storage path")

    target_dir.mkdir(parents=True, exist_ok=True)
    safe_name = f"{uuid.uuid4().hex}{ext}"
    target_file = (target_dir / safe_name).resolve()
    if not target_file.is_relative_to(storage_root):
        raise BadRequestError("Invalid storage target")

    target_file.write_bytes(content)
    return str(target_file.relative_to(storage_root))


def resolve_private_file_path(relative_path: str) -> Path:
    """Resolve a stored relative path strictly inside PRIVATE_STORAGE_DIR."""
    settings = get_settings()
    storage_root = settings.resolved_private_storage_dir
    candidate = (storage_root / relative_path).resolve()
    if not candidate.is_relative_to(storage_root) or not candidate.is_file():
        raise NotFoundError("Document file not found")
    return candidate
