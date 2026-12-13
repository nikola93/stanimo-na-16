from django.urls import path

from .assistant import AnswerChangeView, AnswerCreateView, OverviewView, PetitionChangeView, PetitionCreateView
from .mail import MailView
from .views import AddressSearchView, ReportCreateView, ReportOptionsView

urlpatterns = [
    path("report-options/", ReportOptionsView.as_view(), name="report-options"),
    path("address-search/", AddressSearchView.as_view(), name="address-search"),
    path("reports/", ReportCreateView.as_view(), name="report-create"),
    path("assistant/", OverviewView.as_view(), name="assistant"),
    path("assistant/petitions/", PetitionCreateView.as_view(), name="assistant-petitions"),
    path("assistant/petitions/<int:pk>/", PetitionChangeView.as_view(), name="assistant-petition"),
    path("assistant/answers/", AnswerCreateView.as_view(), name="assistant-answers"),
    path("assistant/answers/<int:pk>/", AnswerChangeView.as_view(), name="assistant-answer"),
    path("mail/", MailView.as_view(), name="mail"),
]
