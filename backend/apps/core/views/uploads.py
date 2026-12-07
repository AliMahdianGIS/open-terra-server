"""tusd's HTTP hook (P3.2): tusd asks Django here whether to accept each new upload."""

import json

from drf_spectacular.utils import extend_schema
from rest_framework.decorators import api_view, authentication_classes, permission_classes
from rest_framework.permissions import AllowAny
from rest_framework.request import Request
from rest_framework.response import Response

from apps.core.uploads import check_new_upload


@extend_schema(exclude=True)  # Called by tusd, not by the web app.
@api_view(["POST"])
@authentication_classes([])  # tusd sends the browser's headers inside the event, not as its own
@permission_classes([AllowAny])
def tus_hook(request: Request) -> Response:
    """Answer a tusd hook. Start tusd with ``-hooks-enabled-events pre-create``; other hooks
    are accepted and ignored. A refusal reaches the browser as an HTTP error with a
    ``{"detail": ...}`` body, like the API's own errors."""
    if request.data.get("Type") != "pre-create":
        return Response({})
    refusal = check_new_upload((request.data.get("Event") or {}).get("Upload") or {})
    if refusal is None:
        return Response({})
    status_code, message = refusal
    return Response(
        {
            "RejectUpload": True,
            "HTTPResponse": {
                "StatusCode": status_code,
                "Body": json.dumps({"detail": message}),
                "Header": {"Content-Type": "application/json"},
            },
        }
    )
