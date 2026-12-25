"""The API for the daily job, in which an AI assistant prepares petitions and answers that a person checks and sends.

Anyone can write a report or an email, so its text may try to give the assistant orders. That is why this API
can only read and prepare drafts. Never add sending, deleting or changing of reports here.
"""

import secrets

from django.conf import settings
from django.db import transaction
from django.shortcuts import get_object_or_404
from rest_framework import serializers
from rest_framework.permissions import BasePermission
from rest_framework.response import Response
from rest_framework.views import APIView

from cases.models import Case

from .inspections import inspection_place, inspections_for
from .mail import make_answer
from .models import Issue, Message, Petition, Report
from .petition import make_petition
from .similar import similar_reports

OPEN = [Report.Status.NEW, Report.Status.REVIEWING]
# The oldest ones first. The rest wait for the next day.
MAX_REPORTS = 100
# The newest ones.
MAX_MESSAGES = 100


class HasAssistantKey(BasePermission):
    def has_permission(self, request, view):
        key = request.headers.get("Authorization", "").removeprefix("Bearer ")
        return bool(settings.ASSISTANT_KEY) and secrets.compare_digest(key.encode(), settings.ASSISTANT_KEY.encode())


class AssistantView(APIView):
    permission_classes = [HasAssistantKey]


def describe_report(report):
    """Without what can reveal the sender or is only for the admin: earlier reports and the internal note."""
    return {
        "reference": report.reference,
        "received": report.created_at,
        "building_type": report.get_building_type_display(),
        "building_name": report.building_name,
        "municipality": report.municipality,
        "address": report.address,
        "map_url": report.map_url,
        "issues": [Issue(value).label for value in report.issues],
        "location_in_building": report.location_in_building,
        "description": report.description,
        "noticed_on": report.noticed_on,
        "photo_count": report.photos.count(),
        "photos_taken_on": [photo.taken_on for photo in report.photos.order_by("pk")],
        "case": report.case_id,
        "similar": {other.reference: reasons for other, reasons in similar_reports([report]).items()},
        "petition": report.petition_id,
    }


def describe_petition(petition):
    data = {
        "id": petition.pk,
        "building": petition.building,
        "reports": [report.reference for report in petition.reports.all()],
        "subject": petition.subject,
        "sent_at": petition.sent_at,
        "sent_to": petition.sent_to,
        "can_be_changed": can_be_changed(petition),
    }
    if petition.sent_at:
        # The mailbox gets only the replies, so this is the only place that has what they answer.
        data["text"] = petition.text
    if data["can_be_changed"]:
        data |= {
            "text": petition.text,
            "inspections": petition.inspections,
            "possible_inspections": {
                inspection.key: inspection.name for inspection in inspections_for(petition.municipality)
            },
        }
    return data


def describe_message(message):
    return {
        "id": message.pk,
        "petition": message.petition_id,
        "request": message.request_id,
        "is_request": message.is_request,
        "state": message.state,
        "address": message.address,
        "is_from_recipient": message.is_from_recipient,
        "sender_checked": message.sender_checked,
        "answers": message.answers_id,
        "answer_requested": message.is_answer_awaited,
        "created_at": message.created_at,
        "subject": message.subject,
        "text": message.text,
        "attachments": [attachment.name for attachment in message.attachments.all()],
        "can_be_changed": can_be_changed(message),
    }


def can_be_changed(draft):
    """Only its own drafts, until a person saves them."""
    return draft.automatic and not draft.sent_at


class OverviewView(AssistantView):
    """The reports that nobody has finished, the cases they can belong to, and all petitions, to match the replies."""

    def get(self, request):
        reports = Report.objects.filter(status__in=OPEN).order_by("created_at").prefetch_related("photos")
        petitions = Petition.objects.prefetch_related("reports")
        # Without the petitions as first messages, see Message.letter_of: they are listed as petitions.
        messages = Message.objects.filter(letter_of=None).select_related("petition")
        messages = messages.prefetch_related("attachments", "drafts")
        return Response(
            {
                "open_report_count": reports.count(),
                "reports": [describe_report(report) for report in reports[:MAX_REPORTS]],
                "cases": list(Case.objects.values("id", "title", "place", "municipality", "summary", "is_published")),
                "petitions": [describe_petition(petition) for petition in petitions],
                "messages": [describe_message(message) for message in messages[:MAX_MESSAGES]],
            }
        )


class NewPetitionSerializer(serializers.Serializer):
    reports = serializers.SlugRelatedField(
        slug_field="reference", many=True, allow_empty=False, queryset=Report.objects.filter(status__in=OPEN)
    )
    case = serializers.PrimaryKeyRelatedField(queryset=Case.objects.all(), required=False, allow_null=True)

    def validate_reports(self, reports):
        reports = sorted(set(reports), key=lambda report: report.created_at)
        if len({inspection_place(report.municipality) for report in reports}) > 1:
            raise serializers.ValidationError("These reports are not for the same inspection.")
        if any(report.petition_id for report in reports):
            raise serializers.ValidationError("One of these reports already has a petition.")
        return reports

    def validate(self, data):
        # A case that a report already has was chosen before, so only a person changes it.
        if data.get("case") and any(report.case not in (None, data["case"]) for report in data["reports"]):
            raise serializers.ValidationError("One of these reports already has another case.")
        return data


class PetitionCreateView(AssistantView):
    @transaction.atomic
    def post(self, request):
        # Locked, so that the same report does not get two drafts.
        references = request.data.get("reports") if isinstance(request.data, dict) else None
        if isinstance(references, list):
            references = [reference for reference in references if isinstance(reference, str)]
            list(Report.objects.select_for_update().filter(reference__in=references).order_by("pk"))
        serializer = NewPetitionSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        petition = make_petition(**serializer.validated_data, automatic=True)
        return Response(describe_petition(petition), status=201)


class DraftSerializer(serializers.ModelSerializer):
    subject = serializers.CharField(max_length=700)
    text = serializers.CharField(max_length=50000, trim_whitespace=False)
    inspections = serializers.ListField(child=serializers.CharField(), allow_empty=False)

    class Meta:
        model = Petition
        fields = ["subject", "text", "inspections"]

    def validate_subject(self, subject):
        # An email header must be one line.
        return " ".join(subject.split())

    def validate_inspections(self, inspections):
        possible = {inspection.key for inspection in inspections_for(self.instance.municipality)}
        if unknown := set(inspections) - possible:
            raise serializers.ValidationError(f"Unknown inspections: {', '.join(sorted(unknown))}")
        return list(dict.fromkeys(inspections))


class PetitionChangeView(AssistantView):
    @transaction.atomic
    def patch(self, request, pk):
        petition = get_object_or_404(Petition.objects.select_for_update(), pk=pk)
        if not can_be_changed(petition):
            return Response({"detail": "A person has already saved or sent this petition."}, status=409)
        serializer = DraftSerializer(petition, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(describe_petition(petition))


class AnswerCreateView(AssistantView):
    """Drafts an answer to a received email. It always goes to the address that sent the email."""

    @transaction.atomic
    def post(self, request):
        serializer = AnswerSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        # Locked, so that the same email does not get two drafts.
        incoming = Message.objects.select_for_update().filter(incoming=True)
        message = get_object_or_404(incoming, pk=serializer.validated_data["message"])
        if not message.can_be_answered_by_assistant:
            return Response({"detail": "This email has no petition and no request."}, status=404)
        answer = message.drafts.select_for_update().filter(sent_at=None).first()
        if answer:
            has_answer = bool(answer.text)
        else:
            # After we have answered, only a person can ask for one more.
            has_answer = message.drafts.exists() and not message.is_answer_missing
        if has_answer:
            return Response({"detail": "This email already has an answer."}, status=409)
        if not answer:
            answer = make_answer(message, serializer.validated_data["text"], automatic=True)
        else:
            # Somebody has opened an answer, but has not written anything.
            answer.text = serializer.validated_data["text"]
            answer.automatic = True
            answer.save()
        # Done, so that if a person deletes the draft, they can ask for another one.
        message.answer_requested_at = None
        message.save()
        return Response(describe_message(answer), status=201)


class AnswerSerializer(serializers.Serializer):
    message = serializers.IntegerField()
    text = serializers.CharField(max_length=20000)


class AnswerChangeView(AssistantView):
    @transaction.atomic
    def patch(self, request, pk):
        answer = get_object_or_404(Message.objects.select_for_update(), pk=pk, incoming=False)
        if not can_be_changed(answer):
            return Response({"detail": "A person has already saved or sent this answer."}, status=409)
        serializer = AnswerSerializer(data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        answer.text = serializer.validated_data.get("text", answer.text)
        answer.save()
        return Response(describe_message(answer))
