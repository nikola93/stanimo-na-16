from django.urls import path

from .views import CaseListView, case_correspondence, case_image

urlpatterns = [
    path("cases/", CaseListView.as_view(), name="case-list"),
    path("cases/<slug:name>.jpg", case_image, name="case-image"),
    path("cases/<slug:slug>/prepiska/", case_correspondence, name="case-correspondence"),
]
