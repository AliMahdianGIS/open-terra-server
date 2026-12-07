"""Zips received through tusd (P3.2), which makes large uploads resumable.

tusd keeps each upload in ``TUS_UPLOAD_DIR`` as two files: ``<id>`` (the data) and
``<id>.info`` (JSON with its size and metadata).

Django sees an upload twice: tusd's pre-create hook asks whether to accept it
(``check_new_upload``), and publishing a layer takes it out of tusd's folder
(``take_upload``). Hooks only accept or refuse; whether an upload is complete is read from
disk, so a forged hook call can't make Django use a partial file.
"""

from __future__ import annotations

import json
import re
import shutil
from pathlib import Path

from django.conf import settings

from apps.conversion.runner import ConversionError

# tusd's file store makes hex IDs; this also allows the IDs other stores make, but never a
# path separator or a dot.
ID_PATTERN = r"^[A-Za-z0-9_-]{1,128}$"


class UploadError(ConversionError):
    """An upload is unknown, unfinished or not allowed."""


def check_new_upload(upload: dict) -> tuple[int, str] | None:
    """Why tusd must refuse an upload it is about to create (HTTP status and message), or
    None to accept it. ``upload`` is the hook event's ``Upload`` object."""
    # Authentication and quotas join here once users exist (P2.5, P7).
    if upload.get("SizeIsDeferred"):
        return 400, "Uploads must give their size when they start."
    if upload.get("IsPartial") or upload.get("IsFinal"):
        return 400, "Partial (concatenated) uploads are not supported."
    if int(upload.get("Size") or 0) > settings.UPLOAD_MAX_BYTES:
        limit = settings.UPLOAD_MAX_BYTES / 1024**3
        return 413, f"The file is larger than the upload limit ({limit:.1f} GB)."
    if not _is_zip_name((upload.get("MetaData") or {}).get("filename")):
        return 400, "Upload a .zip file."
    return None


def take_upload(upload_id: str, target: Path) -> None:
    """Move the finished upload with this ID to ``target``. Raises UploadError if it is
    unknown, not complete yet or not a zip."""
    if not re.match(ID_PATTERN, upload_id):
        raise UploadError(f"{upload_id!r} is not an upload ID.")
    root = Path(settings.TUS_UPLOAD_DIR)
    data, info_path = root / upload_id, root / f"{upload_id}.info"
    try:
        info = json.loads(info_path.read_text(encoding="utf-8"))
        received = data.stat().st_size
    except (OSError, ValueError) as exc:
        raise UploadError(f"Upload {upload_id} was not found.") from exc
    if info.get("SizeIsDeferred") or info.get("IsPartial") or received != info.get("Size"):
        raise UploadError(f"Upload {upload_id} is not finished yet.")
    if not _is_zip_name((info.get("MetaData") or {}).get("filename")):
        raise UploadError(f"Upload {upload_id} is not a .zip file.")
    try:
        shutil.move(data, target)
    except FileNotFoundError as exc:  # taken by another request just now
        raise UploadError(f"Upload {upload_id} was not found.") from exc
    info_path.unlink(missing_ok=True)


def _is_zip_name(name: object) -> bool:
    return isinstance(name, str) and name.lower().endswith(".zip")
