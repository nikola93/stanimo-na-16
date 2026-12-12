from django.db import transaction
from django.utils import timezone
from rest_framework import serializers

from .images import anonymize_photo
from .models import Issue, Report, ReportPhoto, municipality_choices

MAX_PHOTOS = 5
MAX_PHOTO_MB = 10
# Formats and their most megapixels. A small file can hold a huge image, which takes a lot of memory to unpack.
# Phones take JPEGs of up to 64 megapixels within the size limit; the other formats need several times more memory.
PHOTO_MEGAPIXELS = {"JPEG": 65, "PNG": 25, "WEBP": 25}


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
            if photo.size > MAX_PHOTO_MB * 1024 * 1024:
                raise serializers.ValidationError(f"Fotografija može da ima najviše {MAX_PHOTO_MB} MB.")
            max_megapixels = PHOTO_MEGAPIXELS.get(photo.image.format)
            if not max_megapixels:
                raise serializers.ValidationError("Fotografija mora da bude u formatu JPEG, PNG ili WebP.")
            if photo.image.width * photo.image.height > max_megapixels * 1_000_000:
                raise serializers.ValidationError(f"Fotografija može da ima najviše {max_megapixels} megapiksela.")
        return photos

    def validate(self, data):
        if (data.get("latitude") is None) != (data.get("longitude") is None):
            raise serializers.ValidationError({"latitude": "Mesto na mapi nije ispravno. Postavite pin ponovo."})
        return data

    def create(self, validated_data):
        images = [anonymize_photo(photo) for photo in validated_data.pop("photos", [])]
        with transaction.atomic():
            report = super().create(validated_data)
            for image in images:
                ReportPhoto.objects.create(report=report, image=image)
        return report

    def to_representation(self, report):
        # The sender needs only the reference; nothing else is echoed back.
        return {"reference": report.reference}
