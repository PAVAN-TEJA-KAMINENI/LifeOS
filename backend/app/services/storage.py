"""Private file storage abstraction and local development adapter."""

from __future__ import annotations

import hashlib
import os
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol
from uuid import uuid4

from app.core.errors import AppError

ALLOWED_MIME_TYPES: dict[str, str] = {
    "application/pdf": ".pdf",
    "image/png": ".png",
    "image/jpeg": ".jpg",
    "text/plain": ".txt",
}

_SIGNATURES: dict[str, tuple[bytes, ...]] = {
    "application/pdf": (b"%PDF-",),
    "image/png": (b"\x89PNG\r\n\x1a\n",),
    "image/jpeg": (b"\xff\xd8\xff",),
}


@dataclass(frozen=True)
class StoredFile:
    storage_key: str
    original_filename: str
    mime_type: str
    size_bytes: int
    sha256: str


class StorageAdapter(Protocol):
    def save(
        self,
        *,
        data: bytes,
        original_filename: str,
        declared_mime_type: str,
        max_bytes: int,
    ) -> StoredFile: ...

    def read(self, storage_key: str) -> bytes: ...

    def delete(self, storage_key: str) -> None: ...


def sanitize_filename(filename: str) -> str:
    """Strip directory components and bound length without trusting client input."""
    base = Path(filename.replace("\\", "/")).name.strip()
    if not base or base in {".", ".."}:
        return "document"
    cleaned = "".join(ch for ch in base if ch.isprintable() and ch not in {"/", "\\", "\x00"})
    return cleaned[:255] or "document"


def validate_file_content(data: bytes, declared_mime_type: str, max_bytes: int) -> str:
    """Validate non-empty size, allowlisted MIME type, and basic file signatures."""
    mime = declared_mime_type.split(";", 1)[0].strip().lower()
    if mime not in ALLOWED_MIME_TYPES:
        raise AppError(
            "unsupported_file_type",
            f"File type '{mime or 'unknown'}' is not supported.",
            status_code=422,
            details={"allowed": sorted(ALLOWED_MIME_TYPES)},
        )
    if not data:
        raise AppError("empty_file", "Uploaded file is empty.", status_code=422)
    if len(data) > max_bytes:
        raise AppError(
            "file_too_large",
            f"File exceeds the maximum allowed size of {max_bytes} bytes.",
            status_code=422,
        )
    expected_prefixes = _SIGNATURES.get(mime)
    if expected_prefixes is not None:
        if not any(data.startswith(prefix) for prefix in expected_prefixes):
            raise AppError(
                "file_signature_mismatch",
                "File content does not match the declared MIME type.",
                status_code=422,
            )
    else:
        # text/plain: reject null bytes and require valid UTF-8.
        if b"\x00" in data:
            raise AppError(
                "file_signature_mismatch",
                "Plain text file contains binary null bytes.",
                status_code=422,
            )
        try:
            data.decode("utf-8")
        except UnicodeDecodeError as exc:
            raise AppError(
                "file_signature_mismatch",
                "Plain text file must be valid UTF-8.",
                status_code=422,
            ) from exc
    return mime


class LocalStorageAdapter:
    """Private filesystem storage keyed by random UUIDs, never exposed publicly."""

    def __init__(self, root: str | Path) -> None:
        self.root = Path(root).resolve()
        self.root.mkdir(parents=True, exist_ok=True)

    def _resolve_key(self, storage_key: str) -> Path:
        if not storage_key or "/" in storage_key or "\\" in storage_key or ".." in storage_key:
            raise AppError("invalid_storage_key", "Invalid storage key.", status_code=400)
        target = (self.root / storage_key).resolve()
        if target.parent != self.root:
            raise AppError("invalid_storage_key", "Invalid storage key path.", status_code=400)
        return target

    def save(
        self,
        *,
        data: bytes,
        original_filename: str,
        declared_mime_type: str,
        max_bytes: int,
    ) -> StoredFile:
        mime = validate_file_content(data, declared_mime_type, max_bytes)
        safe_name = sanitize_filename(original_filename)
        key = f"{uuid4().hex}{ALLOWED_MIME_TYPES[mime]}"
        target = self._resolve_key(key)
        temp_target = target.with_suffix(target.suffix + ".tmp")
        with open(temp_target, "wb") as handle:
            handle.write(data)
        os.replace(temp_target, target)
        digest = hashlib.sha256(data).hexdigest()
        return StoredFile(
            storage_key=key,
            original_filename=safe_name,
            mime_type=mime,
            size_bytes=len(data),
            sha256=digest,
        )

    def read(self, storage_key: str) -> bytes:
        target = self._resolve_key(storage_key)
        if not target.is_file():
            raise AppError("file_not_found", "Stored file is unavailable.", status_code=404)
        return target.read_bytes()

    def delete(self, storage_key: str) -> None:
        target = self._resolve_key(storage_key)
        if target.is_file():
            target.unlink()
