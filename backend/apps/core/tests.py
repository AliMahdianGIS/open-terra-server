import pytest
from django.db import IntegrityError
from django.test import Client, override_settings

from apps.core.models import Layer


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
