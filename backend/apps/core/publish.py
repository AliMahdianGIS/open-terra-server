"""Publish an uploaded zip of OBJ files as a layer: extract, convert to 3D Tiles, register.

Runs synchronously inside the request for now (Phase 1 has no job queue). Each layer gets its
own folder under ``LAYERS_DIR``::

    <LAYERS_DIR>/<name>/source/   the extracted upload
    <LAYERS_DIR>/<name>/tiles/    the converted tileset

If any step fails, the folder is removed and no layer is created.
"""

from __future__ import annotations

import shutil
from dataclasses import dataclass
from pathlib import Path

from django.conf import settings
from django.core.files.uploadedfile import UploadedFile
from django.db import IntegrityError
from django.utils.text import slugify

from apps.conversion.archive import extract_zip
from apps.conversion.obj_to_3dtiles import ObjOptions, convert_obj
from apps.conversion.runner import ConversionError
from apps.core.models import Layer

NAME_MAX = Layer._meta.get_field("name").max_length


class NameTakenError(ConversionError):
    pass


@dataclass
class Published:
    layer: Layer
    warnings: list[str]


def publish_obj_zip(
    upload: UploadedFile, title: str, options: ObjOptions, name: str | None = None
) -> Published:
    layers_dir = Path(settings.LAYERS_DIR)
    layers_dir.mkdir(parents=True, exist_ok=True)
    name, folder = _reserve(layers_dir, name, title)
    try:
        archive = folder / "upload.zip"
        with archive.open("wb") as out:
            for chunk in upload.chunks():
                out.write(chunk)
        source = folder / "source"
        extract_zip(
            archive,
            source,
            max_total_bytes=settings.UPLOAD_MAX_BYTES,
            max_entries=settings.UPLOAD_MAX_FILES,
        )
        archive.unlink()
        result = convert_obj(source, folder / "tiles", options)
        try:
            layer = Layer.objects.create(
                name=name,
                title=title,
                source_path=str(source),
                tileset_path=str(result.tileset),
                epsg_code=result.epsg_code,
            )
        except IntegrityError as exc:
            raise NameTakenError(f"A layer named {name!r} already exists.") from exc
    except BaseException:
        shutil.rmtree(folder, ignore_errors=True)
        raise
    return Published(layer=layer, warnings=result.warnings)


def _reserve(layers_dir: Path, name: str | None, title: str) -> tuple[str, Path]:
    """Pick the layer name and create its folder. Creating the folder is the reservation, so
    two uploads can't claim the same name at once."""
    if name:
        folder = layers_dir / name
        if Layer.objects.filter(name=name).exists() or not _try_mkdir(folder):
            raise NameTakenError(f"A layer named {name!r} already exists.")
        return name, folder
    base = (slugify(title) or "layer")[: NAME_MAX - 6].strip("-") or "layer"
    for n in range(1, 10_000):
        candidate = base if n == 1 else f"{base}-{n}"
        if Layer.objects.filter(name=candidate).exists():
            continue
        folder = layers_dir / candidate
        if _try_mkdir(folder):
            return candidate, folder
    raise NameTakenError(f"Could not find a free layer name for {title!r}.")


def _try_mkdir(folder: Path) -> bool:
    try:
        folder.mkdir()
    except FileExistsError:
        return False
    return True
