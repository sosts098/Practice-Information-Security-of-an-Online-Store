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


def refresh_site():
    """Забирает master, применяет миграции и просит хостинг перечитать процесс."""
    root = settings.BASE_DIR
    subprocess.run(["git", "pull", "--ff-only"], cwd=root, check=True, timeout=180)
    subprocess.run([sys.executable, "manage.py", "migrate", "--noinput"], cwd=root, check=True, timeout=180)
    subprocess.run([sys.executable, "manage.py", "collectstatic", "--noinput"], cwd=root, check=True, timeout=180)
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
