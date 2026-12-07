import shutil

from django.conf import settings
from django.shortcuts import get_object_or_404
from drf_spectacular.utils import OpenApiParameter, extend_schema, inline_serializer
from kombu.exceptions import OperationalError
from pyproj.exceptions import CRSError
from rest_framework import serializers, status
from rest_framework.decorators import api_view, parser_classes, permission_classes
from rest_framework.parsers import MultiPartParser
from rest_framework.permissions import AllowAny
from rest_framework.request import Request
from rest_framework.response import Response

from apps.conversion.obj_to_3dtiles import ObjOptions
from apps.conversion.runner import ConversionError
from apps.core.models import Job, Layer
from apps.core.publish import start_job
from apps.core.serializers import (
    JobSerializer,
    LayerSerializer,
    LayerUploadSerializer,
    crs_from_text,
)
from apps.core.tasks import convert_layer

ErrorSerializer = inline_serializer("Error", {"detail": serializers.CharField()})


@extend_schema(
    responses=inline_serializer("Health", {"status": serializers.CharField()}),
)
@api_view(["GET"])
@permission_classes([AllowAny])
def health(request: Request) -> Response:
    return Response({"status": "ok"})


@extend_schema(
    responses=inline_serializer(
        "MapConfig",
        {"cesium_ion_token": serializers.CharField(allow_blank=True)},
    ),
)
@api_view(["GET"])
@permission_classes([AllowAny])
def map_config(request: Request) -> Response:
    """Settings the web map needs at startup. An empty token means: use the OSM fallback."""
    return Response({"cesium_ion_token": settings.CESIUM_ION_TOKEN})


@extend_schema(
    parameters=[
        OpenApiParameter("q", str, required=True, description="EPSG code, WKT or PROJJSON.")
    ],
    responses={
        200: inline_serializer(
            "CrsInfo",
            {
                "known": serializers.BooleanField(),
                "name": serializers.CharField(allow_null=True),
                "units": serializers.ListField(child=serializers.CharField()),
                "area_of_use": serializers.CharField(allow_null=True),
            },
        ),
        400: ErrorSerializer,
    },
)
@api_view(["GET"])
@permission_classes([AllowAny])
def crs_info(request: Request) -> Response:
    """Describe a CRS as the user types it, so the upload form can check it early.

    An unknown CRS is a normal answer here (half-typed codes), so it is a 200 with known=false.
    """
    text = request.query_params.get("q", "")
    if not text.strip():
        return Response({"detail": "Give a CRS in ?q="}, status=status.HTTP_400_BAD_REQUEST)
    try:
        crs = crs_from_text(text)
    except CRSError:
        return Response({"known": False, "name": None, "units": [], "area_of_use": None})
    units = list(dict.fromkeys(axis.unit_name for axis in crs.axis_info))
    area = crs.area_of_use.name if crs.area_of_use else None
    return Response({"known": True, "name": crs.name, "units": units, "area_of_use": area})


@extend_schema(methods=["GET"], responses=LayerSerializer(many=True))
@extend_schema(
    methods=["POST"],
    request={"multipart/form-data": LayerUploadSerializer},
    responses={202: JobSerializer, 400: ErrorSerializer, 503: ErrorSerializer},
    description="Upload a zip of OBJ files to convert to 3D Tiles and add as a layer. "
    "Returns the conversion job; follow it at /api/jobs/{id}/.",
)
@api_view(["GET", "POST"])
@permission_classes([AllowAny])
@parser_classes([MultiPartParser])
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
        job = start_job(data["file"], data["title"], options, data.get("name"))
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


@extend_schema(responses=JobSerializer(many=True))
@api_view(["GET"])
@permission_classes([AllowAny])
def job_list(request: Request) -> Response:
    """Jobs still queued or running, and failed ones not yet dismissed. Succeeded jobs show up
    as layers instead."""
    jobs = Job.objects.filter(status__in=[*Job.ACTIVE, Job.Status.FAILED]).select_related("layer")
    return Response(JobSerializer(jobs, many=True).data)


@extend_schema(methods=["GET"], responses=JobSerializer)
@extend_schema(
    methods=["DELETE"],
    responses={202: JobSerializer, 204: None},
    description="Cancel a queued or running job (202; a running one stops shortly after), "
    "or dismiss a finished one (204).",
)
@api_view(["GET", "DELETE"])
@permission_classes([AllowAny])
def job_detail(request: Request, job_id: str) -> Response:
    job = get_object_or_404(Job.objects.select_related("layer"), pk=job_id)
    if request.method == "GET":
        return Response(JobSerializer(job).data)
    # A queued job is cancelled here, unless a worker takes it at this moment.
    if Job.objects.filter(pk=job.pk, status=Job.Status.QUEUED).update(status=Job.Status.CANCELLED):
        shutil.rmtree(job.folder, ignore_errors=True)
    elif job.status == Job.Status.RUNNING or job.status == Job.Status.QUEUED:
        Job.objects.filter(pk=job.pk).update(cancel_requested=True)
    else:
        job.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)
    job.refresh_from_db()
    return Response(JobSerializer(job).data, status=status.HTTP_202_ACCEPTED)
