import shutil

from django.shortcuts import get_object_or_404
from drf_spectacular.utils import extend_schema
from rest_framework import status
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import AllowAny
from rest_framework.request import Request
from rest_framework.response import Response

from apps.core.models import Job
from apps.core.serializers import JobSerializer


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
