from django.urls import path

from .views import CaseListView, case_image

urlpatterns = [
    path("cases/", CaseListView.as_view(), name="case-list"),
    path("cases/<slug:name>.jpg", case_image, name="case-image"),
]
