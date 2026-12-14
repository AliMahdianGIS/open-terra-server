"""Rhino ``.3dm`` -> OBJ, so 3DM models go through the OBJ pipeline.

Each visible object becomes an OBJ object (``o``) named after the Rhino object (or its ID), with
its display color as a material. Meshes are used as they are; breps and extrusions use the render
meshes Rhino saved with them; SubDs use their control net; blocks are expanded with their
transforms. Coordinates are scaled from the model's unit to the CRS's units.
"""

from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path

import rhino3dm as r

from .runner import ConversionError


def find_3dm(input_path: Path) -> list[Path]:
    if input_path.is_file():
        return [input_path] if input_path.suffix.lower() == ".3dm" else []
    if input_path.is_dir():
        return sorted(
            p for p in input_path.rglob("*") if p.is_file() and p.suffix.lower() == ".3dm"
        )
    return []


def rhino_to_obj(
    source: Path, target: Path, *, metres_per_xy: float | None, metres_per_z: float | None
) -> list[str]:
    """Write ``source`` (.3dm) as ``target`` (.obj) plus a ``.mtl`` beside it.

    ``metres_per_xy`` / ``metres_per_z`` are the CRS's units; None keeps the model's numbers
    (for angular CRSs, or when the model has no unit). Returns warnings.
    """
    # shortcut: File3dm.Read loads the whole model into memory; stream if 3DM uploads outgrow RAM.
    model = r.File3dm.Read(str(source))
    if model is None:
        raise ConversionError(f"{source.name} is not a readable Rhino 3DM file.")
    model_metres = r.RhinoMath.MetersPerUnit(model.Settings.ModelUnitSystem)
    sx = model_metres / metres_per_xy if metres_per_xy and model_metres else 1.0
    sz = model_metres / metres_per_z if metres_per_z and model_metres else 1.0

    skipped: list[str] = []
    colors: dict[tuple[int, int, int], str] = {}
    written = 0
    mtl = target.with_suffix(".mtl")
    with target.open("w", encoding="utf-8", newline="\n") as out:
        out.write(f"mtllib {mtl.name}\n")
        for obj in model.Objects:
            attrs = obj.Attributes
            if attrs.IsInstanceDefinitionObject or not attrs.Visible:
                continue
            name = attrs.Name or str(attrs.ObjectId)
            meshes = list(_meshes(model, obj.Geometry, attrs, [], None, skipped, name))
            if not meshes:
                continue
            out.write(f"o {_clean(name)}\n")
            for mesh, color in meshes:
                material = colors.setdefault(color, f"color-{len(colors)}")
                out.write(f"usemtl {material}\n")
                points = mesh.Vertices.ToPoint3dArray()
                for p in points:
                    out.write(f"v {p.X * sx:.6f} {p.Y * sx:.6f} {p.Z * sz:.6f}\n")
                base = written + 1
                for i in range(mesh.Faces.Count):
                    f = mesh.Faces[i]
                    idx = (f.A, f.B, f.C) if f.IsTriangle else (f.A, f.B, f.C, f.D)
                    out.write("f " + " ".join(str(base + v) for v in idx) + "\n")
                written += len(points)
    with mtl.open("w", encoding="utf-8", newline="\n") as out:
        for (red, green, blue), material in colors.items():
            out.write(f"newmtl {material}\nKd {red / 255:.4f} {green / 255:.4f} {blue / 255:.4f}\n")

    warnings = []
    if skipped:
        names = ", ".join(skipped[:5]) + (
            f" and {len(skipped) - 5} more" if len(skipped) > 5 else ""
        )
        warnings.append(
            f"{source.name}: {len(skipped)} object(s) have no render mesh and were skipped "
            f"({names}). Save the file in Rhino with render meshes, or mesh them first."
        )
    if not written:
        raise ConversionError(f"{source.name} has no meshes, render meshes or SubDs to convert.")
    return warnings


def _meshes(
    model: r.File3dm,
    geo: object,
    attrs: r.ObjectAttributes,
    xforms: list[r.Transform],
    parent_color: tuple[int, int, int] | None,
    skipped: list[str],
    name: str,
) -> Iterator[tuple[r.Mesh, tuple[int, int, int]]]:
    """The meshes of one object with their display colors, block instances expanded.
    ``xforms`` are applied in order (innermost block first)."""
    color = _color(model, attrs, parent_color)
    found: list[r.Mesh | None] = []
    if isinstance(geo, r.Mesh):
        found = [geo]
    elif isinstance(geo, r.Brep):
        found = [face.GetMesh(r.MeshType.Any) for face in geo.Faces]
    elif isinstance(geo, r.Extrusion):
        found = [geo.GetMesh(r.MeshType.Any)]
    elif isinstance(geo, r.SubD):
        found = [r.Mesh.CreateFromSubDControlNet(geo)]
    elif isinstance(geo, r.InstanceReferenceGeometry):
        idef = model.InstanceDefinitions.FindId(geo.ParentIdefId)
        for child_id in idef.GetObjectIds() if idef else []:
            child = model.Objects.FindId(child_id)
            if child is not None:
                yield from _meshes(model, child.Geometry, child.Attributes,
                                   [geo.Xform, *xforms], color, skipped, name)  # fmt: skip
        return
    else:
        return  # curves, points, annotations: nothing to draw as a surface
    if not found or None in found:
        skipped.append(name)
    for mesh in found:
        if mesh is None or mesh.Faces.Count == 0:
            continue
        if xforms:
            mesh = mesh.Duplicate()
            for xform in xforms:
                mesh.Transform(xform)
        yield mesh, color


def _color(
    model: r.File3dm, attrs: r.ObjectAttributes, parent: tuple[int, int, int] | None
) -> tuple[int, int, int]:
    source = attrs.ColorSource
    if source == r.ObjectColorSource.ColorFromObject:
        rgba = attrs.ObjectColor
    elif source == r.ObjectColorSource.ColorFromParent and parent is not None:
        return parent
    elif source == r.ObjectColorSource.ColorFromMaterial and 0 <= attrs.MaterialIndex < len(
        model.Materials
    ):
        rgba = model.Materials[attrs.MaterialIndex].DiffuseColor
    elif 0 <= attrs.LayerIndex < len(model.Layers):
        rgba = model.Layers[attrs.LayerIndex].Color
    else:
        rgba = (255, 255, 255, 255)
    return int(rgba[0]), int(rgba[1]), int(rgba[2])


def _clean(name: str) -> str:
    return " ".join(name.split()) or "object"
