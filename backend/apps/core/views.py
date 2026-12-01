from django.conf import settings
from drf_spectacular.utils import extend_schema, inline_serializer
from rest_framework import serializers, status
from rest_framework.decorators import api_view, parser_classes, permission_classes
from rest_framework.parsers import MultiPartParser
from rest_framework.permissions import AllowAny
from rest_framework.request import Request
from rest_framework.response import Response

from apps.conversion.obj_to_3dtiles import ObjOptions
from apps.conversion.runner import ConversionError, ToolNotFoundError
from apps.core.models import Layer
from apps.core.publish import publish_obj_zip
from apps.core.serializers import LayerCreatedSerializer, LayerSerializer, LayerUploadSerializer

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


@extend_schema(methods=["GET"], responses=LayerSerializer(many=True))
@extend_schema(
    methods=["POST"],
    request={"multipart/form-data": LayerUploadSerializer},
    responses={201: LayerCreatedSerializer, 400: ErrorSerializer, 503: ErrorSerializer},
    description="Upload a zip of OBJ files, convert it to 3D Tiles and add it as a layer. "
    "The request returns when the conversion has finished.",
)
@api_view(["GET", "POST"])
@permission_classes([AllowAny])
@parser_classes([MultiPartParser])
def layer_list(request: Request) -> Response:
    """GET: all layers, each with the URL of its root tileset JSON. POST: publish a new layer."""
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
        published = publish_obj_zip(data["file"], data["title"], options, data.get("name"))
    except ToolNotFoundError as exc:
        return Response({"detail": str(exc)}, status=status.HTTP_503_SERVICE_UNAVAILABLE)
    except ConversionError as exc:
        return Response({"detail": str(exc)}, status=status.HTTP_400_BAD_REQUEST)
    body = {**LayerSerializer(published.layer).data, "warnings": published.warnings}
    return Response(body, status=status.HTTP_201_CREATED)
