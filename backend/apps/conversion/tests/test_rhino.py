"""Rhino 3DM input: converted to OBJ, then through the OBJ pipeline (fake Obj2Tiles)."""

import json
import sys
from pathlib import Path

import numpy as np
import pytest
import rhino3dm as r

from apps.conversion.georef import SourceCRS
from apps.conversion.obj_to_3dtiles import ObjOptions, convert_obj
from apps.conversion.runner import ConversionError

from .helpers import (
    FACES,
    FAKE_OTGEO,
    SITES,
    Site,
    apply_transform,
    expected_ecef,
    obj_to_tile_frame,
    read_obj_vertices,
    write_prj,
)

FAKE = [sys.executable, str(Path(__file__).with_name("fake_obj2tiles.py"))]
PROJECTED = [s for s in SITES if not s.crs.is_geographic]


@pytest.fixture(autouse=True)
def fake_otgeo(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("apps.conversion.obj_to_3dtiles.otgeo_command", lambda: FAKE_OTGEO)


def _box(corners: np.ndarray) -> r.Mesh:
    mesh = r.Mesh()
    for x, y, z in corners:
        mesh.Vertices.Add(float(x), float(y), float(z))
    for a, b, c, d in FACES:
        mesh.Faces.AddFace(a - 1, b - 1, c - 1, d - 1)
    return mesh


def _write_3dm(path: Path, corners: np.ndarray, unit: r.UnitSystem, *, block: bool = False) -> None:
    model = r.File3dm()
    model.Settings.ModelUnitSystem = unit
    attrs = r.ObjectAttributes()
    attrs.Name = "building 1"
    if block:  # the box as a block definition at the origin, placed by the instance transform
        lo = corners.min(axis=0)
        idef = model.InstanceDefinitions.Add("box", "", "", "", r.Point3d(0, 0, 0),
                                             [_box(corners - lo)], [attrs])  # fmt: skip
        model.Objects.AddInstanceObject(idef, r.Transform.Translation(*map(float, lo)))
    else:
        model.Objects.AddMesh(_box(corners), attrs)
    model.Objects.AddBrep(r.Brep.CreateFromBox(r.BoundingBox(0, 0, 0, 1, 1, 1)))  # no mesh
    model.Write(str(path), 8)


@pytest.mark.parametrize("site", PROJECTED, ids=lambda s: s.id)
@pytest.mark.parametrize("unit", [r.UnitSystem.Millimeters, r.UnitSystem.Feet])
def test_3dm_is_scaled_to_the_crs_and_placed(tmp_path: Path, site: Site, unit) -> None:
    src = tmp_path / "in"
    src.mkdir()
    source = SourceCRS.from_crs(site.crs)
    xy_m = source.horizontal.axis_info[0].unit_conversion_factor
    model_m = r.RhinoMath.MetersPerUnit(unit)
    corners = site.box_corners()
    in_model_units = corners * np.array([xy_m, xy_m, source.height_factor]) / model_m
    _write_3dm(src / "city.3dm", in_model_units, unit)
    write_prj(src / "city.prj", site.crs, "WKT2_2019")

    out = tmp_path / "out"
    axis_order = "crs" if site.stored_northing_first else "xy"
    result = convert_obj(src, out, ObjOptions(axis_order=axis_order), obj2tiles=FAKE)

    tileset = json.loads(result.tileset.read_text(encoding="utf-8"))
    received = read_obj_vertices(out / "received.obj")
    ecef = apply_transform(tileset["root"]["transform"], obj_to_tile_frame(received))
    assert np.abs(ecef - expected_ecef(site, corners, source.height_factor)).max() < 1e-3
    assert any("no render mesh" in w for w in result.warnings)
    assert sorted(p.name for p in src.iterdir()) == ["city.3dm", "city.prj"]  # OBJ removed


def test_blocks_are_expanded(tmp_path: Path) -> None:
    site = SITES[0]
    corners = site.box_corners()
    file = tmp_path / "block.3dm"
    _write_3dm(file, corners, r.UnitSystem.Meters, block=True)
    out = tmp_path / "out"
    convert_obj(file, out, ObjOptions(crs=str(site.epsg)), obj2tiles=FAKE)
    tileset = json.loads((out / "tileset.json").read_text(encoding="utf-8"))
    received = read_obj_vertices(out / "received.obj")
    ecef = apply_transform(tileset["root"]["transform"], obj_to_tile_frame(received))
    assert np.abs(ecef - expected_ecef(site, corners, 1.0)).max() < 1e-3


def test_3dm_without_meshes_fails(tmp_path: Path) -> None:
    model = r.File3dm()
    model.Objects.AddBrep(r.Brep.CreateFromBox(r.BoundingBox(0, 0, 0, 1, 1, 1)))
    model.Write(str(tmp_path / "empty.3dm"), 8)
    with pytest.raises(ConversionError, match="no meshes"):
        convert_obj(tmp_path / "empty.3dm", tmp_path / "out", ObjOptions(crs="32633"),
                    obj2tiles=FAKE)  # fmt: skip


def test_unreadable_3dm_fails(tmp_path: Path) -> None:
    (tmp_path / "bad.3dm").write_bytes(b"not a rhino file")
    with pytest.raises(ConversionError, match="not a readable"):
        convert_obj(tmp_path / "bad.3dm", tmp_path / "out", ObjOptions(crs="32633"),
                    obj2tiles=FAKE)  # fmt: skip
