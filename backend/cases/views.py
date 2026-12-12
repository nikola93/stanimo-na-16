from django.http import FileResponse, Http404
from django.shortcuts import get_object_or_404
from rest_framework.generics import ListAPIView

from .models import Case
from .serializers import CaseSerializer


class CaseListView(ListAPIView):
    """All published cases with their full text. There are few of them and they are short."""

    queryset = Case.objects.filter(is_published=True).prefetch_related("events", "sources")
    serializer_class = CaseSerializer


def case_image(request, name):
    """The photo of a published case. Staff can also see the photos of unpublished ones, in the admin."""
    case = get_object_or_404(Case, image=f"cases/{name}.jpg")
    if not case.is_published and not request.user.is_staff:
        raise Http404
    response = FileResponse(case.image.open("rb"), content_type="image/jpeg")
    # Cloudflare keeps a copy too, so a withdrawn photo can stay reachable for this long.
    response["Cache-Control"] = "public, max-age=3600" if case.is_published else "private, no-store"
    return response
