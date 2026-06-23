from __future__ import annotations

from time import monotonic
from uuid import uuid4

from dataclasses import dataclass

from app.services.roster_import_service import RosterImportPreview


PREVIEW_TTL_SECONDS = 30 * 60
@dataclass
class StoredImportPreview:
    filename: str
    preview: RosterImportPreview


_PREVIEWS: dict[str, tuple[float, StoredImportPreview]] = {}


def save_preview(preview: RosterImportPreview, *, filename: str = "") -> str:
    cleanup_expired_previews()
    token = uuid4().hex
    _PREVIEWS[token] = (monotonic(), StoredImportPreview(filename=filename, preview=preview))
    return token


def get_preview(token: str) -> StoredImportPreview | None:
    cleanup_expired_previews()
    item = _PREVIEWS.get(token)
    if item is None:
        return None
    return item[1]


def pop_preview(token: str) -> StoredImportPreview | None:
    cleanup_expired_previews()
    item = _PREVIEWS.pop(token, None)
    if item is None:
        return None
    return item[1]


def cleanup_expired_previews() -> None:
    now = monotonic()
    expired = [token for token, (created_at, _) in _PREVIEWS.items() if now - created_at > PREVIEW_TTL_SECONDS]
    for token in expired:
        _PREVIEWS.pop(token, None)
