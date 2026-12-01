from pathlib import Path

from django.urls import reverse
from rest_framework import serializers

from apps.core.models import Layer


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
