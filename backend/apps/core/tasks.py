from celery import shared_task

from apps.core.publish import run_job


@shared_task
def convert_layer(job_id: str) -> None:
    """Run a queued conversion job (see ``apps.core.publish.run_job``)."""
    run_job(job_id)
