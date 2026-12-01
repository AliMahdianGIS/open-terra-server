"""Safe extraction of uploaded zip archives.

Guards against the usual archive attacks:

- zip slip: entries whose path leaves the target folder (``..``, absolute paths, drive letters);
- zip bombs: limits on the number of entries and the total uncompressed size, enforced on the
  bytes actually written, not only on the sizes the archive claims;
- links: symbolic-link entries are skipped.

Operating-system clutter (``__MACOSX/`` resource forks, ``.DS_Store``, ``Thumbs.db``) is
skipped too: a ``__MACOSX/._model.obj`` file would otherwise look like an OBJ part.
"""

from __future__ import annotations

import stat
import zipfile
from pathlib import Path, PurePosixPath

from .runner import ConversionError

CHUNK = 1024 * 1024
SKIPPED_DIRS = {"__MACOSX"}
SKIPPED_FILES = {".ds_store", "thumbs.db", "desktop.ini"}


class ArchiveError(ConversionError):
    """The archive is unreadable, unsafe or too large."""


def extract_zip(
    archive: Path,
    dest: Path,
    *,
    max_total_bytes: int,
    max_entries: int,
) -> int:
    """Extract ``archive`` into ``dest`` (created if missing). Returns the number of files."""
    try:
        zf = zipfile.ZipFile(archive)
    except zipfile.BadZipFile as exc:
        raise ArchiveError("The upload is not a valid zip file.") from exc

    dest.mkdir(parents=True, exist_ok=True)
    root = dest.resolve()
    written = 0
    count = 0
    with zf:
        entries = zf.infolist()
        if len(entries) > max_entries:
            raise ArchiveError(
                f"The zip has {len(entries):,} entries; at most {max_entries:,} are allowed."
            )
        if sum(e.file_size for e in entries) > max_total_bytes:
            raise ArchiveError(_too_large(max_total_bytes))
        for entry in entries:
            parts = _safe_parts(entry.filename)
            if parts is None:
                raise ArchiveError(f"The zip entry {entry.filename!r} points outside the archive.")
            if not parts or _skipped(parts) or _is_symlink(entry):
                continue
            target = root.joinpath(*parts)
            if not target.resolve().is_relative_to(root):
                raise ArchiveError(f"The zip entry {entry.filename!r} points outside the archive.")
            if entry.is_dir():
                target.mkdir(parents=True, exist_ok=True)
                continue
            target.parent.mkdir(parents=True, exist_ok=True)
            try:
                with zf.open(entry) as src, target.open("wb") as out:
                    while chunk := src.read(CHUNK):
                        written += len(chunk)
                        if written > max_total_bytes:
                            raise ArchiveError(_too_large(max_total_bytes))
                        out.write(chunk)
            except (zipfile.BadZipFile, NotImplementedError, RuntimeError) as exc:
                # Corrupt data, an unsupported compression method, or an encrypted entry.
                raise ArchiveError(f"Could not extract {entry.filename!r}: {exc}") from exc
            count += 1
    if count == 0:
        raise ArchiveError("The zip contains no files.")
    return count


def _safe_parts(name: str) -> tuple[str, ...] | None:
    """The path components of an entry name, or None if it would leave the target folder."""
    path = PurePosixPath(name.replace("\\", "/"))
    if path.is_absolute() or (path.parts and ":" in path.parts[0]):
        return None
    parts = tuple(p for p in path.parts if p not in ("", "."))
    if ".." in parts:
        return None
    return parts


def _skipped(parts: tuple[str, ...]) -> bool:
    return any(p in SKIPPED_DIRS for p in parts) or parts[-1].lower() in SKIPPED_FILES


def _is_symlink(entry: zipfile.ZipInfo) -> bool:
    return stat.S_ISLNK(entry.external_attr >> 16)


def _too_large(limit: int) -> str:
    return f"The zip unpacks to more than {limit / 1024**3:.1f} GB, the upload limit."
