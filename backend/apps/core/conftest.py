import sys
from pathlib import Path

import pytest
from django.test import override_settings

FAKE = [sys.executable, str(Path(__file__).parents[1] / "conversion/tests/fake_obj2tiles.py")]


@pytest.fixture(autouse=True)
def layers_dir(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    """Layers go to a temporary folder and are converted by the fake Obj2Tiles."""
    monkeypatch.setattr("apps.conversion.obj_to_3dtiles.obj2tiles_command", lambda: FAKE)
    with override_settings(LAYERS_DIR=tmp_path / "layers"):
        yield tmp_path / "layers"
