from django.db import models


class Layer(models.Model):
    """A 3D dataset that has been converted to a 3D Tiles tileset."""

    name = models.SlugField(
        max_length=100, unique=True, help_text="Unique machine name, used in URLs."
    )
    title = models.CharField(max_length=255, help_text="Human-readable title.")
    source_path = models.CharField(
        max_length=1024, help_text="Path of the source dataset (file or folder)."
    )
    tileset_path = models.CharField(
        max_length=1024, help_text="Path of the converted tileset.json."
    )
    epsg_code = models.PositiveIntegerField(
        null=True,
        blank=True,
        help_text="EPSG code of the source CRS. Empty if the CRS has no EPSG code.",
    )

    class Meta:
        ordering = ["name"]

    def __str__(self) -> str:
        return self.title or self.name
