"""Django settings, loaded from environment variables (and an optional backend/.env file)."""

from pathlib import Path

import environ

BASE_DIR = Path(__file__).resolve().parent.parent

env = environ.Env(
    DEBUG=(bool, False),
    ALLOWED_HOSTS=(list, ["localhost", "127.0.0.1"]),
    CORS_ALLOWED_ORIGINS=(list, ["http://localhost:5173"]),
    CSRF_TRUSTED_ORIGINS=(list, ["http://127.0.0.1:5173", "http://localhost:5173"]),
    CESIUM_ION_TOKEN=(str, ""),
    OBJ2TILES_PATH=(str, ""),
    UPLOAD_MAX_BYTES=(int, 20 * 1024**3),
    UPLOAD_MAX_FILES=(int, 100_000),
)
environ.Env.read_env(BASE_DIR / ".env")

SECRET_KEY = env("SECRET_KEY", default="dev-insecure-change-me")
DEBUG = env("DEBUG")
ALLOWED_HOSTS = env("ALLOWED_HOSTS")

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "corsheaders",
    "rest_framework",
    "drf_spectacular",
    "apps.core",
    "apps.conversion",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "corsheaders.middleware.CorsMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "config.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [BASE_DIR / "templates"],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ],
        },
    },
]

WSGI_APPLICATION = "config.wsgi.application"

# SQLite by default so the skeleton runs without services; set DATABASE_URL for PostGIS later.
DATABASES = {"default": env.db("DATABASE_URL", default=f"sqlite:///{BASE_DIR / 'db.sqlite3'}")}

AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator"},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

LANGUAGE_CODE = "en-us"
TIME_ZONE = "UTC"
USE_I18N = True
USE_TZ = True

STATIC_URL = "static/"
STATIC_ROOT = BASE_DIR / "staticfiles"
STATICFILES_DIRS = [BASE_DIR / "static"]
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

CORS_ALLOWED_ORIGINS = env("CORS_ALLOWED_ORIGINS")

# Origins allowed to send unsafe requests (uploads) with a session cookie. The Vite dev server
# proxies /api with changeOrigin, so Django sees Host 127.0.0.1:8000 but Origin :5173.
CSRF_TRUSTED_ORIGINS = env("CSRF_TRUSTED_ORIGINS")

REST_FRAMEWORK = {
    "DEFAULT_SCHEMA_CLASS": "drf_spectacular.openapi.AutoSchema",
}

SPECTACULAR_SETTINGS = {
    "TITLE": "Open Terra Server API",
    "VERSION": "0.1.0",
}

# Optional. Without it the web map falls back to OpenStreetMap imagery and no terrain.
CESIUM_ION_TOKEN = env("CESIUM_ION_TOKEN")

# Converter tools. Empty means "find it on PATH".
OBJ2TILES_PATH = env("OBJ2TILES_PATH")
# The geometry toolkit's CLI (tools/geometry), run with node from PATH.
OTGEO_CLI = Path(
    env("OTGEO_CLI", default="") or BASE_DIR.parent / "tools" / "geometry" / "src" / "cli.ts"
)

# Published layers: each gets <LAYERS_DIR>/<name>/source (the extracted upload) and /tiles.
LAYERS_DIR = Path(env("LAYERS_DIR", default="") or BASE_DIR / "data" / "layers")

# Resumable uploads: tusd stores them here (its -upload-dir) and Django takes finished ones
# from here, so both must see the same folder.
TUS_UPLOAD_DIR = Path(env("TUS_UPLOAD_DIR", default="") or BASE_DIR / "data" / "uploads")

# Limits for uploaded zips, checked on the unpacked contents (zip-bomb protection).
UPLOAD_MAX_BYTES = env("UPLOAD_MAX_BYTES")
UPLOAD_MAX_FILES = env("UPLOAD_MAX_FILES")

# Background jobs: Celery with Redis as the broker. Job state lives in the Job model, so no
# result backend is needed.
CELERY_BROKER_URL = env("CELERY_BROKER_URL", default="redis://127.0.0.1:6379/0")
# One conversion at a time per worker process: conversions are long and use a lot of memory.
CELERY_WORKER_PREFETCH_MULTIPLIER = 1
CELERY_TASK_ACKS_LATE = True
