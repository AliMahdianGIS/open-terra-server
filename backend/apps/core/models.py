import uuid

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


class Job(models.Model):
    """A background conversion of an uploaded zip into a layer."""

    class Status(models.TextChoices):
        QUEUED = "queued"
        RUNNING = "running"
        SUCCEEDED = "succeeded"
        FAILED = "failed"
        CANCELLED = "cancelled"

    ACTIVE = (Status.QUEUED, Status.RUNNING)

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    title = models.CharField(max_length=255)
    name = models.SlugField(max_length=100, help_text="Name of the layer it creates.")
    folder = models.CharField(max_length=1024, help_text="The layer's folder, with upload.zip.")
    options = models.JSONField(help_text="Conversion options (ObjOptions fields).")
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.QUEUED)
    step = models.CharField(max_length=255, blank=True, help_text="What the job is doing now.")
    progress = models.FloatField(default=0.0, help_text="0..1")
    error = models.TextField(blank=True)
    warnings = models.JSONField(default=list)
    cancel_requested = models.BooleanField(default=False)
    layer = models.ForeignKey(Layer, null=True, blank=True, on_delete=models.SET_NULL)
    created = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["created"]

    def __str__(self) -> str:
        return f"{self.title} ({self.status})"
