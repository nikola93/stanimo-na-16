from django.urls import path

from .views import AddressSearchView, ReportCreateView, ReportOptionsView

urlpatterns = [
    path("report-options/", ReportOptionsView.as_view(), name="report-options"),
    path("address-search/", AddressSearchView.as_view(), name="address-search"),
    path("reports/", ReportCreateView.as_view(), name="report-create"),
]
