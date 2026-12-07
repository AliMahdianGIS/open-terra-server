from config.celery import app

# Tests run Celery tasks in the calling process, so they need no Redis or worker.
app.conf.task_always_eager = True
