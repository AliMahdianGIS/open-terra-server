"""OBJ -> 3D Tiles 1.1 with levels of detail, through Obj2Tiles.

Steps:

1. Find the OBJ files (one file, or every ``.obj`` below a folder) and their CRS (given by the
   user, or from ``.prj`` files).
2. Compute one local east-north-up frame for the whole dataset, centred on its bounding box.
3. Rewrite each OBJ with every vertex reprojected into that frame (metres).
4. Run Obj2Tiles in local mode on each OBJ: it decimates into LODs, splits into spatial tiles
   and writes a tileset with geometric errors.
   Then add normals to its glTF files (``otgeo normals``): Obj2Tiles writes none, so clients
   could not light the faces.
5. Put the frame's exact ENU -> ECEF matrix (after the glTF Y-up fix) on the root. With
   several OBJ files, a root tileset references each part's tileset.
6. Raise the top-level geometric error to the size of the dataset. Obj2Tiles copies the root
   tile's error there, which is small, so clients would decide that drawing nothing is
   accurate enough and show nothing until the camera is very close.
"""

from __future__ import annotations

import dataclasses
import json
import shutil
import threading
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import numpy as np
from django.conf import settings
from pyproj import CRS

from .georef import (
    AxisOrder,
    LocalFrame,
    SourceCRS,
    check_area_of_use,
    choose_axis_order,
    parse_crs,
    read_crs_file,
)
from .obj import ObjPart, UpAxis, find_obj_parts, rewrite_obj, scan_bounds
from .rhino import find_3dm, rhino_to_obj
from .runner import (
    ConversionCancelled,
    ConversionError,
    OutputCallback,
    ToolNotFoundError,
    resolve_tool,
    run_tool,
)

ANGULAR_UNITS = ("degree", "radian", "grad")
IDENTITY = [1.0, 0, 0, 0, 0, 1.0, 0, 0, 0, 0, 1.0, 0, 0, 0, 0, 1.0]

# The rewritten OBJ is (east, north, up) and Obj2Tiles copies it into glTF as is. 3D Tiles
# reads glTF as Y-up and turns it Z-up: glTF (x, y, z) becomes tile (x, -z, y), so a tile
# point t is (east, -up, north). This maps it back to east-north-up.
TILE_TO_ENU = np.array(
    [
        [1.0, 0.0, 0.0, 0.0],
        [0.0, 0.0, 1.0, 0.0],
        [0.0, -1.0, 0.0, 0.0],
        [0.0, 0.0, 0.0, 1.0],
    ]
)


@dataclass
class ObjOptions:
    # EPSG code, WKT, PROJJSON, a file, or a parsed CRS; default: read the .prj files
    crs: str | CRS | None = None
    axis_order: AxisOrder = "auto"
    up_axis: UpAxis = "z"
    height_offset: float = 0.0  # metres, added to every height
    height_unit_factor: float | None = None  # metres per height unit; default from the CRS
    lods: int = 3
    divisions: int = 2
    obj2tiles_args: list[str] = field(default_factory=list)  # passed through to Obj2Tiles


@dataclass
class ConversionResult:
    tileset: Path
    parts: int
    vertices: int
    crs_name: str
    epsg_code: int | None
    origin_lon_lat_height: tuple[float, float, float]
    swap_xy: bool
    warnings: list[str]


def convert_obj(
    input_path: Path,
    output_dir: Path,
    options: ObjOptions | None = None,
    *,
    obj2tiles: Sequence[str] | None = None,
    otgeo: Sequence[str] | None = None,
    on_output: OutputCallback | None = None,
    on_step: Callable[[str], None] | None = None,
    on_progress: Callable[[float], None] | None = None,
    cancel: threading.Event | None = None,
) -> ConversionResult:
    """Convert an OBJ file or a folder of OBJ files to a 3D Tiles tileset in ``output_dir``.

    ``obj2tiles`` is the command to run (default: ``OBJ2TILES_PATH`` or ``Obj2Tiles`` on PATH),
    and ``otgeo`` the geometry toolkit (default: ``otgeo_command()``).
    ``on_progress`` gets a rough 0..1 estimate; ``cancel`` is checked at each step and while
    Obj2Tiles runs.
    """
    options = options or ObjOptions()
    _check_options(options)
    _check_output_dir(output_dir)
    input_path = input_path.resolve()
    report = _Reporter(on_step, on_progress, cancel)
    warnings: list[str] = []
    rhino_files = find_3dm(input_path)
    generated: list[Path] = []
    try:
        if rhino_files:
            report.step(f"Converting {len(rhino_files)} Rhino 3DM file(s) to OBJ", 0.0)
            # The CRS is needed first: the model's unit is scaled to the CRS's units.
            options = dataclasses.replace(options, crs=_resolve_crs(options.crs, input_path))
            source = SourceCRS.from_crs(options.crs, options.height_unit_factor)
            xy_axis = source.horizontal.axis_info[0] if source.horizontal.axis_info else None
            linear = xy_axis is not None and xy_axis.unit_name not in ANGULAR_UNITS
            for path in rhino_files:
                obj = path.with_name(f"{path.name}.obj")
                generated += [obj, obj.with_suffix(".mtl")]
                warnings += rhino_to_obj(
                    path,
                    obj,
                    metres_per_xy=xy_axis.unit_conversion_factor if linear and xy_axis else None,
                    metres_per_z=source.height_factor,
                )
            if input_path.is_file():
                input_path = generated[0]
        parts = find_obj_parts(input_path)
        command = list(obj2tiles) if obj2tiles else obj2tiles_command()
        geo = list(otgeo) if otgeo else otgeo_command()

        report.step(f"Reading {len(parts)} OBJ file(s)", 0.0)
        scanned = _scan_parts(parts, options.up_axis, warnings)
        crs = _resolve_crs(options.crs, input_path)
        source = SourceCRS.from_crs(crs, options.height_unit_factor)
        frame = _build_frame(source, scanned, options, warnings)

        tilesets = _tile_parts(
            scanned, frame, output_dir, command, geo, options, report, on_output, cancel, warnings
        )
    finally:
        for path in generated:
            path.unlink(missing_ok=True)

    report.step("Placing the tileset", _TILING_END)
    tileset_path = output_dir / "tileset.json"
    if len(tilesets) == 1:
        _place_single(tileset_path, frame)
    else:
        _write_root(tileset_path, frame, tilesets)

    return ConversionResult(
        tileset=tileset_path,
        parts=len(scanned),
        vertices=sum(s.vertices for s in scanned),
        crs_name=source.crs.name,
        epsg_code=source.crs.to_epsg(),
        origin_lon_lat_height=frame.origin_lon_lat_height,
        swap_xy=frame.swap_xy,
        warnings=warnings,
    )


# Rough progress weights: reading takes the first 5 %, tiling the parts runs to 95 % (within
# each part, rewriting takes 20 % and Obj2Tiles 80 %), and placing the tileset takes the rest.
_TILING_START = 0.05
_TILING_END = 0.95
_REWRITE_SHARE = 0.2


@dataclass
class _ScannedPart:
    part: ObjPart
    lo: np.ndarray  # bounding box minimum, in source axes
    hi: np.ndarray  # bounding box maximum, in source axes
    vertices: int


class _Reporter:
    """Reports steps and progress, and stops the conversion when it is cancelled."""

    def __init__(
        self,
        on_step: Callable[[str], None] | None,
        on_progress: Callable[[float], None] | None,
        cancel: threading.Event | None,
    ) -> None:
        self._on_step = on_step
        self._on_progress = on_progress
        self._cancel = cancel

    def step(self, message: str, done: float) -> None:
        if self._cancel is not None and self._cancel.is_set():
            raise ConversionCancelled("The conversion was cancelled.")
        if self._on_step:
            self._on_step(message)
        self.progress(done)

    def progress(self, done: float) -> None:
        if self._on_progress:
            self._on_progress(done)


def _check_options(options: ObjOptions) -> None:
    if options.lods < 1 or options.divisions < 0:
        raise ConversionError("--lods must be at least 1 and --divisions at least 0.")


def _check_output_dir(output_dir: Path) -> None:
    if output_dir.exists() and any(output_dir.iterdir()):
        raise ConversionError(f"The output folder {output_dir} is not empty.")


def _scan_parts(parts: list[ObjPart], up_axis: UpAxis, warnings: list[str]) -> list[_ScannedPart]:
    """Bounds of each part. Parts without vertices are skipped with a warning."""
    scanned = [_ScannedPart(part, *scan_bounds(part.path, up_axis)) for part in parts]
    empty = [s.part.path.name for s in scanned if s.vertices == 0]
    if empty:
        warnings.append(f"Skipped OBJ files without vertices: {', '.join(empty)}")
    used = [s for s in scanned if s.vertices > 0]
    if not used:
        raise ConversionError("The OBJ input has no vertices.")
    return used


def _build_frame(
    source: SourceCRS, scanned: list[_ScannedPart], options: ObjOptions, warnings: list[str]
) -> LocalFrame:
    """The local east-north-up frame, centred on the bounding box of all parts."""
    lo = np.min([s.lo for s in scanned], axis=0)
    hi = np.max([s.hi for s in scanned], axis=0)
    swap_xy, axis_warning = choose_axis_order(source, options.axis_order, lo, hi)
    centre = (lo + hi) / 2
    frame = LocalFrame(
        source,
        (float(centre[0]), float(centre[1]), float(centre[2])),
        swap_xy=swap_xy,
        height_offset=options.height_offset,
    )
    area_warning = check_area_of_use(source, frame)
    warnings.extend(w for w in (axis_warning, area_warning) if w)
    return frame


def _tile_parts(
    scanned: list[_ScannedPart],
    frame: LocalFrame,
    output_dir: Path,
    command: list[str],
    otgeo: list[str],
    options: ObjOptions,
    report: _Reporter,
    on_output: OutputCallback | None,
    cancel: threading.Event | None,
    warnings: list[str],
) -> list[Path]:
    """Rewrite each part into the local frame and tile it. Returns the parts' tileset paths.

    A single part is tiled straight into ``output_dir``; several go into ``output_dir/parts``.
    """
    output_dir.mkdir(parents=True, exist_ok=True)
    work = output_dir / ".work"
    work.mkdir()
    share = (_TILING_END - _TILING_START) / len(scanned)
    tilesets = []
    try:
        for index, s in enumerate(scanned):
            part = s.part
            of = f"({index + 1}/{len(scanned)})"
            start = _TILING_START + share * index
            tiling_start = start + share * _REWRITE_SHARE

            report.step(f"Rewriting {part.path.name} into the local frame {of}", start)
            local_obj = work / f"{part.name}.obj"
            warnings += rewrite_obj(
                part.path,
                local_obj,
                up_axis=options.up_axis,
                positions_to_local=frame.to_local,
                normals_to_local=frame.normals_to_local,
            )

            report.step(f"Running Obj2Tiles on {part.path.name} {of}", tiling_start)
            part_out = output_dir if len(scanned) == 1 else output_dir / "parts" / part.name
            tool_output = _stage_progress(
                on_output, report.progress, tiling_start, share * (1 - _REWRITE_SHARE)
            )
            _run_obj2tiles(command, local_obj, part_out, options, tool_output, cancel)
            local_obj.unlink()
            report.step(f"Adding normals to {part.path.name} {of}", start + share)
            run_tool([*otgeo, "normals", str(part_out)], tool_name="otgeo", on_output=on_output,
                     cancel=cancel)  # fmt: skip
            tilesets.append(part_out / "tileset.json")
    finally:
        shutil.rmtree(work, ignore_errors=True)
    return tilesets


def root_transform(frame: LocalFrame) -> list[float]:
    """Column-major tileset root transform: tile frame -> ENU -> ECEF."""
    enu_to_ecef = np.array(frame.tileset_transform()).reshape(4, 4).T
    return [float(v) for v in (enu_to_ecef @ TILE_TO_ENU).T.flatten()]


def obj2tiles_command() -> list[str]:
    """The Obj2Tiles executable from ``OBJ2TILES_PATH``, or ``Obj2Tiles`` on PATH."""
    return [resolve_tool(settings.OBJ2TILES_PATH, ["Obj2Tiles", "obj2tiles"], "OBJ2TILES_PATH")]


def otgeo_command() -> list[str]:
    """``node <OTGEO_CLI>``, with node from PATH."""
    if not Path(settings.OTGEO_CLI).is_file():
        raise ToolNotFoundError(f"OTGEO_CLI={settings.OTGEO_CLI} does not exist.")
    return [resolve_tool("", ["node"], "PATH"), str(settings.OTGEO_CLI)]


def _resolve_crs(user_crs: str | CRS | None, input_path: Path) -> CRS:
    if isinstance(user_crs, CRS):
        return user_crs
    if user_crs:
        return parse_crs(user_crs)
    if input_path.is_dir():
        prj_files = sorted(p for p in input_path.rglob("*") if p.suffix.lower() == ".prj")
    else:
        same_stem = input_path.with_suffix(".prj")
        siblings = [p for p in input_path.parent.iterdir() if p.suffix.lower() == ".prj"]
        prj_files = [same_stem] if same_stem.is_file() else siblings
    if not prj_files:
        raise ConversionError(
            "No .prj file found next to the OBJ data, so its CRS is unknown. "
            "Pass the CRS with --crs (an EPSG code or WKT)."
        )
    crss = [(p, read_crs_file(p)) for p in prj_files]
    first_path, first = crss[0]
    for path, crs in crss[1:]:
        if not crs.equals(first, ignore_axis_order=False):
            raise ConversionError(
                f"The .prj files disagree ({first_path.name}: {first.name}, "
                f"{path.name}: {crs.name}). Pass the CRS with --crs."
            )
    return first


def _stage_progress(
    on_output: OutputCallback | None,
    progress: Callable[[float], None],
    start: float,
    span: float,
) -> OutputCallback:
    """Pass Obj2Tiles output on, and advance progress at each of its three stages
    (decimation, splitting, tiling), which it announces with lines starting with "=>"."""
    stages = 0

    def handle(line: str) -> None:
        nonlocal stages
        if on_output:
            on_output(line)
        if line.lstrip().startswith("=>"):
            stages += 1
            progress(start + span * min(stages - 1, 2) / 3)

    return handle


def _run_obj2tiles(
    command: list[str],
    obj_path: Path,
    out_dir: Path,
    options: ObjOptions,
    on_output: OutputCallback,
    cancel: threading.Event | None,
) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    args = [
        *command,
        "--preset", "standard",
        # Tiles split east-west and north-south only. City data is wide, not tall, so
        # vertical splits only multiply the tile count (8 instead of 4 children per level).
        "--no-zsplit",
        "--local",  # the vertices are already in the local frame; we set the root transform
        "--lods", str(options.lods),
        "--divisions", str(options.divisions),
        *options.obj2tiles_args,
        str(obj_path),
        str(out_dir),
    ]  # fmt: skip
    run_tool(args, tool_name="Obj2Tiles", on_output=on_output, cancel=cancel)
    if not (out_dir / "tileset.json").is_file():
        raise ConversionError(f"Obj2Tiles finished but wrote no tileset.json in {out_dir}.")


def _load(path: Path) -> dict:
    # Obj2Tiles writes null for absent properties ("children": null), which the 3D Tiles
    # schema doesn't allow. Drop them; every tileset we load is written back.
    tileset = _drop_nulls(json.loads(path.read_text(encoding="utf-8")))
    transform = tileset["root"].get("transform", IDENTITY)
    if not np.allclose(transform, IDENTITY):
        raise ConversionError(
            f"{path} already has a root transform. This Obj2Tiles version doesn't behave as "
            "expected in --local mode."
        )
    if "box" not in tileset["root"]["boundingVolume"]:
        raise ConversionError(f"{path} has no box bounding volume at its root.")
    return tileset


def _place_single(path: Path, frame: LocalFrame) -> None:
    tileset = _load(path)
    tileset["root"]["transform"] = root_transform(frame)
    _raise_top_error(tileset)
    _dump(path, tileset)


def _dataset_error(box: list[float]) -> float:
    """Error of drawing nothing: the diagonal of the box (metres in the local frame)."""
    corners = _box_corners(box)
    return float(np.linalg.norm(corners.max(axis=0) - corners.min(axis=0)))


def _raise_top_error(tileset: dict) -> None:
    """Make the tileset's own geometricError at least the size of its root box.

    It is the error of not drawing the tileset at all. Tile errors below it stay as they are.
    """
    current = float(tileset.get("geometricError", tileset["root"]["geometricError"]))
    tileset["geometricError"] = max(
        current, _dataset_error(tileset["root"]["boundingVolume"]["box"])
    )


def _write_root(path: Path, frame: LocalFrame, parts: list[Path]) -> None:
    children, corners, errors = [], [], []
    for part_path in parts:
        part = _load(part_path)
        part["root"].pop("transform", None)  # inherits the root's transform
        _raise_top_error(part)
        _dump(part_path, part)
        box = part["root"]["boundingVolume"]["box"]
        error = float(part["geometricError"])
        corners.append(_box_corners(box))
        errors.append(error)
        children.append(
            {
                "boundingVolume": {"box": box},
                "geometricError": error,
                "content": {"uri": part_path.relative_to(path.parent).as_posix()},
            }
        )
    all_corners = np.vstack(corners)
    lo, hi = all_corners.min(axis=0), all_corners.max(axis=0)
    centre, half = (lo + hi) / 2, (hi - lo) / 2
    error = max(float(np.linalg.norm(hi - lo)), *errors)  # never below a child's error
    tileset = {
        "asset": {"version": "1.1"},
        "geometricError": error,
        "root": {
            "transform": root_transform(frame),
            "boundingVolume": {
                "box": [
                    *map(float, centre),
                    float(half[0]),
                    0.0,
                    0.0,
                    0.0,
                    float(half[1]),
                    0.0,
                    0.0,
                    0.0,
                    float(half[2]),
                ]  # fmt: skip
            },
            "geometricError": error,
            "refine": "ADD",
            "children": children,
        },
    }
    _dump(path, tileset)


def _box_corners(box: list[float]) -> np.ndarray:
    centre = np.array(box[:3])
    axes = np.array(box[3:12]).reshape(3, 3)
    signs = np.array([[x, y, z] for x in (-1, 1) for y in (-1, 1) for z in (-1, 1)])
    return centre + signs @ axes


def _drop_nulls(value: Any) -> Any:
    if isinstance(value, dict):
        return {k: _drop_nulls(v) for k, v in value.items() if v is not None}
    if isinstance(value, list):
        return [_drop_nulls(v) for v in value]
    return value


def _dump(path: Path, tileset: dict) -> None:
    path.write_text(json.dumps(tileset, separators=(",", ":")), encoding="utf-8")
