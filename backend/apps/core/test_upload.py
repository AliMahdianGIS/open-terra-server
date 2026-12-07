"""POST /api/layers/: upload a zip of OBJ files, convert it and add a layer.

Uses the fake Obj2Tiles from the conversion tests, so it runs without .NET, and runs the
Celery task in the request (see conftest.py). The datasets are the synthetic boxes placed in
many CRSs around the world.
"""

import io
import json
import zipfile
from pathlib import Path

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import Client, override_settings

from apps.conversion.tests.helpers import SITES, Site, write_box_obj, write_prj
from apps.core.models import Layer


def dataset_zip(tmp_path: Path, site: Site, *, prj: bool = True, parts: int = 1,
                folder: str = "") -> SimpleUploadedFile:  # fmt: skip
    src = tmp_path / f"src-{site.id}"
    src.mkdir(parents=True)
    for i in range(parts):
        sub = src / folder / f"tile_{i}"
        sub.mkdir(parents=True)
        write_box_obj(sub / "model.obj", site.box_corners())
        if prj:
            write_prj(sub / "model.prj", site.crs, "WKT2_2019")
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as zf:
        for f in src.rglob("*"):
            if f.is_file():
                zf.write(f, f.relative_to(src).as_posix())
    return SimpleUploadedFile(f"{site.id}.zip", buffer.getvalue(), "application/zip")


def post(**fields) -> dict:
    """Upload and follow the job to its end. A succeeded job reads as status 201 with the
    layer, a failed one as 400 with the job's error, like a synchronous request would."""
    response = Client().post("/api/layers/", fields)
    body = response.json()
    if response.status_code != 202:
        return {"status": response.status_code, **body}
    job = Client().get(f"/api/jobs/{body['id']}/").json()
    if job["status"] == "succeeded":
        return {"status": 201, **job["layer"], "warnings": job["warnings"]}
    return {"status": 400, "detail": job["error"], "job": job}


def axis_order(site: Site) -> str:
    return "crs" if site.stored_northing_first else "xy"


@pytest.mark.django_db
@pytest.mark.parametrize("site", SITES, ids=lambda s: s.id)
def test_upload_creates_a_served_layer(tmp_path: Path, layers_dir: Path, site: Site) -> None:
    body = post(file=dataset_zip(tmp_path, site), title=site.id, axis_order=axis_order(site))
    assert body["status"] == 201, body
    layer = Layer.objects.get(name=body["name"])
    assert layer.epsg_code == site.crs.to_epsg()
    assert Path(layer.tileset_path).is_relative_to(layers_dir)
    assert not (layers_dir / layer.name / "upload.zip").exists()

    tileset = Client().get(body["tileset_url"])
    assert tileset.status_code == 200
    assert "transform" in json.loads(b"".join(tileset.streaming_content))["root"]
    assert [x["name"] for x in Client().get("/api/layers/").json()] == [layer.name]


@pytest.mark.django_db
def test_multi_part_zip_in_a_top_folder(tmp_path: Path) -> None:
    site = SITES[1]
    body = post(file=dataset_zip(tmp_path, site, parts=3, folder="City Model"), title="Parts")
    assert body["status"] == 201, body
    root = Path(Layer.objects.get(name="parts").tileset_path)
    assert len(json.loads(root.read_text(encoding="utf-8"))["root"]["children"]) == 3


@pytest.mark.django_db
@pytest.mark.parametrize("crs", ["EPSG:7855", "7855"])
def test_crs_given_when_the_zip_has_no_prj(tmp_path: Path, crs: str) -> None:
    site = next(s for s in SITES if s.epsg == 7855)
    body = post(file=dataset_zip(tmp_path, site, prj=False), title="No prj", crs=crs)
    assert body["status"] == 201, body
    assert body["epsg_code"] == 7855


@pytest.mark.django_db
def test_crs_as_wkt_without_epsg_code(tmp_path: Path) -> None:
    site = SITES[0]
    wkt = site.crs.to_wkt("WKT1_ESRI").replace('"WGS_1984_UTM_Zone_33N"', '"My local grid"')
    body = post(file=dataset_zip(tmp_path, site, prj=False), title="Local", crs=wkt)
    assert body["status"] == 201, body


@pytest.mark.django_db
def test_missing_crs_is_a_clear_error_and_leaves_nothing(tmp_path: Path, layers_dir) -> None:
    body = post(file=dataset_zip(tmp_path, SITES[0], prj=False), title="No CRS")
    assert body["status"] == 400
    assert "CRS" in body["detail"]
    assert not Layer.objects.exists()
    assert list(layers_dir.iterdir()) == []


@pytest.mark.django_db
def test_file_paths_are_not_accepted_as_crs(tmp_path: Path) -> None:
    prj = tmp_path / "server.prj"
    write_prj(prj, SITES[0].crs)
    body = post(file=dataset_zip(tmp_path, SITES[0], prj=False), title="X", crs=str(prj))
    assert body["status"] == 400
    assert "crs" in body


@pytest.mark.django_db
def test_names_are_unique(tmp_path: Path) -> None:
    site = SITES[0]
    first = post(file=dataset_zip(tmp_path / "a", site), title="Old Town")
    second = post(file=dataset_zip(tmp_path / "b", site), title="Old Town")
    assert (first["name"], second["name"]) == ("old-town", "old-town-2")
    taken = post(file=dataset_zip(tmp_path / "c", site), title="Again", name="old-town")
    assert taken["status"] == 400
    assert "already exists" in taken["detail"]


@pytest.mark.django_db
def test_non_ascii_title_gets_a_usable_name(tmp_path: Path) -> None:
    body = post(file=dataset_zip(tmp_path, SITES[6]), title="東京駅", axis_order="crs")
    assert body["status"] == 201, body
    assert body["name"] == "layer"
    assert Layer.objects.get(name="layer").title == "東京駅"


@pytest.mark.django_db
@pytest.mark.parametrize(
    ("filename", "content", "field"),
    [
        ("model.obj", b"v 0 0 0", "file"),  # not a zip by name
    ],
)
def test_bad_file_is_a_validation_error(filename: str, content: bytes, field: str) -> None:
    body = post(file=SimpleUploadedFile(filename, content), title="X")
    assert body["status"] == 400
    assert field in body


@pytest.mark.django_db
@pytest.mark.parametrize(
    ("entries", "message"),
    [
        ({"readme.txt": b"hi"}, "No .obj files"),
        ({"../evil.obj": b"v 0 0 0"}, "outside"),
    ],
)
def test_bad_zip_contents(layers_dir: Path, entries: dict[str, bytes], message: str) -> None:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as zf:
        for name, data in entries.items():
            zf.writestr(name, data)
    body = post(file=SimpleUploadedFile("x.zip", buffer.getvalue()), title="X")
    assert body["status"] == 400
    assert message in body["detail"]
    assert list(layers_dir.iterdir()) == []


@pytest.mark.django_db
def test_missing_converter_fails_the_job(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.undo()
    with override_settings(OBJ2TILES_PATH=str(tmp_path / "no-such-obj2tiles")):
        body = post(file=dataset_zip(tmp_path, SITES[0]), title="X")
    assert body["status"] == 400
    assert "OBJ2TILES_PATH" in body["detail"]


@pytest.mark.django_db
def test_logged_in_upload_needs_and_accepts_the_csrf_header(tmp_path: Path) -> None:
    # A Django session (e.g. from /admin/) makes DRF enforce CSRF. The web app sends the
    # csrftoken cookie back as X-CSRFToken.
    from django.contrib.auth.models import User

    client = Client(enforce_csrf_checks=True)
    client.force_login(User.objects.create_user("publisher", password="x"))
    client.get("/admin/login/")  # sets the csrftoken cookie
    token = client.cookies["csrftoken"].value
    site = SITES[0]

    without = client.post("/api/layers/", {"file": dataset_zip(tmp_path / "a", site), "title": "A"})
    assert without.status_code == 403
    # As the Vite dev proxy sends it: Host rewritten to the backend, Origin the dev server.
    with_header = client.post(
        "/api/layers/",
        {"file": dataset_zip(tmp_path / "b", site), "title": "B"},
        headers={"X-CSRFToken": token, "Origin": "http://127.0.0.1:5173"},
        HTTP_HOST="127.0.0.1:8000",
    )
    assert with_header.status_code == 202, with_header.content
