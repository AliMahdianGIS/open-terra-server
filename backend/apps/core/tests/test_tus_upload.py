"""Resumable uploads through tusd (P3.2): the pre-create hook, and publishing a finished zip.

tusd isn't run here: ``store`` writes an upload the way tusd's file store does (``<id>`` and
``<id>.info``, whose Offset tusd leaves at 0). The datasets are the synthetic boxes placed in
many CRSs around the world.
"""

import io
import json
import uuid
import zipfile
from pathlib import Path

import pytest
from django.test import Client, override_settings

from apps.conversion.tests.helpers import SITES, Site, write_box_obj, write_prj
from apps.core.models import Layer


@pytest.fixture(autouse=True)
def tus_dir(tmp_path: Path):
    folder = tmp_path / "tus"
    folder.mkdir()
    with override_settings(TUS_UPLOAD_DIR=folder):
        yield folder


def store(tus_dir: Path, filename: str, data: bytes, *, received: int | None = None) -> str:
    """Save an upload as tusd does; ``received`` bytes of it (default: all) have arrived."""
    upload_id = uuid.uuid4().hex
    (tus_dir / upload_id).write_bytes(data[:received])
    info = {
        "ID": upload_id,
        "Size": len(data),
        "SizeIsDeferred": False,
        "Offset": 0,
        "MetaData": {"filename": filename},
        "IsPartial": False,
        "IsFinal": False,
        "PartialUploads": None,
        "Storage": {"Type": "filestore"},
    }
    (tus_dir / f"{upload_id}.info").write_text(json.dumps(info), encoding="utf-8")
    return upload_id


def dataset_zip(tmp_path: Path, site: Site, *, parts: int = 1) -> bytes:
    src = tmp_path / f"src-{site.id}"
    for i in range(parts):
        sub = src / f"tile_{i}"
        sub.mkdir(parents=True)
        write_box_obj(sub / "model.obj", site.box_corners())
        write_prj(sub / "model.prj", site.crs, "WKT2_2019")
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as zf:
        for f in src.rglob("*"):
            if f.is_file():
                zf.write(f, f.relative_to(src).as_posix())
    return buffer.getvalue()


def publish(**fields) -> dict:
    """POST the upload as the web app does (JSON) and follow the job to its end."""
    response = Client().post("/api/layers/", fields, content_type="application/json")
    body = response.json()
    if response.status_code != 202:
        return {"status": response.status_code, **body}
    job = Client().get(f"/api/jobs/{body['id']}/").json()
    if job["status"] == "succeeded":
        return {"status": 201, **job["layer"]}
    return {"status": 400, "detail": job["error"]}


def axis_order(site: Site) -> str:
    return "crs" if site.stored_northing_first else "xy"


@pytest.mark.django_db
@pytest.mark.parametrize("site", SITES, ids=lambda s: s.id)
def test_tus_zip_creates_a_layer(
    tmp_path: Path, tus_dir: Path, layers_dir: Path, site: Site
) -> None:
    upload = store(tus_dir, f"{site.id}.zip", dataset_zip(tmp_path, site, parts=2))
    body = publish(upload=upload, title=site.id, axis_order=axis_order(site))
    assert body["status"] == 201, body
    layer = Layer.objects.get(name=body["name"])
    assert layer.epsg_code == site.crs.to_epsg()
    root = json.loads(Path(layer.tileset_path).read_text(encoding="utf-8"))
    assert len(root["root"]["children"]) == 2
    assert not (layers_dir / layer.name / "upload.zip").exists()
    assert list(tus_dir.iterdir()) == []


@pytest.mark.django_db
@pytest.mark.parametrize(
    ("make_upload", "message"),
    [
        (lambda d: store(d, "city.zip", b"PK\x03\x04 zip", received=3), "not finished"),
        (lambda d: uuid.uuid4().hex, "not found"),
        (lambda d: store(d, "model.obj", b"v 0 0 0\n"), "not a .zip"),
    ],
    ids=["unfinished", "unknown", "not-zip"],
)
def test_bad_uploads_are_refused_and_leave_nothing(
    tus_dir: Path, layers_dir: Path, make_upload, message: str
) -> None:
    upload = make_upload(tus_dir)
    before = sorted(tus_dir.iterdir())
    body = publish(upload=upload, title="X", crs="EPSG:4326")
    assert body["status"] == 400
    assert message in body["detail"]
    assert not Layer.objects.exists()
    assert list(layers_dir.glob("*")) == []
    assert sorted(tus_dir.iterdir()) == before


@pytest.mark.django_db
@pytest.mark.parametrize(
    "fields",
    [{}, {"upload": "../../etc/passwd"}, {"upload": ""}],
    ids=["neither", "bad-id", "empty"],
)
def test_upload_id_is_validated(fields: dict) -> None:
    assert publish(title="X", **fields)["status"] == 400


def hook(upload: dict, hook_type: str = "pre-create") -> dict:
    event = {
        "Type": hook_type,
        "Event": {
            "Upload": {
                "ID": "",
                "Size": 100,
                "SizeIsDeferred": False,
                "Offset": 0,
                "MetaData": {"filename": "city.zip"},
                "IsPartial": False,
                "IsFinal": False,
                **upload,
            },
            "HTTPRequest": {"Method": "POST", "URI": "/files/", "Header": {}},
        },
    }
    response = Client().post("/api/uploads/tus-hook/", event, content_type="application/json")
    assert response.status_code == 200
    return response.json()


def test_hook_accepts_a_zip() -> None:
    assert hook({}) == {}
    assert hook({"MetaData": {"filename": "Straße 東京.ZIP"}}) == {}
    assert hook({"Size": 10**12}, hook_type="post-finish") == {}


@pytest.mark.parametrize(
    ("upload", "status", "message"),
    [
        ({"Size": 2001}, 413, "upload limit"),
        ({"SizeIsDeferred": True}, 400, "size"),
        ({"IsPartial": True}, 400, "Partial"),
        ({"MetaData": {"filename": "model.obj"}}, 400, ".zip"),
        ({"MetaData": {}}, 400, ".zip"),
    ],
)
def test_hook_refuses_bad_uploads(upload: dict, status: int, message: str) -> None:
    with override_settings(UPLOAD_MAX_BYTES=2000):
        answer = hook(upload)
    assert answer["RejectUpload"] is True
    assert answer["HTTPResponse"]["StatusCode"] == status
    assert message in json.loads(answer["HTTPResponse"]["Body"])["detail"]
