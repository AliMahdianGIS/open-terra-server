"""Development serving of converted 3D Tiles tilesets (P1.12).

Phase 1 serves tiles through Django. From P5.1, Django only checks access and nginx sends the
file (``X-Accel-Redirect``).
"""

import mimetypes
from pathlib import Path

from django.http import FileResponse, Http404, HttpRequest
from django.shortcuts import get_object_or_404
from django.views.decorators.http import require_safe

from apps.core.models import Layer

# Types that ``mimetypes`` doesn't know, or knows differently per platform.
CONTENT_TYPES = {
    ".json": "application/json",
    ".glb": "model/gltf-binary",
    ".gltf": "model/gltf+json",
    ".b3dm": "application/octet-stream",
    ".i3dm": "application/octet-stream",
    ".pnts": "application/octet-stream",
    ".cmpt": "application/octet-stream",
    ".subtree": "application/octet-stream",
    ".bin": "application/octet-stream",
    ".ktx2": "image/ktx2",
    ".webp": "image/webp",
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
}


def content_type_for(path: Path) -> str:
    suffix = path.suffix.lower()
    if suffix in CONTENT_TYPES:
        return CONTENT_TYPES[suffix]
    guessed, _ = mimetypes.guess_type(path.name)
    return guessed or "application/octet-stream"


def resolve_tile_file(layer: Layer, path: str) -> Path:
    """The file at ``path`` (relative to the tileset folder), or Http404.

    Any file inside the folder that holds the layer's tileset JSON can be served, so every
    tile layout works. Paths that leave that folder (``..``, absolute paths, symlinks out)
    are refused.
    """
    root = Path(layer.tileset_path).resolve().parent
    target = (root / path).resolve()
    if not target.is_relative_to(root) or not target.is_file():
        raise Http404("Tile not found.")
    return target


@require_safe  # A plain Django view: binary files, so not part of the DRF/OpenAPI schema.
def layer_tiles(request: HttpRequest, name: str, path: str) -> FileResponse:
    """Serve one file of a layer's tileset: ``/api/layers/<name>/tiles/<path>``."""
    layer = get_object_or_404(Layer, name=name)
    target = resolve_tile_file(layer, path)
    return FileResponse(target.open("rb"), content_type=content_type_for(target))
