import sys
from pathlib import Path

import pytest
from django.test import override_settings

from apps.conversion.tests.helpers import FAKE_OTGEO

FAKE = [sys.executable, str(Path(__file__).parents[2] / "conversion/tests/fake_obj2tiles.py")]


@pytest.fixture(autouse=True)
def layers_dir(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    """Layers go to a temporary folder and are converted by the fake Obj2Tiles."""
    monkeypatch.setattr("apps.conversion.obj_to_3dtiles.obj2tiles_command", lambda: FAKE)
    monkeypatch.setattr("apps.conversion.obj_to_3dtiles.otgeo_command", lambda: FAKE_OTGEO)
    with override_settings(LAYERS_DIR=tmp_path / "layers"):
        yield tmp_path / "layers"
