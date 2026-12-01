"""Страницы журнала и инцидентов. Доступ только у администратора."""

from django.contrib import messages
from django.shortcuts import get_object_or_404, redirect, render

from shop.access import need_roles
from shop.exports import incident_docx

from .models import AuditEvent, Incident, InfoAsset, RiskItem


def _crumbs(request, items):
    request.crumbs = [("Главная", "/"), ("Панель", "/panel/")] + items


@need_roles("admin")
def journal(request):
    _crumbs(request, [("Журнал ИБ", request.path)])
    events = AuditEvent.objects.all()[:200]
    return render(request, "isms/journal.html", {"events": events})


@need_roles("admin")
def incidents(request):
    _crumbs(request, [("Инциденты", request.path)])
    if request.method == "POST":
        row = Incident.objects.create(
            title=request.POST.get("title", "Без названия"),
            level=request.POST.get("level", "mid"),
            description=request.POST.get("description", ""),
            source="вручную",
        )
        messages.success(request, f"Инцидент {row.id} записал.")
        return redirect("incidents")
    return render(request, "isms/incidents.html", {"rows": Incident.objects.all()})


@need_roles("admin")
def incident_file(request, pk):
    row = get_object_or_404(Incident, pk=pk)
    return incident_docx(row)


@need_roles("admin")
def risks(request):
    _crumbs(request, [("Риски", request.path)])
    return render(
        request,
        "isms/risks.html",
        {"assets": InfoAsset.objects.prefetch_related("risks"), "risks": RiskItem.objects.select_related("asset")},
    )
