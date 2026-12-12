from django.urls import path

from .views import ReportCreateView, ReportOptionsView

urlpatterns = [
    path("report-options/", ReportOptionsView.as_view(), name="report-options"),
    path("reports/", ReportCreateView.as_view(), name="report-create"),
]
