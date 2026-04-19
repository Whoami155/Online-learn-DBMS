import os
import uuid
from pathlib import Path
from typing import Optional, Tuple


ALLOWED_EXTENSIONS = frozenset(
    {
        "pdf",
        "png",
        "jpg",
        "jpeg",
        "gif",
        "webp",
        "txt",
        "doc",
        "docx",
        "zip",
        "ppt",
        "pptx",
        "xlsx",
        "xls",
        "csv",
    }
)


def allowed_upload(filename: str) -> bool:
    if not filename or "." not in filename:
        return False
    ext = filename.rsplit(".", 1)[1].lower()
    return ext in ALLOWED_EXTENSIONS


def save_upload(file_storage, upload_folder: str) -> Optional[Tuple[str, str]]:
    """Save upload; returns (stored_filename, original_filename) or None if invalid."""
    if not file_storage or not file_storage.filename:
        return None
    original = file_storage.filename.strip()
    if not allowed_upload(original):
        return None
    ext = original.rsplit(".", 1)[1].lower()
    stored = f"{uuid.uuid4().hex}.{ext}"
    Path(upload_folder).mkdir(parents=True, exist_ok=True)
    dest = os.path.join(upload_folder, stored)
    file_storage.save(dest)
    return stored, original[:255]


def delete_stored_file(upload_folder: str, stored_name: Optional[str]) -> None:
    if not stored_name:
        return
    path = os.path.join(upload_folder, stored_name)
    if os.path.isfile(path):
        os.remove(path)
