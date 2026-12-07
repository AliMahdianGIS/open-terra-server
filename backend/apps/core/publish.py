"""Publish an uploaded zip of OBJ files as a layer: extract, convert to 3D Tiles, register.

The zip comes with the request or as a finished tus upload (see ``apps.core.uploads``). The
request puts it in place and queues a ``Job`` (``start_job``); a Celery worker then runs it
(``run_job``). Each layer gets its own folder under ``LAYERS_DIR``::

    <LAYERS_DIR>/<name>/upload.zip  the upload, until it is extracted
    <LAYERS_DIR>/<name>/source/     the extracted upload
    <LAYERS_DIR>/<name>/tiles/      the converted tileset

If any step fails or the job is cancelled, the folder is removed and no layer is created.
"""

from __future__ import annotations

import dataclasses
import logging
import shutil
import threading
import time
from pathlib import Path

from django.conf import settings
from django.core.files.uploadedfile import UploadedFile
from django.db import IntegrityError
from django.utils.text import slugify

from apps.conversion.archive import extract_zip
from apps.conversion.obj_to_3dtiles import ObjOptions, convert_obj
from apps.conversion.runner import ConversionCancelled, ConversionError
from apps.core.models import Job, Layer
from apps.core.uploads import take_upload

NAME_MAX = Layer._meta.get_field("name").max_length
logger = logging.getLogger(__name__)


class NameTakenError(ConversionError):
    pass


def start_job(
    upload: UploadedFile | str, title: str, options: ObjOptions, name: str | None = None
) -> Job:
    """Put the zip (sent with the request, or the ID of a finished tus upload) in a new layer
    folder and create a queued job for it. The caller queues the job's task."""
    layers_dir = Path(settings.LAYERS_DIR)
    layers_dir.mkdir(parents=True, exist_ok=True)
    name, folder = _reserve(layers_dir, name, title)
    try:
        if isinstance(upload, str):
            take_upload(upload, folder / "upload.zip")
        else:
            with (folder / "upload.zip").open("wb") as out:
                for chunk in upload.chunks():
                    out.write(chunk)
        if options.crs is not None and not isinstance(options.crs, str):
            options = dataclasses.replace(options, crs=options.crs.to_json())
        return Job.objects.create(
            title=title, name=name, folder=str(folder), options=dataclasses.asdict(options)
        )
    except BaseException:
        shutil.rmtree(folder, ignore_errors=True)
        raise


def run_job(job_id: str) -> None:
    """Extract and convert a queued job's upload, and add the layer. Records the outcome on
    the job; never raises for a failed conversion."""
    # Only one run may take a queued job; one cancelled while queued is already cleaned up.
    # A job already running was taken by a worker that stopped mid-way (the task is
    # acknowledged late, so it comes back): give up on it.
    if not Job.objects.filter(pk=job_id, status=Job.Status.QUEUED).update(
        status=Job.Status.RUNNING
    ):
        job = Job.objects.get(pk=job_id)
        if job.status == Job.Status.RUNNING:
            shutil.rmtree(job.folder, ignore_errors=True)
            _finish(job, Job.Status.FAILED, error="The worker stopped during the conversion.")
        return
    job = Job.objects.get(pk=job_id)
    folder = Path(job.folder)
    sync = _JobSync(job.pk)

    try:
        sync.report(step="Extracting the zip")
        source = folder / "source"
        extract_zip(
            folder / "upload.zip",
            source,
            max_total_bytes=settings.UPLOAD_MAX_BYTES,
            max_entries=settings.UPLOAD_MAX_FILES,
        )
        (folder / "upload.zip").unlink()
        result = convert_obj(
            source,
            folder / "tiles",
            ObjOptions(**job.options),
            on_step=lambda message: sync.report(step=message),
            on_progress=lambda done: sync.report(progress=done),
            cancel=sync,
        )
        try:
            layer = Layer.objects.create(
                name=job.name,
                title=job.title,
                source_path=str(source),
                tileset_path=str(result.tileset),
                epsg_code=result.epsg_code,
            )
        except IntegrityError as exc:
            raise NameTakenError(f"A layer named {job.name!r} already exists.") from exc
    except ConversionCancelled:
        shutil.rmtree(folder, ignore_errors=True)
        _finish(job, Job.Status.CANCELLED)
    except ConversionError as exc:
        shutil.rmtree(folder, ignore_errors=True)
        _finish(job, Job.Status.FAILED, error=str(exc))
    except Exception:
        logger.exception("Job %s failed", job.pk)
        shutil.rmtree(folder, ignore_errors=True)
        _finish(job, Job.Status.FAILED, error="The conversion failed with an unexpected error.")
    else:
        _finish(job, Job.Status.SUCCEEDED, layer=layer, warnings=result.warnings, progress=1.0)


def _finish(job: Job, status: str, **fields: object) -> None:
    Job.objects.filter(pk=job.pk).update(status=status, step="", **fields)


class _JobSync(threading.Event):
    """Keeps a running job's row in step with the conversion, from the job's own thread only.

    ``report`` writes step or progress at once on that thread. Calls from other threads (the
    converter's output reader) are kept until ``is_set`` runs, which ``run_tool`` calls on the
    job's thread several times a second. ``is_set`` is also the cancel flag: it is set once
    ``Job.cancel_requested`` is, read at most once a second. A report racing a flush can be
    lost; progress reports are frequent, so the next one makes up for it.
    """

    def __init__(self, job_id: object) -> None:
        super().__init__()
        self.job_id = job_id
        self.owner = threading.current_thread()
        self.pending: dict[str, object] = {}
        self.next_check = 0.0

    def report(self, **fields: object) -> None:
        self.pending = {**self.pending, **fields}
        if threading.current_thread() is self.owner:
            self._flush()

    def is_set(self) -> bool:
        self._flush()
        if not super().is_set() and time.monotonic() >= self.next_check:
            self.next_check = time.monotonic() + 1.0
            if Job.objects.filter(pk=self.job_id, cancel_requested=True).exists():
                self.set()
        return super().is_set()

    def _flush(self) -> None:
        fields, self.pending = self.pending, {}
        if fields:
            Job.objects.filter(pk=self.job_id).update(**fields)


def _reserve(layers_dir: Path, name: str | None, title: str) -> tuple[str, Path]:
    """Pick the layer name and create its folder. Creating the folder is the reservation, so
    two uploads can't claim the same name at once."""
    if name:
        folder = layers_dir / name
        if Layer.objects.filter(name=name).exists() or not _try_mkdir(folder):
            raise NameTakenError(f"A layer named {name!r} already exists.")
        return name, folder
    base = (slugify(title) or "layer")[: NAME_MAX - 6].strip("-") or "layer"
    for n in range(1, 10_000):
        candidate = base if n == 1 else f"{base}-{n}"
        if Layer.objects.filter(name=candidate).exists():
            continue
        folder = layers_dir / candidate
        if _try_mkdir(folder):
            return candidate, folder
    raise NameTakenError(f"Could not find a free layer name for {title!r}.")


def _try_mkdir(folder: Path) -> bool:
    try:
        folder.mkdir()
    except FileExistsError:
        return False
    return True
