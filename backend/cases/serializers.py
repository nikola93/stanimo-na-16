from django.utils import timezone
from rest_framework import serializers

from .correspondence import sent_petitions, summary
from .models import Case, CaseEvent, CaseSource


class CaseEventSerializer(serializers.ModelSerializer):
    class Meta:
        model = CaseEvent
        fields = ["date", "precision", "text"]


class CaseSourceSerializer(serializers.ModelSerializer):
    class Meta:
        model = CaseSource
        fields = ["publisher", "title", "url", "published_on"]


class CaseSerializer(serializers.ModelSerializer):
    updated_on = serializers.SerializerMethodField()
    image = serializers.SerializerMethodField()
    sections = serializers.ReadOnlyField()
    demands = serializers.SerializerMethodField()
    events = CaseEventSerializer(many=True)
    sources = CaseSourceSerializer(many=True)
    petitions = serializers.SerializerMethodField()

    class Meta:
        model = Case
        fields = [
            "slug",
            "title",
            "place",
            "summary",
            "updated_on",
            "image",
            "events",
            "sections",
            "demands",
            "sources",
            "petitions",
        ]

    def get_updated_on(self, case):
        return timezone.localdate(case.updated_at)

    def get_image(self, case):
        if not case.image:
            return None
        return {
            "src": case.image.url,
            "alt": case.image_alt,
            "caption": case.image_caption,
            "source": case.image_source,
        }

    def get_petitions(self, case):
        return [summary(petition) for petition in sent_petitions(case)]

    def get_demands(self, case):
        return [line.strip() for line in case.demands.splitlines() if line.strip()]
