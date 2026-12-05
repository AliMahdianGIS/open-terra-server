from pathlib import Path

import pytest
from django.db import IntegrityError
from django.http import FileResponse, Http404
from django.test import Client, override_settings
from pyproj import CRS

from apps.core.models import Layer
from apps.core.tiles import resolve_tile_file


def test_health() -> None:
    response = Client().get("/api/health/")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


@override_settings(CESIUM_ION_TOKEN="")
def test_map_config_without_token() -> None:
    response = Client().get("/api/map-config/")
    assert response.status_code == 200
    assert response.json() == {"cesium_ion_token": ""}


@override_settings(CESIUM_ION_TOKEN="abc")
def test_map_config_with_token() -> None:
    assert Client().get("/api/map-config/").json() == {"cesium_ion_token": "abc"}


@pytest.mark.django_db
@pytest.mark.parametrize(
    ("name", "epsg_code"),
    [
        ("berlin-lod2", 25833),  # ETRS89 / UTM 33N
        ("tokyo-plateau", 6697),  # JGD2011 + JGD2011 height
        ("melbourne-mesh", 7855),  # GDA2020 / MGA 55
        ("local-engineering", None),  # CRS with no EPSG code
    ],
)
def test_layer_roundtrip(name: str, epsg_code: int | None) -> None:
    Layer.objects.create(
        name=name,
        title=name.replace("-", " ").title(),
        source_path=f"data/{name}/source",
        tileset_path=f"data/{name}/tiles/tileset.json",
        epsg_code=epsg_code,
    )
    layer = Layer.objects.get(name=name)
    assert layer.epsg_code == epsg_code
    assert layer.tileset_path.endswith("tileset.json")
    assert str(layer) == layer.title


@pytest.mark.django_db
def test_layer_name_is_unique() -> None:
    fields = {"title": "A", "source_path": "a", "tileset_path": "a/tileset.json"}
    Layer.objects.create(name="dup", **fields)
    with pytest.raises(IntegrityError):
        Layer.objects.create(name="dup", **fields)


# --- Tile serving -------------------------------------------------------------------------
# Varied layouts: converters name the root JSON and nest tiles differently.
TILESET_LAYOUTS = {
    "flat": ("tileset.json", ["0.glb", "1.b3dm"]),
    "nested-lods": ("tileset.json", ["LOD-0/Mesh-XL-YL.glb", "LOD-2/a/b/Mesh-XR-YR.glb"]),
    "custom-root": ("layer.json", ["tiles/root.b3dm", "tiles/subtrees/0.0.0.subtree"]),
    "unicode-names": ("tileset.json", ["bâtiments/tuile 1.glb"]),
}


def make_tileset(tmp_path, name: str) -> tuple[Layer, list[str]]:
    root_name, files = TILESET_LAYOUTS[name]
    folder = tmp_path / name / "out"
    for rel in [root_name, *files]:
        f = folder / rel
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_bytes(f"content of {rel}".encode())
    layer = Layer.objects.create(
        name=name,
        title=name,
        source_path=str(tmp_path / name / "src"),
        tileset_path=str(folder / root_name),
    )
    return layer, [root_name, *files]


def get_tile(name: str, rel: str) -> FileResponse:
    return Client().get(f"/api/layers/{name}/tiles/{rel}")


@pytest.mark.django_db
@pytest.mark.parametrize("layout", sorted(TILESET_LAYOUTS))
def test_tiles_served_for_every_layout(tmp_path: Path, layout: str) -> None:
    _, files = make_tileset(tmp_path, layout)
    for rel in files:
        response = get_tile(layout, rel)
        assert response.status_code == 200, rel
        assert b"".join(response.streaming_content) == f"content of {rel}".encode()


@pytest.mark.django_db
@pytest.mark.parametrize(
    ("rel", "content_type"),
    [
        ("layer.json", "application/json"),
        ("tiles/root.b3dm", "application/octet-stream"),
        ("tiles/subtrees/0.0.0.subtree", "application/octet-stream"),
    ],
)
def test_tile_content_types(tmp_path: Path, rel: str, content_type: str) -> None:
    make_tileset(tmp_path, "custom-root")
    assert get_tile("custom-root", rel)["Content-Type"] == content_type


@pytest.mark.django_db
def test_glb_content_type(tmp_path: Path) -> None:
    make_tileset(tmp_path, "flat")
    assert get_tile("flat", "0.glb")["Content-Type"] == "model/gltf-binary"


@pytest.mark.django_db
@pytest.mark.parametrize(
    "rel",
    [
        "missing.glb",
        "LOD-0",  # a folder, not a file
        "../src/secret.txt",
        "..%2Fsrc%2Fsecret.txt",
        "LOD-0/../../src/secret.txt",
    ],
)
def test_tiles_outside_or_missing_are_404(tmp_path: Path, rel: str) -> None:
    make_tileset(tmp_path, "nested-lods")
    secret = tmp_path / "nested-lods" / "src" / "secret.txt"
    secret.parent.mkdir(parents=True)
    secret.write_text("secret")
    assert get_tile("nested-lods", rel).status_code == 404


@pytest.mark.django_db
def test_absolute_path_is_refused(tmp_path: Path) -> None:
    layer, _ = make_tileset(tmp_path, "flat")
    outside = tmp_path / "outside.txt"
    outside.write_text("x")
    with pytest.raises(Http404):
        resolve_tile_file(layer, str(outside))


@pytest.mark.django_db
def test_unknown_layer_is_404() -> None:
    assert get_tile("no-such-layer", "tileset.json").status_code == 404


@pytest.mark.django_db
def test_tiles_are_read_only(tmp_path: Path) -> None:
    make_tileset(tmp_path, "flat")
    assert Client().post("/api/layers/flat/tiles/0.glb").status_code == 405


# --- Layer list ---------------------------------------------------------------------------
@pytest.mark.django_db
def test_layer_list_empty() -> None:
    response = Client().get("/api/layers/")
    assert response.status_code == 200
    assert response.json() == []


@pytest.mark.django_db
def test_layer_list_links_to_served_tilesets(tmp_path: Path) -> None:
    epsg_codes = {"flat": 32633, "nested-lods": 2193, "custom-root": None, "unicode-names": 4978}
    for name in TILESET_LAYOUTS:
        layer, _ = make_tileset(tmp_path, name)
        layer.epsg_code = epsg_codes[name]
        layer.save()

    body = Client().get("/api/layers/").json()
    assert [item["name"] for item in body] == sorted(TILESET_LAYOUTS)
    for item in body:
        root_name = TILESET_LAYOUTS[item["name"]][0]
        assert item["epsg_code"] == epsg_codes[item["name"]]
        assert item["tileset_url"] == f"/api/layers/{item['name']}/tiles/{root_name}"
        assert set(item) == {"name", "title", "epsg_code", "tileset_url"}  # no disk paths
        tileset = Client().get(item["tileset_url"])
        assert tileset.status_code == 200
        assert b"".join(tileset.streaming_content) == f"content of {root_name}".encode()


@pytest.mark.parametrize(
    ("query", "name", "units"),
    [
        ("EPSG:25832", "ETRS89 / UTM zone 32N", ["metre"]),
        ("6697", "JGD2011 + JGD2011 (vertical) height", ["degree", "metre"]),
        ("EPSG:2263", "NAD83 / New York Long Island (ftUS)", ["US survey foot"]),
        ("EPSG:4978", "WGS 84", ["metre"]),
        ("EPSG:7855", "GDA2020 / MGA zone 55", ["metre"]),
    ],
)
def test_crs_info(query: str, name: str, units: list[str]) -> None:
    response = Client().get("/api/crs/", {"q": query})
    assert response.status_code == 200
    body = response.json()
    assert body["known"] is True
    assert body["name"] == name
    assert body["units"] == units
    assert body["area_of_use"]


def test_crs_info_from_wkt() -> None:
    wkt = CRS.from_epsg(32633).to_wkt()
    assert Client().get("/api/crs/", {"q": wkt}).json()["name"] == "WGS 84 / UTM zone 33N"


@pytest.mark.parametrize("query", ["74", "EPSG:999999", "not a crs", "/etc/passwd", "C:/x.prj"])
def test_crs_info_unknown(query: str) -> None:
    response = Client().get("/api/crs/", {"q": query})
    assert response.status_code == 200
    assert response.json() == {"known": False, "name": None, "units": [], "area_of_use": None}


def test_crs_info_needs_query() -> None:
    assert Client().get("/api/crs/", {"q": " "}).status_code == 400
