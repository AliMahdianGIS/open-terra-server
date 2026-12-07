from pathlib import Path

from django.core.files.uploadedfile import UploadedFile
from django.urls import reverse
from drf_spectacular.utils import inline_serializer
from pyproj import CRS
from pyproj.exceptions import CRSError
from rest_framework import serializers

from apps.core.models import Job, Layer
from apps.core.uploads import ID_PATTERN

ErrorSerializer = inline_serializer("Error", {"detail": serializers.CharField()})


def crs_from_text(text: str) -> CRS:
    """Parse a CRS typed by a user: EPSG code (bare or ``EPSG:xxxx``), WKT or PROJJSON.

    Unlike the converter's ``parse_crs``, never reads server file paths. Raises ``CRSError``.
    """
    text = text.strip()
    return CRS.from_user_input(f"EPSG:{text}" if text.isdigit() else text)


class LayerSerializer(serializers.ModelSerializer):
    """A layer as the web map sees it. Disk paths stay on the server."""

    tileset_url = serializers.SerializerMethodField()

    class Meta:
        model = Layer
        fields = ["name", "title", "epsg_code", "tileset_url"]

    def get_tileset_url(self, layer: Layer) -> str:
        """URL of the layer's root tileset JSON, served by the tiles endpoint."""
        return reverse(
            "layer-tiles", kwargs={"name": layer.name, "path": Path(layer.tileset_path).name}
        )


class JobSerializer(serializers.ModelSerializer):
    """A conversion job: where it is, and its layer once it has succeeded."""

    warnings = serializers.ListField(child=serializers.CharField())
    layer = LayerSerializer(allow_null=True)

    class Meta:
        model = Job
        fields = ["id", "title", "status", "step", "progress", "error", "warnings", "layer"]


class LayerUploadSerializer(serializers.Serializer):
    """A zip of OBJ files to publish as a layer, with conversion settings. The zip comes in
    ``file``, or as a finished tus upload named in ``upload``."""

    file = serializers.FileField(
        required=False, help_text="Zip archive with the OBJ files (.mtl, textures, .prj)."
    )
    upload = serializers.RegexField(
        ID_PATTERN, required=False, help_text="ID of a finished tus upload (at /files/) of a zip."
    )
    title = serializers.CharField(max_length=255)
    name = serializers.SlugField(
        max_length=100,
        required=False,
        allow_blank=True,
        help_text="Machine name used in URLs. Default: derived from the title.",
    )
    crs = serializers.CharField(
        required=False,
        allow_blank=True,
        help_text="Source CRS: EPSG code (e.g. EPSG:25833), WKT or PROJJSON. "
        "Default: read the .prj file(s) in the zip.",
    )
    axis_order = serializers.ChoiceField(choices=["auto", "xy", "crs"], default="auto")
    up_axis = serializers.ChoiceField(choices=["z", "y"], default="z")
    height_offset = serializers.FloatField(default=0.0)
    height_unit_factor = serializers.FloatField(required=False, allow_null=True, min_value=1e-9)

    def validate_file(self, value: UploadedFile) -> UploadedFile:
        if not value.name.lower().endswith(".zip"):
            raise serializers.ValidationError("Upload a .zip file.")
        return value

    def validate(self, attrs: dict) -> dict:
        if ("file" in attrs) == ("upload" in attrs):
            raise serializers.ValidationError("Give either file or upload.")
        return attrs

    def validate_crs(self, value: str) -> CRS | None:
        # Parsed here, not by the converter, which also accepts server file paths.
        if not value.strip():
            return None
        try:
            return crs_from_text(value)
        except CRSError as exc:
            raise serializers.ValidationError(f"Not a CRS PROJ understands: {exc}") from exc
