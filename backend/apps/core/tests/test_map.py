import pytest
from django.test import Client, override_settings
from pyproj import CRS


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
