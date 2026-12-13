import logging
import re

from django import forms
from django.conf import settings
from django.contrib import admin, messages
from django.contrib.admin.actions import delete_selected
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction
from django.db.models import Count, Exists, OuterRef
from django.http import FileResponse, HttpResponseNotAllowed
from django.shortcuts import get_object_or_404, redirect
from django.urls import path, reverse
from django.utils.html import format_html, format_html_join
from django.utils.safestring import mark_safe

from .inspections import inspection_place, inspections_for
from .models import Issue, Petition, Report, ReportPhoto
from .petition import can_send, chosen_inspections, make_petition, send_petition, send_trial, write_petition
from .similar import similar_reports

logger = logging.getLogger(__name__)

admin.site.site_header = "Stanimo na 16"
admin.site.site_title = "Stanimo na 16"
admin.site.index_title = "Administracija"
admin.site.site_url = settings.SITE_URL
# The list of reports needs the width more than the menu does.
admin.site.enable_nav_sidebar = False
# Django's own translation is "Briši označene objekte klase prijave".
delete_selected.short_description = "Obriši označene"

# Photos of one petition. Many mail servers refuse emails over 20 MB, and an attachment takes a third more than its file.
MAX_PHOTOS_MB = 15


class IssueFilter(admin.SimpleListFilter):
    title = "šta je primećeno"
    parameter_name = "issue"

    def lookups(self, request, model_admin):
        return Issue.choices

    def queryset(self, request, queryset):
        return queryset.filter(issues__contains=[self.value()]) if self.value() else queryset


class CaseFilter(admin.RelatedOnlyFieldListFilter):
    """Only cases that have reports."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.empty_value_display = "Bez slučaja"


class PetitionFilter(admin.SimpleListFilter):
    title = "predstavka"
    parameter_name = "petition"

    def lookups(self, request, model_admin):
        return [("sent", "Poslata"), ("draft", "Nacrt"), ("none", "Nije napravljena")]

    def queryset(self, request, queryset):
        petitions = Petition.objects.filter(reports=OuterRef("pk"))
        match self.value():
            case "sent":
                return queryset.filter(Exists(petitions.filter(sent_at__isnull=False)))
            case "draft":
                return queryset.filter(Exists(petitions.filter(sent_at=None)))
            case "none":
                return queryset.filter(~Exists(petitions))
        return queryset


class SentFilter(admin.SimpleListFilter):
    title = "stanje"
    parameter_name = "sent"

    def lookups(self, request, model_admin):
        return [("yes", "Poslata"), ("no", "Nacrt")]

    def queryset(self, request, queryset):
        return queryset.filter(sent_at__isnull=self.value() == "no") if self.value() else queryset


def case_link(case):
    if not case:
        return None
    return format_html('<a href="{}">{}</a>', reverse("admin:cases_case_change", args=[case.pk]), case)


def report_link(report):
    return format_html(
        '<a href="{}">{}</a>', reverse("admin:reports_report_change", args=[report.pk]), report.reference
    )


class ReportPhotoInline(admin.TabularInline):
    model = ReportPhoto
    extra = 0
    fields = readonly_fields = ["preview"]

    @admin.display(description="fotografija")
    def preview(self, photo):
        return format_html(
            '<a href="{0}" target="_blank"><img src="{0}" alt="" style="max-height: 240px"></a>',
            reverse("admin:reports_photo", args=[photo.pk]),
        )

    def has_add_permission(self, request, obj=None):
        return False


@admin.register(Report)
class ReportAdmin(admin.ModelAdmin):
    list_display = [
        "reference",
        "created_at",
        "status",
        "case_title",
        "petition_links",
        "building_name",
        "municipality",
        "issue_list",
        "photo_count",
    ]
    list_select_related = ["case"]
    actions = ["make_one_petition"]
    show_facets = admin.ShowFacets.ALWAYS
    list_filter = [
        "status",
        ("case", CaseFilter),
        PetitionFilter,
        # Only municipalities that have reports, instead of all of them.
        ("municipality", admin.AllValuesFieldListFilter),
        "building_type",
        IssueFilter,
    ]
    search_fields = ["reference", "building_name", "address", "description", "internal_note"]
    date_hierarchy = "created_at"
    inlines = [ReportPhotoInline]
    fieldsets = [
        ("Obrada", {"fields": ["reference", "created_at", "status", "case", "petition_links", "internal_note"]}),
        ("Objekat", {"fields": ["building_type", "building_name", "municipality", "address", "map_link"]}),
        (
            "Problem",
            {"fields": ["issue_list", "location_in_building", "description", "noticed_on", "previous_reports"]},
        ),
    ]
    # Reports are evidence: staff can process them, but not change what was reported.
    readonly_fields = [
        "reference",
        "created_at",
        "petition_links",
        "building_type",
        "building_name",
        "municipality",
        "address",
        "map_link",
        "issue_list",
        "location_in_building",
        "description",
        "noticed_on",
        "previous_reports",
    ]

    def get_queryset(self, request):
        return super().get_queryset(request).annotate(photo_count=Count("photos")).prefetch_related("petitions")

    @admin.display(description="fotografije", ordering="photo_count")
    def photo_count(self, report):
        return report.photo_count

    def formfield_for_dbfield(self, db_field, request, **kwargs):
        field = super().formfield_for_dbfield(db_field, request, **kwargs)
        if db_field.name == "case":
            # A button that deletes the whole case is too easy to mistake for one that clears the field.
            field.widget.can_delete_related = False
            field.widget.can_view_related = False
        return field

    # Sorting by it puts all reports of one case together.
    @admin.display(description="slučaj", ordering="case__title")
    def case_title(self, report):
        return case_link(report.case)

    @admin.display(description="predstavka")
    def petition_links(self, report):
        return format_html_join(
            mark_safe("<br>"),
            '<a href="{}">{}</a>',
            (
                (reverse("admin:reports_petition_change", args=[petition.pk]), petition.state)
                for petition in report.petitions.all()
            ),
        )

    @admin.display(description="mesto na mapi")
    def map_link(self, report):
        if report.latitude is None:
            return "Nije označeno"
        return format_html(
            '<a href="{}" target="_blank" rel="noopener noreferrer">{}, {} (Google mape)</a>',
            report.map_url,
            report.latitude,
            report.longitude,
        )

    @admin.display(description="šta je primećeno")
    def issue_list(self, report):
        return ", ".join(Issue(value).label for value in report.issues)

    def has_add_permission(self, request):
        return False

    def changelist_view(self, request, extra_context=None):
        return super().changelist_view(request, {"title": "Prijave", **(extra_context or {})})

    def change_view(self, request, object_id, form_url="", extra_context=None):
        return super().change_view(request, object_id, form_url, {"title": "Prijava", **(extra_context or {})})

    def get_urls(self):
        photo_url = path(
            "photo/<int:pk>/",
            self.admin_site.admin_view(self.photo_view),
            name="reports_photo",
        )
        petition_url = path(
            "<int:pk>/petition/",
            self.admin_site.admin_view(self.petition_view),
            name="reports_report_petition",
        )
        return [photo_url, petition_url, *super().get_urls()]

    def photo_view(self, request, pk):
        if not self.has_view_permission(request):
            raise PermissionDenied
        photo = get_object_or_404(ReportPhoto, pk=pk)
        return FileResponse(photo.image.open("rb"), content_type="image/jpeg", filename=photo.download_name)

    def petition_view(self, request, pk):
        """Opens the draft of a petition for this report, and makes it first if there is none."""
        if request.method != "POST":
            return HttpResponseNotAllowed(["POST"])
        with transaction.atomic():
            # Locked, so that a double click does not make two drafts.
            report = get_object_or_404(Report.objects.select_for_update(), pk=pk)
            if not self.has_change_permission(request, report):
                raise PermissionDenied
            petition = report.draft_petition() or make_petition([report], request.user)
        return redirect("admin:reports_petition_change", petition.pk)

    @admin.action(description="Napravi jednu predstavku od označenih", permissions=["change"])
    def make_one_petition(self, request, queryset):
        reports = list(queryset.order_by("created_at"))
        if len({inspection_place(report.municipality) for report in reports}) > 1:
            messages.error(
                request,
                "Predstavka nije napravljena. Označene prijave nisu iz istog mesta, pa nisu za istu inspekciju.",
            )
            return None
        with transaction.atomic():
            # Locked, so that a double click does not make two drafts.
            Report.objects.select_for_update().get(pk=reports[0].pk)
            for draft in reports[0].petitions.filter(sent_at=None):
                if set(draft.reports.all()) == set(reports):
                    break
            else:
                draft = make_petition(reports, request.user)
        return redirect("admin:reports_petition_change", draft.pk)


class PetitionForm(forms.ModelForm):
    reports = forms.ModelMultipleChoiceField(
        Report.objects.none(),
        widget=forms.CheckboxSelectMultiple,
        error_messages={"required": "Izaberite bar jednu prijavu."},
    )
    inspections = forms.MultipleChoiceField(required=False, widget=forms.CheckboxSelectMultiple)
    photos = forms.ModelMultipleChoiceField(
        ReportPhoto.objects.none(), required=False, widget=forms.CheckboxSelectMultiple
    )

    class Meta:
        model = Petition
        fields = ["reports", "inspections", "subject", "text", "photos", "reply_to"]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.inspections = inspections_for(self.instance.municipality)
        self.fields["inspections"].choices = [(inspection.key, inspection) for inspection in self.inspections]

        self.current_reports = list(self.instance.reports.order_by("created_at"))
        similar = similar_reports(self.current_reports)
        reports = self.fields["reports"]
        reports.queryset = (
            Report.objects.filter(pk__in=[report.pk for report in [*self.current_reports, *similar]])
            .order_by("created_at")
            .prefetch_related("petitions")
        )
        # Shown next to the reports that can be added.
        reports.label_from_instance = lambda report: ", ".join(similar.get(report, []))
        self.fields["photos"].queryset = ReportPhoto.objects.filter(report__in=self.current_reports).order_by("pk")

    def clean_subject(self):
        # An email header must be one line.
        return " ".join(self.cleaned_data["subject"].split())

    def clean_text(self):
        return self.cleaned_data["text"].replace("\r\n", "\n")

    def clean(self):
        data = super().clean()
        if "_reports" not in self.data and "reports" in data and set(data["reports"]) != set(self.current_reports):
            self.add_error("reports", "Izbor prijava je promenjen, a tekst još nije. Prvo napravite tekst ponovo.")
        if "_send" in self.data or "_trial" in self.data:
            if "reply_to" in data and not data["reply_to"]:
                self.add_error("reply_to", "Upišite adresu na koju stiže odgovor.")
            size = sum(photo.image.size for photo in data.get("photos", [])) / 1024 / 1024
            if size > MAX_PHOTOS_MB:
                self.add_error(
                    "photos",
                    f"Izabrane fotografije imaju {size:.0f} MB, a najviše može {MAX_PHOTOS_MB}. Izostavite neke.",
                )
        if "_send" in self.data:
            self.clean_for_inspection(data)
        return data

    def clean_for_inspection(self, data):
        chosen = [inspection for inspection in self.inspections if inspection.key in data.get("inspections", [])]
        if not chosen:
            self.add_error("inspections", "Izaberite bar jednu inspekciju.")
        for inspection in chosen:
            if not inspection.email:
                self.add_error("inspections", f"{inspection}: imejl adresa nije poznata, pa slanje odavde nije moguće.")
        for name in ("subject", "text"):
            if blanks := re.findall(r"\[[^\]]+\]", data.get(name, "")):
                self.add_error(name, ValidationError(f"Dopunite delove u uglastim zagradama: {', '.join(blanks)}"))


@admin.register(Petition)
class PetitionAdmin(admin.ModelAdmin):
    """Petitions are made from reports. Drafts can be changed and sent, sent ones can only be read."""

    form = PetitionForm
    list_display = ["building", "state", "inspection_names", "report_links", "case_links", "created_at"]
    list_filter = [SentFilter]
    show_facets = admin.ShowFacets.ALWAYS
    search_fields = ["building", "reports__reference", "subject", "text", "sent_to"]

    def get_queryset(self, request):
        return super().get_queryset(request).prefetch_related("reports__case")

    @admin.display(description="stanje", ordering="sent_at")
    def state(self, petition):
        return petition.state

    @admin.display(description="kome")
    def inspection_names(self, petition):
        return ", ".join(inspection.name for inspection in chosen_inspections(petition))

    @admin.display(description="prijave")
    def report_links(self, petition):
        return format_html_join(" ", "{}", ((report_link(report),) for report in petition.reports.all()))

    @admin.display(description="slučaj")
    def case_links(self, petition):
        cases = dict.fromkeys(report.case for report in petition.reports.all() if report.case)
        return format_html_join(", ", "{}", ((case_link(case),) for case in cases))

    def get_object(self, request, object_id, from_field=None):
        petition = super().get_object(request, object_id, from_field)
        if petition and request.method == "POST":
            # Locked while it is saved or sent, so that it cannot be sent twice at the same time.
            petition.refresh_from_db(from_queryset=Petition.objects.select_for_update())
        return petition

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return super().has_change_permission(request, obj) and not (obj and obj.sent_at)

    def changelist_view(self, request, extra_context=None):
        return super().changelist_view(request, {"title": "Predstavke", **(extra_context or {})})

    def change_view(self, request, object_id, form_url="", extra_context=None):
        context = {
            "title": "Predstavka",
            "can_send": can_send(),
            "debug_sending": settings.DEBUG,
            "has_key": bool(settings.RESEND_API_KEY),
            "guide_url": f"{settings.SITE_URL.rstrip('/')}/kome-se-prijavljuje#nadleznost",
            "sender": settings.PETITION_SENDER,
        }
        return super().change_view(request, object_id, form_url, context | (extra_context or {}))

    def save_model(self, request, petition, form, change):
        # From now on only people change it, not the daily job.
        petition.automatic = False
        super().save_model(request, petition, form, change)

    def save_related(self, request, form, formsets, change):
        super().save_related(request, form, formsets, change)
        if "_reports" in request.POST:
            # The photos that were left out stay out, and the new reports bring theirs.
            petition = form.instance
            reports = petition.reports.all()
            added = reports.exclude(pk__in=[report.pk for report in form.current_reports])
            petition.photos.remove(*petition.photos.exclude(report__in=reports))
            petition.photos.add(*ReportPhoto.objects.filter(report__in=added))
            write_petition(petition, request.user)

    def response_change(self, request, petition):
        here = redirect("admin:reports_petition_change", petition.pk)
        if "_reports" in request.POST:
            messages.success(
                request, f"Tekst je napravljen ponovo. Broj prijava u predstavci: {petition.reports.count()}."
            )
        elif "_trial" in request.POST:
            if self.deliver(request, petition, send_trial, petition):
                messages.success(request, f"Proba je poslata na {petition.reply_to}. Inspekciji nije poslato ništa.")
        elif "_send" in request.POST:
            if self.deliver(request, petition, send_petition, petition, request.user):
                messages.success(
                    request, "Predstavka je poslata, a njene prijave imaju status „Prosleđena inspekciji“."
                )
        else:
            messages.success(request, "Nacrt je sačuvan.")
        return here

    def deliver(self, request, petition, send, *args):
        if not can_send():
            messages.error(request, "Slanje nije podešeno. Nacrt je sačuvan.")
            return False
        try:
            send(*args)
        except OSError as error:  # Also every error of smtplib.
            logger.exception("Petition %s was not sent", petition.pk)
            messages.error(
                request,
                f"Slanje nije uspelo, a nacrt je sačuvan. Pre novog pokušaja proverite u Resendu da imejl ipak nije otišao. Greška: {error}",
            )
            return False
        return True
