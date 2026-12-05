"""Принимает подписанный запрос GitHub и подтягивает код на хостинг."""

import hashlib
import hmac
import json
import os
import subprocess
import sys
from pathlib import Path

from django.conf import settings
from django.http import HttpResponse
from django.views.decorators.csrf import csrf_exempt


def signature_ok(request):
    """Сверяет подпись тела с секретом, который задан только на сервере."""
    token = os.environ.get("DEPLOY_TOKEN", "")
    if not token:
        return False
    got = request.headers.get("X-Hub-Signature-256", "")
    digest = hmac.new(token.encode(), request.body, hashlib.sha256).hexdigest()
    return hmac.compare_digest(got, "sha256=" + digest)


def site_python():
    """Возвращает интерпретатор окружения. В процессе сайта sys.executable указывает на uwsgi."""
    chosen = os.environ.get("DEPLOY_PYTHON", "")
    if chosen:
        return chosen
    if Path(sys.executable).name.startswith("python"):
        return sys.executable
    return "/home/0AlexLumin0/.virtualenvs/avtorazvitie/bin/python"


def run_step(cmd, root):
    """Запускает шаг выкладки и поднимает текст ошибки, если шаг не прошёл."""
    completed = subprocess.run(cmd, cwd=root, timeout=180, capture_output=True, text=True)
    if completed.returncode != 0:
        detail = (completed.stderr or completed.stdout or "").strip()
        raise RuntimeError(detail or f"Команда завершилась с кодом {completed.returncode}")


def refresh_site():
    """Забирает master, применяет миграции, наполняет витрину и просит хостинг перечитать процесс."""
    root = Path(settings.BASE_DIR)
    py = site_python()
    live = root / "db.sqlite3"
    kept = root / "db.sqlite3.kept"
    # файл базы на хостинге уже с заказами, pull его не переписывает
    if live.is_file():
        kept.write_bytes(live.read_bytes())
        run_step(["git", "checkout", "--", "db.sqlite3"], root)
    run_step(["git", "pull", "--ff-only"], root)
    if kept.is_file():
        live.write_bytes(kept.read_bytes())
        kept.unlink()
    run_step([py, "manage.py", "migrate", "--noinput"], root)
    run_step([py, "manage.py", "zapolnit", "--katalog"], root)
    run_step([py, "manage.py", "collectstatic", "--noinput"], root)
    wsgi = Path(os.environ.get("PA_WSGI_FILE", "/var/www/0alexlumin0_pythonanywhere_com_wsgi.py"))
    if wsgi.is_file():
        wsgi.touch()


@csrf_exempt
def deploy_hook(request):
    """Пускает только POST с верной подписью. Чужую ветку и пинг не выкладывает."""
    if request.method != "POST" or not signature_ok(request):
        return HttpResponse(status=403)
    try:
        payload = json.loads(request.body.decode() or "{}")
    except json.JSONDecodeError:
        return HttpResponse(status=400)
    if payload.get("zen"):
        return HttpResponse(status=204)
    ref = payload.get("ref", "")
    if ref and ref != "refs/heads/master":
        return HttpResponse(status=204)
    refresh_site()
    return HttpResponse("ok")
