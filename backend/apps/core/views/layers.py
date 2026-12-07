import shutil

from drf_spectacular.utils import extend_schema
from kombu.exceptions import OperationalError
from rest_framework import status
from rest_framework.decorators import api_view, parser_classes, permission_classes
from rest_framework.parsers import JSONParser, MultiPartParser
from rest_framework.permissions import AllowAny
from rest_framework.request import Request
from rest_framework.response import Response

from apps.conversion.obj_to_3dtiles import ObjOptions
from apps.conversion.runner import ConversionError
from apps.core.models import Layer
from apps.core.publish import start_job
from apps.core.serializers import (
    ErrorSerializer,
    JobSerializer,
    LayerSerializer,
    LayerUploadSerializer,
)
from apps.core.tasks import convert_layer


@extend_schema(methods=["GET"], responses=LayerSerializer(many=True))
@extend_schema(
    methods=["POST"],
    request={
        "application/json": LayerUploadSerializer,
        "multipart/form-data": LayerUploadSerializer,
    },
    responses={202: JobSerializer, 400: ErrorSerializer, 503: ErrorSerializer},
    description="Publish a zip of OBJ files, converted to 3D Tiles, as a layer: sent as file, "
    "or uploaded through tus and named in upload. Returns the conversion job; follow it at "
    "/api/jobs/{id}/.",
)
@api_view(["GET", "POST"])
@permission_classes([AllowAny])
@parser_classes([JSONParser, MultiPartParser])
def layer_list(request: Request) -> Response:
    """GET: all layers, each with the URL of its root tileset JSON. POST: queue a new layer."""
    if request.method == "GET":
        return Response(LayerSerializer(Layer.objects.all(), many=True).data)

    upload = LayerUploadSerializer(data=request.data)
    upload.is_valid(raise_exception=True)
    data = upload.validated_data
    options = ObjOptions(
        crs=data.get("crs"),
        axis_order=data["axis_order"],
        up_axis=data["up_axis"],
        height_offset=data["height_offset"],
        height_unit_factor=data.get("height_unit_factor"),
    )
    try:
        upload = data["file"] if "file" in data else data["upload"]
        job = start_job(upload, data["title"], options, data.get("name"))
    except ConversionError as exc:
        return Response({"detail": str(exc)}, status=status.HTTP_400_BAD_REQUEST)
    try:
        convert_layer.delay(str(job.pk))
    except OperationalError:
        shutil.rmtree(job.folder, ignore_errors=True)
        job.delete()
        detail = "The job queue (Redis) can't be reached, so the layer can't be converted."
        return Response({"detail": detail}, status=status.HTTP_503_SERVICE_UNAVAILABLE)
    return Response(JobSerializer(job).data, status=status.HTTP_202_ACCEPTED)
