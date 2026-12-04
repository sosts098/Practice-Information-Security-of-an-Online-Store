from django.urls import path

from . import views

urlpatterns = [
    path("aktivnost/", views.activity, name="activity"),
    path("zhurnal/", views.journal, name="journal"),
    path("incidenty/", views.incidents, name="incidents"),
    path("incidenty/<int:pk>/docx/", views.incident_file, name="incident_docx"),
    path("riski/", views.risks, name="risks"),
]
