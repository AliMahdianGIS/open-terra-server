"""Reading and rewriting OBJ files.

Files are streamed in chunks, so their size is limited by disk, not memory. Only vertex
positions (``v``), normals (``vn``) and material library paths (``mtllib``) are rewritten, plus
texture coordinates (``vt``) that aren't finite numbers, and the materials and faces of
color-only materials (see ``_Colors``); every other line (groups, objects) is copied as it is.
"""

from __future__ import annotations

import math
import re
from collections.abc import Callable, Iterator
from dataclasses import dataclass
from pathlib import Path
from typing import Literal, TextIO

import numpy as np

from .runner import ConversionError

UpAxis = Literal["z", "y"]

CHUNK_LINES = 200_000


@dataclass(frozen=True)
class ObjPart:
    path: Path
    name: str  # unique and safe for use as a folder name / URI


def find_obj_parts(input_path: Path) -> list[ObjPart]:
    """One part per ``.obj`` file: the file itself, or every ``.obj`` below a folder."""
    if input_path.is_file():
        if input_path.suffix.lower() != ".obj":
            raise ConversionError(f"{input_path.name} is not an OBJ file.")
        files = [input_path]
        base = input_path.parent
    elif input_path.is_dir():
        files = sorted(
            (p for p in input_path.rglob("*") if p.is_file() and p.suffix.lower() == ".obj"),
            key=lambda p: p.relative_to(input_path).as_posix().lower(),
        )
        base = input_path
        if not files:
            raise ConversionError(f"No .obj files found in {input_path}.")
    else:
        raise ConversionError(f"{input_path} does not exist.")

    parts, used = [], set()
    for index, path in enumerate(files):
        stem = path.relative_to(base).with_suffix("").as_posix()
        safe = re.sub(r"[^A-Za-z0-9._-]+", "_", stem).strip("._") or "part"
        name = safe if safe.lower() not in used else f"{safe}-{index}"
        used.add(name.lower())
        parts.append(ObjPart(path=path, name=name))
    return parts


def _vertex_lines(handle: TextIO) -> Iterator[list[str]]:
    batch: list[str] = []
    for line in handle:
        if line.startswith(("v ", "v\t")):
            batch.append(line)
            if len(batch) >= CHUNK_LINES:
                yield batch
                batch = []
    if batch:
        yield batch


def _parse_xyz(lines: list[str], source: Path) -> np.ndarray:
    try:
        return np.array([line.split()[1:4] for line in lines], dtype=np.float64)
    except ValueError as exc:
        raise ConversionError(f"{source.name} has a malformed vertex line: {exc}") from exc


def to_source_axes(xyz: np.ndarray, up_axis: UpAxis) -> np.ndarray:
    """OBJ ``x y z`` to source ``(a, b, height)``. For Y-up files, ``-z`` is the second
    horizontal axis (the usual way exporters turn Z-up data into Y-up)."""
    if up_axis == "z":
        return xyz
    return np.column_stack([xyz[:, 0], -xyz[:, 2], xyz[:, 1]])


def scan_bounds(path: Path, up_axis: UpAxis) -> tuple[np.ndarray, np.ndarray, int]:
    """Min and max of the vertex positions in source axes, and the vertex count."""
    lo = np.full(3, np.inf)
    hi = np.full(3, -np.inf)
    count = 0
    with path.open(encoding="utf-8", errors="surrogateescape", newline="") as handle:
        for batch in _vertex_lines(handle):
            pts = to_source_axes(_parse_xyz(batch, path), up_axis)
            lo = np.minimum(lo, pts.min(axis=0))
            hi = np.maximum(hi, pts.max(axis=0))
            count += len(pts)
    if count and not (np.all(np.isfinite(lo)) and np.all(np.isfinite(hi))):
        raise ConversionError(f"{path.name} has vertices that are not finite numbers.")
    return lo, hi, count


PointMap = Callable[[np.ndarray], np.ndarray]


def rewrite_obj(
    source: Path,
    target: Path,
    *,
    up_axis: UpAxis,
    positions_to_local: PointMap,
    normals_to_local: PointMap,
) -> list[str]:
    """Write ``source`` to ``target`` with positions and normals in the local ENU frame.

    The output is Z-up ``(east, north, up)``, because Obj2Tiles splits tiles along the OBJ's
    X and Y axes (and Z only with ``--zsplit``). Obj2Tiles copies these values into glTF
    unchanged, so the tileset root transform has to undo the glTF Y-up convention (see
    ``obj_to_3dtiles.root_transform``).
    ``mtllib`` paths become absolute so textures still resolve from the source folder.
    Texture coordinates that aren't finite numbers (``nan``, ``inf``, or text such as MSVC's
    ``-nan(ind)``) become 0, because Obj2Tiles refuses them; some exporters write them for
    degenerate faces.
    Color-only materials get a white texture next to ``target`` (see ``_Colors``).
    Returns warnings (for example, missing material libraries or fixed texture coordinates).
    """
    warnings: list[str] = []
    fixed_uvs = 0
    colors = _Colors(target)
    with (
        source.open(encoding="utf-8", errors="surrogateescape", newline="") as src,
        target.open("w", encoding="utf-8", errors="surrogateescape", newline="\n") as out,
    ):
        chunk: list[str] = []
        for line in src:
            chunk.append(line)
            if len(chunk) >= CHUNK_LINES:
                fixed_uvs += _write_chunk(chunk, out, source, up_axis, positions_to_local,
                                          normals_to_local, warnings, colors)  # fmt: skip
                chunk = []
        if chunk:
            fixed_uvs += _write_chunk(chunk, out, source, up_axis, positions_to_local,
                                      normals_to_local, warnings, colors)  # fmt: skip
    colors.save()
    if fixed_uvs:
        warnings.append(
            f"{source.name}: {fixed_uvs} texture coordinate line(s) had values that are not "
            "finite numbers (such as nan); those values were set to 0."
        )
    return warnings


def _write_chunk(
    lines: list[str],
    out: TextIO,
    source: Path,
    up_axis: UpAxis,
    positions_to_local: PointMap,
    normals_to_local: PointMap,
    warnings: list[str],
    colors: _Colors,
) -> int:
    """Write one chunk; returns how many ``vt`` lines had non-finite values replaced."""
    v_idx = [i for i, line in enumerate(lines) if line.startswith(("v ", "v\t"))]
    vn_idx = [i for i, line in enumerate(lines) if line.startswith(("vn ", "vn\t"))]
    replaced: dict[int, str] = {}

    fixed_uvs = 0
    for i, line in enumerate(lines):
        if line.startswith(("vt ", "vt\t")):
            fixed = _finite_uv(line)
            if fixed is not None:
                replaced[i] = fixed
                fixed_uvs += 1

    if v_idx:
        tokens = [lines[i].split() for i in v_idx]
        xyz = _parse_xyz([lines[i] for i in v_idx], source)
        local = positions_to_local(to_source_axes(xyz, up_axis))
        for i, toks, (e, n, u) in zip(v_idx, tokens, local, strict=True):
            extra = " " + " ".join(toks[4:]) if len(toks) > 4 else ""  # w or vertex colour
            replaced[i] = f"v {e:.4f} {n:.4f} {u:.4f}{extra}\n"
    if vn_idx:
        xyz = _parse_xyz([lines[i] for i in vn_idx], source)
        local = normals_to_local(to_source_axes(xyz, up_axis))
        for i, (e, n, u) in zip(vn_idx, local, strict=True):
            replaced[i] = f"vn {e:.6f} {n:.6f} {u:.6f}\n"

    for i, line in enumerate(lines):
        if line.startswith(("vt ", "vt\t")):
            colors.vt_count += 1
        if i in replaced:
            out.write(replaced[i])
        elif line.startswith(("mtllib ", "mtllib\t")):
            out.write(_absolute_mtllib(line, source, warnings, colors))
        elif line.startswith(("usemtl ", "usemtl\t")):
            out.write(colors.use(line))
        elif line.startswith(("f ", "f\t", "l ", "l\t")):
            colors.write_element(line, out)
        else:
            out.write(line)
    return fixed_uvs


def _finite_uv(line: str) -> str | None:
    """``line`` with every non-finite or unreadable value set to 0, or None if it is fine."""
    values = line.split()[1:]
    clean = []
    for value in values:
        try:
            ok = math.isfinite(float(value))
        except ValueError:
            ok = False
        clean.append(value if ok else "0")
    if clean == values:
        return None
    return "vt " + " ".join(clean) + "\n"


def _absolute_mtllib(line: str, source: Path, warnings: list[str], colors: _Colors) -> str:
    rest = line[len("mtllib") :].strip()
    whole = source.parent / rest
    # The spec separates several libraries with spaces, but many exporters write one file
    # name that contains spaces. Prefer the whole name when such a file exists.
    names = [rest] if whole.is_file() else rest.split()
    result = []
    for name in names:
        path = (source.parent / name).resolve()
        if path.is_file():
            colors.read_mtl(path)
        else:
            warnings.append(f"{source.name}: material library {name!r} not found.")
        result.append(f"mtllib {path}\n")
    if colors.materials and not colors.linked:
        colors.linked = True
        result.append(f"mtllib {colors.mtl}\n")
    return "".join(result)


# 1x1 white PNG.
WHITE_PNG = (
    b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01\x08\x02\x00\x00\x00"
    b"\x90wS\xde\x00\x00\x00\x0cIDATx\x9cc\xf8\xff\xff?\x00\x05\xfe\x02\xfe\r\xefF\xb8\x00\x00"
    b"\x00\x00IEND\xaeB`\x82"
)
COLOR_PREFIX = "otc-color-"


class _Colors:
    """Keeps the colors of materials that have a color (``Kd``) but no texture (``map_Kd``).

    Obj2Tiles drops such materials and paints their faces 50 % grey, but it keeps ``Kd`` as
    the glTF base color of textured materials. So each color-only material gets a renamed copy,
    in a material library next to the rewritten OBJ, with a 1x1 white texture (white times
    ``Kd`` is ``Kd`` exactly, at every LOD and texture quality). Its faces use it, with one
    added texture coordinate pointing into the texture.
    """

    def __init__(self, target: Path) -> None:
        self.mtl = target.with_suffix(".colors.mtl")
        self.materials: dict[str, list[str]] = {}  # name -> its Kd / d / Tr lines
        self.linked = False  # the mtllib line for self.mtl was written
        self.active = False  # the current usemtl is color-only
        self.vt_count = 0  # vt lines of the source read so far
        self.white = 0  # index of the added vt in the output, 0 before it is written

    def read_mtl(self, path: Path) -> None:
        name: str | None = None
        props: list[str] = []
        textured = False
        with path.open(encoding="utf-8", errors="surrogateescape") as handle:
            for line in [*handle, "newmtl"]:  # the extra line ends the last material
                key, _, rest = line.strip().partition(" ")
                key = key.split("\t")[0].lower()
                if key == "newmtl":
                    has_kd = any(p.split()[0].lower() == "kd" for p in props)
                    if name is not None and has_kd and not textured:
                        self.materials[name] = props
                    name, props, textured = line.strip()[len("newmtl") :].strip(), [], False
                elif key == "map_kd":
                    textured = True
                elif key in ("kd", "d", "tr"):
                    props.append(line.strip())

    def use(self, line: str) -> str:
        name = line.strip()[len("usemtl") :].strip()
        self.active = name in self.materials
        return f"usemtl {COLOR_PREFIX}{name}\n" if self.active else line

    def write_element(self, line: str, out: TextIO) -> None:
        """Write a face (``f``) or line (``l``), with texture coordinate indices moved past
        the added one, and pointing at it for faces of color-only materials."""
        key, *refs = line.split()
        fill = self.active and key == "f"
        if fill and not self.white:
            out.write("vt 0.5 0.5\n")
            self.white = self.vt_count + 1
        if not self.white:
            out.write(line)
            return
        new = []
        for ref in refs:
            parts = ref.split("/")
            if fill:
                parts[1:2] = [str(self.white)]
            elif len(parts) > 1 and parts[1]:
                parts[1] = self._moved(parts[1], line)
            new.append("/".join(parts))
        out.write(f"{key} {' '.join(new)}\n")

    def _moved(self, ref: str, line: str) -> str:
        try:
            index = int(ref)
        except ValueError as exc:
            raise ConversionError(f"Malformed OBJ element: {line.strip()!r}") from exc
        index = index if index > 0 else self.vt_count + 1 + index  # negative: relative
        return str(index + 1 if index >= self.white else index)

    def save(self) -> None:
        if not self.materials:
            return
        white = self.mtl.with_name("white.png")
        white.write_bytes(WHITE_PNG)
        with self.mtl.open("w", encoding="utf-8", errors="surrogateescape", newline="\n") as out:
            for name, props in self.materials.items():
                out.write(f"newmtl {COLOR_PREFIX}{name}\n")
                out.write("".join(p + "\n" for p in props))
                out.write(f"map_Kd {white}\n")
