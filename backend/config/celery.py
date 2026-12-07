"""Celery app for background jobs (layer conversion). Settings come from CELERY_* in Django."""

import os

from celery import Celery

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")

app = Celery("open_terra_server")
app.config_from_object("django.conf:settings", namespace="CELERY")
app.autodiscover_tasks()
