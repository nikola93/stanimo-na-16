from rest_framework.generics import CreateAPIView
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView

from .geocoding import find_address
from .images import MAX_PHOTO_MB
from .models import BuildingType, Issue
from .municipalities import MUNICIPALITIES
from .serializers import MAX_PHOTOS, AddressSearchSerializer, ReportSerializer


def as_options(choices):
    return [{"value": value, "label": label} for value, label in choices]


class ReportOptionsView(APIView):
    """Everything the report form needs to render its choices and limits."""

    def get(self, request):
        return Response(
            {
                "building_types": as_options(BuildingType.choices),
                "issues": as_options(Issue.choices),
                "municipalities": list(MUNICIPALITIES),
                "municipality_centers": MUNICIPALITIES,
                "max_photos": MAX_PHOTOS,
                "max_photo_mb": MAX_PHOTO_MB,
            }
        )


class AddressSearchView(APIView):
    """Finds an address for the map. It is a POST so that addresses do not end up in web server logs."""

    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "address-search"

    def post(self, request):
        serializer = AddressSearchSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        return Response({"area": find_address(**serializer.validated_data)})


class ReportCreateView(CreateAPIView):
    """Accepts anonymous reports. There is no public endpoint that lists them."""

    serializer_class = ReportSerializer
    parser_classes = [MultiPartParser, FormParser, JSONParser]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "reports"
