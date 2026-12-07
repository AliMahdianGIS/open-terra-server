"""The job API: GET /api/jobs/, GET and DELETE /api/jobs/{id}/, and how jobs run.

Most tests stop the task from running on POST, so the job stays queued until the test runs
it with ``run_job``.
"""

from pathlib import Path

import pytest
from django.test import Client
from kombu.exceptions import OperationalError

from apps.conversion.tests.helpers import SITES
from apps.core.models import Job, Layer
from apps.core.publish import run_job
from apps.core.tests.test_upload import dataset_zip


@pytest.fixture
def queued(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Job:
    monkeypatch.setattr("apps.core.views.layers.convert_layer.delay", lambda job_id: None)
    site = SITES[2]
    response = Client().post("/api/layers/", {"file": dataset_zip(tmp_path, site), "title": "Q"})
    assert response.status_code == 202, response.content
    assert response.json()["status"] == "queued"
    return Job.objects.get(pk=response.json()["id"])


@pytest.mark.django_db
def test_job_runs_to_a_layer_with_progress(queued: Job) -> None:
    assert [j["id"] for j in Client().get("/api/jobs/").json()] == [str(queued.pk)]
    run_job(queued.pk)
    job = Client().get(f"/api/jobs/{queued.pk}/").json()
    assert (job["status"], job["progress"], job["step"]) == ("succeeded", 1.0, "")
    assert job["layer"]["name"] == queued.name
    assert Client().get("/api/jobs/").json() == []  # succeeded jobs show as layers instead


@pytest.mark.django_db
def test_cancel_a_queued_job(queued: Job) -> None:
    response = Client().delete(f"/api/jobs/{queued.pk}/")
    assert (response.status_code, response.json()["status"]) == (202, "cancelled")
    assert not Path(queued.folder).exists()
    run_job(queued.pk)  # the task arrives later and must leave it alone
    assert Job.objects.get(pk=queued.pk).status == Job.Status.CANCELLED
    assert not Layer.objects.exists()


@pytest.mark.django_db
def test_cancel_a_running_job(queued: Job) -> None:
    Job.objects.filter(pk=queued.pk).update(status=Job.Status.RUNNING)
    response = Client().delete(f"/api/jobs/{queued.pk}/")
    assert (response.status_code, response.json()["status"]) == (202, "running")
    # The worker sees the request at its next check. Run it as if it had just taken the job.
    Job.objects.filter(pk=queued.pk).update(status=Job.Status.QUEUED)
    run_job(queued.pk)
    job = Job.objects.get(pk=queued.pk)
    assert job.status == Job.Status.CANCELLED
    assert not Path(queued.folder).exists()
    assert not Layer.objects.exists()


@pytest.mark.django_db
def test_job_of_a_stopped_worker_fails(queued: Job) -> None:
    Job.objects.filter(pk=queued.pk).update(status=Job.Status.RUNNING)
    run_job(queued.pk)  # redelivered after the worker died
    job = Job.objects.get(pk=queued.pk)
    assert job.status == Job.Status.FAILED
    assert "worker stopped" in job.error
    assert not Path(queued.folder).exists()


@pytest.mark.django_db
def test_failed_job_is_listed_until_dismissed(tmp_path: Path) -> None:
    response = Client().post(
        "/api/layers/", {"file": dataset_zip(tmp_path, SITES[0], prj=False), "title": "No CRS"}
    )
    job_id = response.json()["id"]
    [listed] = Client().get("/api/jobs/").json()
    assert (listed["id"], listed["status"]) == (job_id, "failed")
    assert "CRS" in listed["error"]
    assert Client().delete(f"/api/jobs/{job_id}/").status_code == 204
    assert Client().get("/api/jobs/").json() == []
    assert Client().get(f"/api/jobs/{job_id}/").status_code == 404


@pytest.mark.django_db
def test_unreachable_queue_is_503_and_leaves_nothing(
    tmp_path: Path,
    layers_dir: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def fail(job_id: str) -> None:
        raise OperationalError("connection refused")

    monkeypatch.setattr("apps.core.views.layers.convert_layer.delay", fail)
    response = Client().post(
        "/api/layers/", {"file": dataset_zip(tmp_path, SITES[0]), "title": "X"}
    )
    assert response.status_code == 503
    assert not Job.objects.exists()
    assert list(layers_dir.iterdir()) == []
