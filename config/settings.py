"""Настройки учебного магазина кафедры информационных систем."""

import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent


def apply_env_file(path, env):
    """Кладёт пары из локального .env в окружение. Уже заданные ключи не затирает."""
    if not path.is_file():
        return
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip().strip('"').strip("'")
        if key:
            env.setdefault(key, value)


apply_env_file(BASE_DIR / ".env", os.environ)

# ключ из переменной DJANGO_SECRET_KEY, иначе запасное значение
SECRET_KEY = os.environ.get(
    "DJANGO_SECRET_KEY",
    "uchebnaya-praktika-avtorazvitie-lukyanov-ad",
)

DEBUG = os.environ.get("DJANGO_DEBUG", "1") == "1"

ALLOWED_HOSTS = ["127.0.0.1", "localhost", ".pythonanywhere.com"]
CSRF_TRUSTED_ORIGINS = ["https://*.pythonanywhere.com"]

INSTALLED_APPS = [
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "shop",
    "isms",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "isms.middleware.IdleSessionMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
    "isms.middleware.AuditMiddleware",
    "shop.gate.MaintenanceMiddleware",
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
                "shop.context.magazin",
            ],
        },
    },
]

WSGI_APPLICATION = "config.wsgi.application"

def database_settings(env, base_dir):
    """PostgreSQL, если заданы хост, имя базы и пользователь. Иначе файл SQLite."""
    host = (env.get("POSTGRES_HOST") or "").strip()
    name = (env.get("POSTGRES_DB") or "").strip()
    user = (env.get("POSTGRES_USER") or "").strip()
    password = env.get("POSTGRES_PASSWORD") or ""
    port = (env.get("POSTGRES_PORT") or "5432").strip() or "5432"
    if host and name and user:
        return {
            "default": {
                "ENGINE": "django.db.backends.postgresql",
                "NAME": name,
                "USER": user,
                "PASSWORD": password,
                "HOST": host,
                "PORT": port,
            }
        }
    return {
        "default": {
            "ENGINE": "django.db.backends.sqlite3",
            "NAME": base_dir / "db.sqlite3",
        }
    }


# Локально хост, порт, имя базы и пароль читаются из .env.
# На хостинге файла нет, сайт остаётся на SQLite.
# Имя базы prod, когда появится сервер: avtorazvitie_db.
DATABASES = database_settings(os.environ, BASE_DIR)

AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator"},
]

LANGUAGE_CODE = "ru-ru"
TIME_ZONE = "Europe/Moscow"
USE_I18N = True
USE_TZ = True

STATIC_URL = "/static/"
STATICFILES_DIRS = [BASE_DIR / "static"]
STATIC_ROOT = BASE_DIR / "staticfiles"

MEDIA_URL = "/media/"
MEDIA_ROOT = BASE_DIR / "media"

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

LOGIN_URL = "login"
LOGIN_REDIRECT_URL = "home"
LOGOUT_REDIRECT_URL = "home"

# номер версии в кабинете администратора и менеджера
PRODUCT_VERSION = "1.0.93"

# каталог выгрузок docx и xlsx
EXPORT_DIR = BASE_DIR / "exports"
EXPORT_DIR.mkdir(exist_ok=True)
