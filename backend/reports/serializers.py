from django.db import transaction
from django.utils import timezone
from rest_framework import serializers

from .images import MAX_PHOTO_MB, anonymize_photo, taken_on, validate_photo
from .models import Issue, Report, ReportPhoto, municipality_choices

MAX_PHOTOS = 5


class AddressSearchSerializer(serializers.Serializer):
    address = serializers.CharField(max_length=300)
    municipality = serializers.ChoiceField(choices=municipality_choices(), allow_blank=True, default="")


class ReportSerializer(serializers.ModelSerializer):
    issues = serializers.ListField(
        child=serializers.ChoiceField(choices=Issue.choices),
        allow_empty=False,
        error_messages={
            "required": "Izaberite bar jednu stavku.",
            "empty": "Izaberite bar jednu stavku.",
        },
    )
    photos = serializers.ListField(
        child=serializers.ImageField(
            error_messages={"invalid_image": "Fajl nije ispravna fotografija."},
        ),
        max_length=MAX_PHOTOS,
        required=False,
        write_only=True,
        error_messages={"max_length": "Možete da pošaljete najviše {max_length} fotografija."},
    )

    class Meta:
        model = Report
        fields = [
            "reference",
            "building_type",
            "building_name",
            "municipality",
            "address",
            "latitude",
            "longitude",
            "issues",
            "location_in_building",
            "description",
            "noticed_on",
            "previous_reports",
            "photos",
        ]
        read_only_fields = ["reference"]

    def validate_issues(self, issues):
        return list(dict.fromkeys(issues))

    def validate_noticed_on(self, noticed_on):
        if noticed_on and noticed_on > timezone.localdate():
            raise serializers.ValidationError("Datum ne može da bude u budućnosti.")
        return noticed_on

    def validate_photos(self, photos):
        for photo in photos:
            validate_photo(photo)
        return photos

    def validate(self, data):
        if (data.get("latitude") is None) != (data.get("longitude") is None):
            raise serializers.ValidationError({"latitude": "Mesto na mapi nije ispravno. Postavite pin ponovo."})
        return data

    def create(self, validated_data):
        images = [(taken_on(photo), anonymize_photo(photo)) for photo in validated_data.pop("photos", [])]
        with transaction.atomic():
            report = super().create(validated_data)
            for day, image in images:
                ReportPhoto.objects.create(report=report, image=image, taken_on=day)
        return report

    def to_representation(self, report):
        # The sender needs only the reference; nothing else is echoed back.
        return {"reference": report.reference}
