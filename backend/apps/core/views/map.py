"""Settings and lookups the web map needs: health, map config and CRS descriptions."""

from django.conf import settings
from drf_spectacular.utils import OpenApiParameter, extend_schema, inline_serializer
from pyproj.exceptions import CRSError
from rest_framework import serializers, status
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import AllowAny
from rest_framework.request import Request
from rest_framework.response import Response

from apps.core.serializers import ErrorSerializer, crs_from_text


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
