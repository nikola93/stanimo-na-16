import logging
import re
from functools import partial

from django import forms
from django.conf import settings
from django.contrib import admin, messages
from django.contrib.admin.actions import delete_selected
from django.contrib.admin.helpers import ACTION_CHECKBOX_NAME
from django.contrib.admin.utils import unquote
from django.contrib.admin.views.main import ORDER_VAR, ChangeList
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction
from django.db.models import Count, Exists, F, OuterRef, Q, Subquery
from django.http import FileResponse, HttpResponseNotAllowed
from django.shortcuts import get_object_or_404, redirect
from django.urls import path, reverse
from django.utils import timezone
from django.utils.formats import date_format
from django.utils.html import format_html, format_html_join
from django.utils.safestring import mark_safe
from django.utils.text import Truncator

from cases.correspondence import summary
from cases.models import Case

from .inspections import inspection_place, inspection_places, inspections_for, place_of_address
from .mail import (
    MESSAGE_TIME,
    can_request_answer,
    conversation,
    conversations,
    make_answer,
    make_message,
    request_answer,
    same_conversations,
    send_answer,
)
from .models import (
    Issue,
    Message,
    MessageAttachment,
    Notice,
    Petition,
    Report,
    ReportPhoto,
    last,
    municipality_choices,
)
from .municipalities import MUNICIPALITIES
from .petition import can_send, chosen_inspections, make_case, make_petition, send_petition, send_trial, write_petition
from .similar import similar_reports, simplify

logger = logging.getLogger(__name__)
# Rows on one page of a list. A longer page is hard to scan.
PER_PAGE = 10

admin.site.site_header = settings.SITE_NAME
admin.site.site_title = settings.SITE_NAME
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


class MunicipalityFilter(admin.SimpleListFilter):
    """Not among the filters, but a field next to the search, see templates/admin/search_form.html.

    Finds "čačak" when "cacak" is written, and all parts of Belgrade for "beograd".
    """

    title = "opština"
    parameter_name = "municipality"
    field = "municipality"

    def lookups(self, request, model_admin):
        # All of them, the same as on the public site. A municipality without anything gives an empty list.
        return municipality_choices()

    def found(self):
        written = simplify(self.value() or "")
        names = {name: simplify(name) for name in MUNICIPALITIES}
        # "Bor" is not also "Sombor", and "Novi" is every place that has a word with that beginning.
        return [name for name, simple in names.items() if simple == written] or [
            name for name, simple in names.items() if f" {written}" in f" {simple}"
        ]

    def queryset(self, request, queryset):
        if not simplify(self.value() or ""):
            return queryset
        return queryset.filter(**{f"{self.field}__in": self.found()})


class MessageMunicipalityFilter(MunicipalityFilter):
    """By the petition, or in a conversation without one, by the place of its request."""

    def queryset(self, request, queryset):
        if not simplify(self.value() or ""):
            return queryset
        found = self.found()
        places = {inspection_place(name) for name in found}
        return queryset.filter(
            Q(petition__municipality__in=found)
            | Q(letter_of__municipality__in=found)
            | Q(petition=None, request=None, municipality__in=places)
            | Q(petition=None, request__municipality__in=places)
        )


class PetitionFilter(admin.SimpleListFilter):
    title = "predstavka"
    parameter_name = "petition"

    def lookups(self, request, model_admin):
        return [("sent", "Poslata"), ("draft", "Nacrt"), ("none", "Nije napravljena")]

    def queryset(self, request, queryset):
        match self.value():
            case "sent":
                return queryset.filter(petition__sent_at__isnull=False)
            case "draft":
                return queryset.filter(petition__isnull=False, petition__sent_at=None)
            case "none":
                return queryset.filter(petition=None)
        return queryset


class PetitionCaseFilter(admin.SimpleListFilter):
    """A petition belongs to the cases of its reports. The list of cases links here."""

    title = "slučaj"
    parameter_name = "case"

    def lookups(self, request, model_admin):
        cases = Case.objects.filter(reports__petition__isnull=False).distinct().order_by("title")
        return [*((str(case.pk), case.title) for case in cases), ("none", "Bez slučaja")]

    def queryset(self, request, queryset):
        # Not a join, because a petition can have many reports from the same case.
        reports = Report.objects.filter(petition=OuterRef("pk"))
        value = self.value()
        if not value:
            return queryset
        if value == "none":
            return queryset.filter(~Exists(reports.filter(case__isnull=False)))
        return queryset.filter(Exists(reports.filter(case=value))) if value.isdecimal() else queryset.none()


class SentFilter(admin.SimpleListFilter):
    title = "stanje"
    parameter_name = "sent"

    def lookups(self, request, model_admin):
        return [("yes", "Poslata"), ("no", "Nacrt")]

    def queryset(self, request, queryset):
        return queryset.filter(sent_at__isnull=self.value() == "no") if self.value() else queryset


class MessageFilter(admin.SimpleListFilter):
    """For the rows of conversations() in mail.py."""

    title = "stanje"
    parameter_name = "state"

    def lookups(self, request, model_admin):
        return [
            ("received", "Primljena poruka"),
            ("unlinked", "Bez predstavke"),
            ("draft", "Nacrt"),
            ("sent", "Poslata poruka"),
        ]

    def queryset(self, request, queryset):
        match self.value():
            case "received":
                return queryset.filter(incoming=True, draft_id=None)
            case "unlinked":
                return queryset.filter(petition=None, letter_of=None)
            case "draft":
                return queryset.filter(draft_id__isnull=False)
            case "sent":
                return queryset.filter(sent_at__isnull=False, draft_id=None)
        return queryset


class UnopenedFilter(admin.SimpleListFilter):
    title = "otvaranje"
    parameter_name = "unopened"

    def lookups(self, request, model_admin):
        return [("yes", "Još nije otvoreno")]

    def queryset(self, request, queryset):
        if not self.value():
            return queryset
        return queryset.filter(is_unopened=True) if queryset.model is Message else queryset.filter(opened_at=None)


def mark_opened(request, queryset):
    """Takes what is shown on a page out of the number in the menu."""
    if request.method == "GET":
        queryset.filter(opened_at=None).update(opened_at=timezone.now())


def with_dot(text, is_unopened):
    if not is_unopened:
        return text
    return format_html(
        '<span class="unopened" title="Još nije otvoreno"><span class="visually-hidden">Neotvoreno: </span></span>{}',
        text,
    )


def deliver(request, name, send, *args):
    """Sends a saved draft, and says so if it fails."""
    if not can_send():
        messages.error(request, "Slanje nije podešeno. Nacrt je sačuvan.")
        return False
    try:
        send(*args)
    except OSError as error:  # Also every error of smtplib.
        logger.exception("%s was not sent", name)
        messages.error(
            request,
            f"Slanje nije uspelo, a nacrt je sačuvan. Pre novog pokušaja proverite u Resendu da imejl ipak nije otišao. Greška: {error}",
        )
        return False
    return True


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


class GroupedChangeList(ChangeList):
    """Has a heading for each group of rows, if the list is sorted by one of the columns from grouped_by."""

    def get_ordering_field_columns(self):
        # Django cannot tell which column the default order belongs to.
        if ORDER_VAR not in self.params:
            return {self.list_display.index(next(iter(self.model_admin.grouped_by))): "asc"}
        return super().get_ordering_field_columns()

    def get_results(self, request):
        super().get_results(request)
        self.group_headings = {}
        sorted_by = next(iter(self.get_ordering_field_columns()), None)
        for column, (group_of, heading) in self.model_admin.grouped_by.items():
            if self.list_display.index(column) == sorted_by:
                groups = [group_of(row) for row in self.result_list]
                for index, group in enumerate(groups):
                    if index == 0 or group != groups[index - 1]:
                        self.group_headings[index] = heading(group)


class MarkReadAdmin(admin.ModelAdmin):
    """A button over the list and an action for the chosen rows, after which nothing there counts as new."""

    def unopened(self, queryset):
        """What among these nobody has opened yet."""
        return queryset.filter(opened_at=None)

    @admin.action(description="Označi kao pročitano", permissions=["view"])
    def mark_read(self, request, queryset):
        count = self.unopened(queryset).update(opened_at=timezone.now())
        messages.success(request, "Sve je već bilo pročitano." if not count else "Označeno je kao pročitano.")
        if UnopenedFilter.parameter_name in request.GET:
            # The rows would just disappear from the list, so it starts over without filters.
            return redirect(f"admin:{self.opts.app_label}_{self.opts.model_name}_changelist")
        return None

    def mark_all_read_view(self, request):
        if request.method != "POST":
            return HttpResponseNotAllowed(["POST"])
        if not self.has_view_permission(request):
            raise PermissionDenied
        self.mark_read(request, self.model.objects.all())
        return redirect(f"admin:{self.opts.app_label}_{self.opts.model_name}_changelist")

    def get_urls(self):
        url = path(
            "mark-read/",
            self.admin_site.admin_view(self.mark_all_read_view),
            name=f"{self.opts.app_label}_{self.opts.model_name}_mark_read",
        )
        return [url, *super().get_urls()]

    def changelist_view(self, request, extra_context=None):
        context = {"has_unopened": self.unopened(self.model.objects.all()).exists()}
        return super().changelist_view(request, context | (extra_context or {}))


class GroupedAdmin(admin.ModelAdmin):
    # {column: (the group of a row, the heading of a group)}. The list is first sorted by the first column.
    grouped_by = {}

    def get_changelist(self, request, **kwargs):
        return GroupedChangeList


def petition_link(petition):
    if not petition:
        return None
    url = reverse("admin:reports_petition_change", args=[petition.pk])
    return format_html('<a href="{}">Predstavka {}</a>', url, petition.pk)


def petition_heading(petition):
    if not petition:
        return "Bez predstavke"
    url = reverse("admin:reports_petition_change", args=[petition.pk])
    return format_html('<a href="{}">Predstavka {}: {}</a> <span>{}</span>', url, petition.pk, petition, petition.state)


def case_heading(case):
    if not case:
        return "Bez slučaja"
    state = "Objavljen" if case.is_published else "Nije objavljen"
    return format_html("Slučaj: {} <span>{}</span>", case_link(case), state)


# In Postgres the empty ones come first, so the reports that still need a petition are on top.
BY_PETITION = F("petition").desc()
# Petitions are connected to cases through their reports.
BY_CASE = Subquery(Case.objects.filter(reports__petition=OuterRef("pk")).order_by("-pk").values("pk")[:1]).desc()


class ReportForm(forms.ModelForm):
    def clean_case(self):
        case = self.cleaned_data["case"]
        if not case and self.instance.petition_id:
            raise ValidationError("Prijava je u predstavci, pa mora da ima slučaj. Izaberite drugi ili dodajte nov.")
        return case


@admin.register(Report)
class ReportAdmin(MarkReadAdmin, GroupedAdmin):
    form = ReportForm
    list_per_page = PER_PAGE
    list_display = [
        "number",
        "created_at",
        "status",
        "case_title",
        "petition_link",
        "building_name",
        "municipality",
        "issue_list",
        "photo_count",
    ]
    list_select_related = ["case", "petition"]
    actions = ["make_one_petition", "mark_read"]
    show_facets = admin.ShowFacets.ALWAYS
    list_filter = [
        "status",
        UnopenedFilter,
        ("case", CaseFilter),
        PetitionFilter,
        MunicipalityFilter,
        "building_type",
        IssueFilter,
    ]
    search_fields = ["reference", "building_name", "address", "description", "internal_note"]
    ordering = [BY_PETITION, "-created_at"]
    grouped_by = {
        "petition_link": (lambda report: report.petition, petition_heading),
        "case_title": (lambda report: report.case, case_heading),
    }
    date_hierarchy = "created_at"
    inlines = [ReportPhotoInline]
    fieldsets = [
        ("Obrada", {"fields": ["reference", "created_at", "status", "case", "petition_link", "internal_note"]}),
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
        "petition_link",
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
        return super().get_queryset(request).annotate(photo_count=Count("photos"))

    # Sorted as a number, so that 10 is after 9.
    @admin.display(description="broj prijave", ordering="pk")
    def number(self, report):
        return with_dot(report.reference, not report.opened_at)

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

    @admin.display(description="slučaj", ordering=F("case").desc())
    def case_title(self, report):
        return case_link(report.case)

    @admin.display(description="predstavka", ordering=BY_PETITION)
    def petition_link(self, report):
        return petition_link(report.petition) or "-"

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
        response = super().change_view(request, object_id, form_url, {"title": "Prijava", **(extra_context or {})})
        mark_opened(request, Report.objects.filter(pk=unquote(object_id)))
        return response

    def save_model(self, request, report, form, change):
        super().save_model(request, report, form, change)
        if "case" not in form.changed_data or not report.case or not report.petition:
            return
        # A petition is about one building, so all its reports belong to the same case.
        others = report.petition.reports.exclude(case=report.case)
        if references := [other.reference for other in others.order_by("pk")]:
            Report.objects.filter(reference__in=references).update(case=report.case)
            messages.info(request, f"Isti slučaj su dobile i prijave iz iste predstavke: {', '.join(references)}.")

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
        """Opens the petition of this report, and makes a draft first if there is none."""
        if request.method != "POST":
            return HttpResponseNotAllowed(["POST"])
        with transaction.atomic():
            # Locked, so that a double click does not make two drafts.
            report = get_object_or_404(Report.objects.select_for_update(), pk=pk)
            if not self.has_change_permission(request, report):
                raise PermissionDenied
            petition = report.petition or make_petition([report], request.user)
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
            chosen = Report.objects.select_for_update().filter(pk__in=[report.pk for report in reports])
            reports = list(chosen.order_by("created_at"))
            petitions = {report.petition_id for report in reports}
            if petitions == {None}:
                petitions = {make_petition(reports, request.user).pk}
        if len(petitions) == 1:
            return redirect("admin:reports_petition_change", petitions.pop())
        taken = [f"{report.reference} (Predstavka {report.petition_id})" for report in reports if report.petition_id]
        messages.error(
            request,
            "Predstavka nije napravljena, jer prijava može da bude samo u jednoj, a ove su već u nekoj: "
            f"{', '.join(taken)}. Ako ta predstavka još nije poslata, obrišite njen nacrt i ponovo označite prijave.",
        )
        return None


class PetitionForm(forms.ModelForm):
    reports = forms.ModelMultipleChoiceField(
        Report.objects.none(),
        widget=forms.CheckboxSelectMultiple,
        error_messages={"required": "Izaberite bar jednu prijavu."},
    )
    # Every petition belongs to a case, so an empty choice makes a new one.
    case = forms.ModelChoiceField(Case.objects.order_by("title"), required=False, empty_label="Napravi nov slučaj")
    inspections = forms.MultipleChoiceField(required=False, widget=forms.CheckboxSelectMultiple)
    photos = forms.ModelMultipleChoiceField(
        ReportPhoto.objects.none(), required=False, widget=forms.CheckboxSelectMultiple
    )

    class Meta:
        model = Petition
        fields = ["reports", "case", "inspections", "subject", "text", "photos", "checked", "reply_to"]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.inspections = inspections_for(self.instance.municipality)
        self.fields["inspections"].choices = [(inspection.key, inspection) for inspection in self.inspections]

        self.current_reports = list(self.instance.reports.order_by("created_at"))
        similar = similar_reports(self.current_reports)
        # A report that already has another petition cannot be added, but a person should know about it.
        self.reports_elsewhere = [report for report in similar if report.petition]
        free = [report.pk for report in similar if not report.petition]
        reports = self.fields["reports"]
        reports.initial = self.current_reports
        reports.queryset = Report.objects.filter(
            pk__in=[*free, *(report.pk for report in self.current_reports)]
        ).order_by("created_at")
        # Shown next to the reports that can be added.
        reports.label_from_instance = lambda report: ", ".join(similar.get(report, []))
        self.current_case = case_of(self.instance)
        self.fields["case"].initial = self.current_case
        self.fields["case"].label_from_instance = lambda case: (
            ", ".join(filter(None, [case.title, case.municipality]))
            + ("" if case.is_published else " (nije objavljen)")
        )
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

    def _save_m2m(self):
        super()._save_m2m()
        reports = self.instance.reports
        reports.set(self.cleaned_data["reports"])
        reports.update(case=self.cleaned_data["case"] or make_case(reports.earliest("created_at")))

    def clean_for_inspection(self, data):
        chosen = [inspection for inspection in self.inspections if inspection.key in data.get("inspections", [])]
        if not chosen:
            self.add_error("inspections", "Izaberite bar jednu inspekciju.")
        if not data.get("checked", "").strip():
            self.add_error("checked", "Upišite ko je i kako proverio da prijave i fotografije prikazuju ovaj objekat.")
        for inspection in chosen:
            if not inspection.email:
                self.add_error("inspections", f"{inspection}: imejl adresa nije poznata, pa slanje odavde nije moguće.")
        for name in ("subject", "text"):
            if blanks := re.findall(r"\[[^\]]+\]", data.get(name, "")):
                self.add_error(name, ValidationError(f"Dopunite delove u uglastim zagradama: {', '.join(blanks)}"))


def case_of(petition):
    return last(report.case for report in petition.reports.all() if report.case)


@admin.register(Petition)
class PetitionAdmin(GroupedAdmin):
    """Petitions are made from reports. Drafts can be changed and sent, sent ones can only be read."""

    form = PetitionForm
    list_per_page = PER_PAGE
    list_display = ["building", "state", "inspection_names", "report_links", "case_links", "created_at"]
    list_filter = [MunicipalityFilter, PetitionCaseFilter, SentFilter]
    show_facets = admin.ShowFacets.ALWAYS
    search_fields = ["building", "reports__reference", "subject", "text", "sent_to"]
    ordering = [BY_CASE, "-created_at"]
    grouped_by = {"case_links": (case_of, case_heading)}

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
        return format_html_join(
            ", ",
            "{}",
            ((report_link(report),) for report in sorted(petition.reports.all(), key=lambda report: report.pk)),
        )

    @admin.display(description="slučaj", ordering=BY_CASE)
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
            "title": f"Predstavka {unquote(object_id)}",
            "can_send": can_send(),
            "debug_sending": settings.DEBUG,
            "has_key": bool(settings.RESEND_API_KEY),
            "guide_url": f"{settings.SITE_URL.rstrip('/')}/kome-se-prijavljuje#nadleznost",
            "sender": settings.PETITION_SENDER,
            "can_request_answer": can_request_answer(),
        }
        petition = self.get_queryset(request).filter(pk=unquote(object_id)).first()
        if petition:
            context["case"] = case_of(petition)
        if petition and petition.sent_at:
            context["conversation"] = conversation(petition)
        response = super().change_view(request, object_id, form_url, context | (extra_context or {}))
        if petition and petition.sent_at:
            mark_opened(request, petition.messages.filter(incoming=True))
        return response

    def save_model(self, request, petition, form, change):
        # From now on only people change it, not the daily job.
        petition.automatic = False
        super().save_model(request, petition, form, change)

    def save_related(self, request, form, formsets, change):
        super().save_related(request, form, formsets, change)
        before = form.current_case
        if before and not before.is_published and not before.reports.exists():
            text = "Slučaj „{}“ više nema nijednu prijavu i nije objavljen. Ako vam ne treba, obrišite ga."
            messages.info(request, format_html(text, case_link(before)))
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
            if deliver(request, f"Petition {petition.pk}", send_trial, petition):
                messages.success(request, f"Proba je poslata na {petition.reply_to}. Inspekciji nije poslato ništa.")
        elif "_send" in request.POST:
            if deliver(request, f"Petition {petition.pk}", send_petition, petition, request.user):
                messages.success(
                    request, "Predstavka je poslata, a njene prijave imaju status „Prosleđena inspekciji“."
                )
        else:
            messages.success(request, "Nacrt je sačuvan.")
        return here


class ReceivedForm(forms.ModelForm):
    """A received email is never changed. A person only chooses its petition."""

    class Meta:
        model = Message
        fields = ["petition", "request", "is_receipt", "sender_checked"]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        petition = self.fields["petition"]
        petition.queryset = Petition.objects.filter(sent_at__isnull=False).order_by("-sent_at")
        petition.empty_label = "Nije povezana"
        petition.label_from_instance = lambda sent: (
            f"{sent.building}, {sent.municipality}, poslata {sent.sent_at:%d.%m.%Y.} (predstavka {sent.pk})"
        )
        request = self.fields["request"]
        request.queryset = Message.objects.filter(
            incoming=False, sent_at__isnull=False, petition=None, letter_of=None, answers=None, request=None
        ).order_by("-sent_at")
        request.empty_label = "Nije povezana"
        request.label_from_instance = lambda sent: f"{sent.subject}, {sent.address}, poslata {sent.sent_at:%d.%m.%Y.}"


class AnswerForm(forms.ModelForm):
    """For an answer, which goes to the sender of the email, or a message to one of the recipients of the petition."""

    address = forms.ChoiceField()

    class Meta:
        model = Message
        fields = ["municipality", "subject", "text"]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        message = self.instance
        if message.is_request:
            self.fields["municipality"] = forms.ChoiceField(
                label="Opština ili grad",
                required=False,
                choices=[("", "Nije izabrano"), *((place, place) for place in inspection_places())],
            )
            # Guessed from the address until a person chooses.
            self.initial["municipality"] = message.municipality or place_of_address(message.address)
        else:
            self.fields.pop("municipality", None)
        if message.is_request:
            # Our own message without a petition can go to any address.
            self.fields["address"] = forms.EmailField(label="Kome", max_length=254)
            self.initial["address"] = message.address
        elif message.answers or not message.petition:
            del self.fields["address"]
        else:
            self.fields["address"].initial = message.address
            self.fields["address"].choices = [
                (address, address) for address in dict.fromkeys([*message.petition.sent_to, message.address])
            ]

    def save(self, commit=True):
        if "address" in self.cleaned_data:
            self.instance.address = self.cleaned_data["address"]
        return super().save(commit)

    def clean_subject(self):
        # An email header must be one line.
        return " ".join(self.cleaned_data["subject"].split())

    def clean_text(self):
        text = self.cleaned_data["text"].replace("\r\n", "\n")
        if "_send" in self.data and (blanks := re.findall(r"\[[^\]]+\]", text)):
            raise ValidationError(f"Dopunite delove u uglastim zagradama: {', '.join(blanks)}")
        return text


def answer_state(petition):
    """Whether the inspection answered a sent petition in time, by the same rules as on the page of its case."""
    if not petition.sent_at:
        return None
    state = summary(petition)
    deadline = date_format(state["deadline"], "j.n.Y.")
    if state["status"] == "answered":
        return f"Odgovoreno {date_format(state['answered_on'], 'j.n.Y.')}"
    if state["status"] == "overdue":
        return f"Rok istekao {deadline}, bez odgovora"
    return f"Čeka odgovor do {deadline}"


def request_of(message):
    """The request of ours that starts the conversation of a message, if there is one, see Message.is_request."""
    if message.request:
        return message.request
    return message if message.is_request else None


@admin.register(Message)
class MessageAdmin(MarkReadAdmin):
    """Emails from the inspections, and ours to them. The list has one row for each conversation."""

    list_per_page = PER_PAGE
    list_display = [
        "title",
        "petition_link",
        "place",
        "conversation_state",
        "message_count",
        "last_message",
        "last_time",
    ]
    list_filter = [MessageMunicipalityFilter, MessageFilter, UnopenedFilter]
    list_select_related = ["petition", "letter_of", "request"]
    ordering = [MESSAGE_TIME.desc()]
    show_facets = admin.ShowFacets.ALWAYS
    search_fields = [
        "subject",
        "address",
        "name",
        "text",
        "petition__building",
        "petition__reports__reference",
        "letter_of__building",
        "letter_of__reports__reference",
    ]
    actions = ["mark_read", "delete_selected"]

    def get_queryset(self, request):
        if request.resolver_match.url_name == "reports_message_changelist":
            return conversations()
        return super().get_queryset(request)

    def get_search_results(self, request, queryset, search_term):
        if not search_term:
            return queryset, False
        # Finds the conversation by any of its messages, not only by the last one.
        found, _ = super().get_search_results(request, Message.objects.all(), search_term)
        return queryset.filter(conversation__in=same_conversations(found).values("conversation")), False

    def unopened(self, queryset):
        # A row is a conversation, and only received emails can be new.
        return same_conversations(queryset).filter(incoming=True, opened_at=None)

    @admin.action(description="Obriši označene prepiske", permissions=["delete"])
    def delete_selected(self, request, queryset):
        # A sent petition stays in the list, so its first message stays too, see Message.letter_of.
        selected = same_conversations(queryset).filter(letter_of=None)
        if request.POST.get("post"):
            # Only what the page for the confirmation has shown, without emails that came after it.
            selected = selected.filter(pk__in=request.POST.getlist(ACTION_CHECKBOX_NAME))
        return delete_selected(self, request, selected)

    @admin.display(description="prepiska")
    def title(self, message):
        return with_dot(str(message.about or message), message.is_unopened)

    @admin.display(description="predstavka", ordering="petition")
    def petition_link(self, message):
        if not message.about and request_of(message):
            return "Bez predstavke"
        return petition_link(message.about) or "Nije izabrana"

    @admin.display(description="opština ili grad", ordering="petition__municipality")
    def place(self, message):
        if message.about:
            return message.about.municipality
        request = request_of(message)
        return request and request.municipality or None

    @admin.display(description="stanje")
    def conversation_state(self, message):
        request = request_of(message)
        deadline = request.request_state if request else message.about and answer_state(message.about)
        if not message.draft_id:
            state = "Primljena poruka" if message.incoming else "Poslata poruka"
            return format_html("{}<br>{}", state, deadline) if deadline else state
        url = reverse("admin:reports_message_change", args=[message.draft_id])
        draft = format_html('<a href="{}">{}</a>', url, "Automatski nacrt" if message.draft_automatic else "Nacrt")
        return format_html("{}<br>{}", draft, deadline) if deadline else draft

    @admin.display(description="broj poruka", ordering="message_count")
    def message_count(self, message):
        return message.message_count

    @admin.display(description="poslednja poruka")
    def last_message(self, message):
        sender = (message.name or message.address or "Nepoznat pošiljalac") if message.incoming else "Mi"
        # Anyone can write the number of a petition, see conversation.html.
        is_stranger = message.incoming and message.petition and not message.is_from_recipient
        is_unchecked = message.incoming and message.petition and not is_stranger and not message.sender_checked
        warning = (
            mark_safe("<strong>Druga adresa.</strong> ")
            if is_stranger
            else mark_safe("<strong>Pošiljalac nije proveren.</strong> ")
            if is_unchecked
            else ""
        )
        return format_html("{}{}: {}", warning, sender, Truncator(message.text).words(14))

    @admin.display(description="vreme", ordering=MESSAGE_TIME)
    def last_time(self, message):
        return message.sent_at or message.created_at

    def get_form(self, request, obj=None, change=False, **kwargs):
        return super().get_form(
            request, obj, change=change, form=ReceivedForm if obj and obj.incoming else AnswerForm, **kwargs
        )

    def get_fieldsets(self, request, obj=None):
        if obj and obj.incoming:
            return [(None, {"fields": ["petition", "request", "is_receipt", "sender_checked"]})]
        return [(None, {"fields": ["municipality", "subject", "text"] if obj and obj.is_request else ["subject", "text"]})]

    def formfield_for_dbfield(self, db_field, request, **kwargs):
        field = super().formfield_for_dbfield(db_field, request, **kwargs)
        if db_field.name == "petition":
            # Only the list, without Django's links for adding and deleting petitions.
            field.widget = field.widget.widget
        return field

    def get_object(self, request, object_id, from_field=None):
        message = super().get_object(request, object_id, from_field)
        if message and request.method == "POST":
            # See PetitionAdmin.
            message.refresh_from_db(from_queryset=Message.objects.select_for_update())
        return message

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return super().has_change_permission(request, obj) and not (obj and obj.sent_at)

    def changelist_view(self, request, extra_context=None):
        context = {"title": "Poruke", "can_write": self.has_change_permission(request)}
        return super().changelist_view(request, context | (extra_context or {}))

    def change_view(self, request, object_id, form_url="", extra_context=None):
        context = {
            "title": "Poruka",
            "can_send": can_send(),
            "debug_sending": settings.DEBUG,
            "sender": settings.PETITION_SENDER,
            "can_request_answer": can_request_answer(),
        }
        message = self.get_queryset(request).filter(pk=unquote(object_id)).first()
        if message and message.letter_of:
            # The petition itself is read on its own page, with the emails about it.
            return redirect("admin:reports_petition_change", message.letter_of.pk)
        if message:
            context["conversation"] = conversation(message.petition, message)
            # The assistant drafts only the first answer to an email, see AnswerCreateView.
            context["can_request_draft"] = (
                can_request_answer()
                and message.answers
                and message.answers.can_be_answered_by_assistant
                and not message.answers.drafts.filter(sent_at__isnull=False).exists()
            )
        response = super().change_view(request, object_id, form_url, context | (extra_context or {}))
        if message:
            shown = same_conversations(Message.objects.filter(pk=message.pk))
            mark_opened(request, shown.filter(incoming=True))
        return response

    def save_model(self, request, message, form, change):
        # From now on only people change it, not the daily job.
        message.automatic = False
        super().save_model(request, message, form, change)
        if message.incoming:
            # The drafts of answers belong to the same petition.
            message.drafts.update(petition=message.petition)

    def response_change(self, request, message):
        here = redirect("admin:reports_message_change", message.pk)
        if "_send" in request.POST and not message.incoming:
            if deliver(request, f"Message {message.pk}", send_answer, message, request.user):
                messages.success(request, "Odgovor je poslat." if message.answers else "Poruka je poslata.")
        else:
            messages.success(request, "Predstavka je izabrana." if message.incoming else "Nacrt je sačuvan.")
        return here

    def get_urls(self):
        answer_url = path(
            "<int:pk>/answer/", self.admin_site.admin_view(self.answer_view), name="reports_message_answer"
        )
        request_url = path(
            "<int:pk>/request-answer/",
            self.admin_site.admin_view(self.request_answer_view),
            name="reports_message_request_answer",
        )
        attachment_url = path(
            "attachment/<int:pk>/",
            self.admin_site.admin_view(self.attachment_view),
            name="reports_message_attachment",
        )
        new_url = path("new/<int:petition_pk>/", self.admin_site.admin_view(self.new_view), name="reports_message_new")
        new_request_url = path(
            "new/", self.admin_site.admin_view(self.new_request_view), name="reports_message_new_request"
        )
        publish_urls = [
            path(
                f"publish/{model._meta.model_name}/<int:pk>/",
                self.admin_site.admin_view(partial(self.publish_view, model)),
                name=f"reports_{model._meta.model_name}_publish",
            )
            for model in (Petition, Message)
        ]
        return [answer_url, request_url, attachment_url, new_url, new_request_url, *publish_urls, *super().get_urls()]

    def new_request_view(self, request):
        """Opens an empty draft of a message without a petition, such as a request for information."""
        if request.method != "POST":
            return HttpResponseNotAllowed(["POST"])
        if not self.has_change_permission(request):
            raise PermissionDenied
        message = Message.objects.create(incoming=False, address="", subject="")
        return redirect("admin:reports_message_change", message.pk)

    def publish_view(self, model, request, pk):
        """Hides the text of a sent petition or email on the page of its case, or shows it again."""
        if request.method != "POST":
            return HttpResponseNotAllowed(["POST"])
        if not self.has_change_permission(request):
            raise PermissionDenied
        hide = request.POST.get("hide") == "1"
        item = get_object_or_404(model, pk=pk)
        model.objects.filter(pk=pk).update(hide_text=hide)
        if hide:
            messages.success(request, "Tekst je sakriven. Na sajtu se vidi samo da je poruka poslata ili stigla.")
        else:
            messages.success(request, "Tekst je ponovo javan na stranici slučaja, ako je slučaj objavljen.")
        petition = item if model is Petition else item.petition
        if petition:
            return redirect("admin:reports_petition_change", petition.pk)
        return redirect("admin:reports_message_change", item.pk)

    def answer_view(self, request, pk):
        """Opens the draft of an answer to a received email, and makes it first if there is none."""
        if request.method != "POST":
            return HttpResponseNotAllowed(["POST"])
        message = get_object_or_404(Message, pk=pk, incoming=True)
        if not self.has_change_permission(request, message):
            raise PermissionDenied
        return self.open_answer(message)

    def open_answer(self, message):
        with transaction.atomic():
            # Locked, so that a double click does not make two drafts.
            message = Message.objects.select_for_update().get(pk=message.pk)
            answer = message.draft_answer() or make_answer(message)
        return redirect(f"{reverse('admin:reports_message_change', args=[answer.pk])}#answer")

    def new_view(self, request, petition_pk):
        """Opens the draft of a message about a sent petition, and makes it first if there is none."""
        if request.method != "POST":
            return HttpResponseNotAllowed(["POST"])
        if not self.has_change_permission(request):
            raise PermissionDenied
        with transaction.atomic():
            # Locked, so that a double click does not make two drafts.
            sent = Petition.objects.select_for_update().filter(sent_at__isnull=False, sent_to__len__gt=0)
            petition = get_object_or_404(sent, pk=petition_pk)
            draft = petition.messages.filter(incoming=False, answers=None, sent_at=None).first()
            message = draft or make_message(petition)
        return redirect("admin:reports_message_change", message.pk)

    def request_answer_view(self, request, pk):
        """Asks the assistant to draft an answer, and opens the empty draft. The text appears there when it is ready."""
        if request.method != "POST":
            return HttpResponseNotAllowed(["POST"])
        message = get_object_or_404(Message, pk=pk, incoming=True)
        if not self.has_change_permission(request, message):
            raise PermissionDenied
        here = redirect("admin:reports_message_change", message.pk)
        if not can_request_answer() or not message.can_be_answered_by_assistant:
            return here
        if "empty_draft" in request.POST:
            # The person has deleted the text on the page of the draft, but has not saved it.
            message.drafts.filter(sent_at=None).update(text="", automatic=False)
        if message.has_answer:
            return self.open_answer(message) if message.draft_answer() else here
        try:
            request_answer(message)
        except OSError as error:
            logger.exception("The assistant was not started for message %s", message.pk)
            messages.error(
                request,
                f"Claude trenutno ne može da se pokrene. Pokušajte kasnije ili napišite odgovor sami. Greška: {error}",
            )
            return here
        return self.open_answer(message)

    def attachment_view(self, request, pk):
        if not self.has_view_permission(request):
            raise PermissionDenied
        attachment = get_object_or_404(MessageAttachment, pk=pk)
        # Always downloaded and never opened in the admin, because a stranger could have sent a page with a script.
        return FileResponse(
            attachment.file.open("rb"),
            as_attachment=True,
            filename=attachment.name,
            content_type="application/octet-stream",
        )


@admin.register(Notice)
class NoticeAdmin(MarkReadAdmin):
    """What happened on the server, under "Podešavanja". Only the server writes notices, a person reads and deletes."""

    list_display = ["last_at", "level_label", "source", "short_text", "count"]
    actions = ["mark_read", "delete_selected"]
    list_filter = ["level"]
    list_per_page = PER_PAGE
    search_fields = ["source", "text"]
    fields = ["level", "source", "text", "count", "created_at", "last_at"]
    readonly_fields = fields

    @admin.display(description="vrsta", ordering="level")
    def level_label(self, notice):
        return with_dot(notice.get_level_display(), notice.opened_at is None)

    @admin.display(description="šta se desilo")
    def short_text(self, notice):
        return Truncator(notice.text).words(25)

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def changelist_view(self, request, extra_context=None):
        response = super().changelist_view(request, {"title": "Obaveštenja", **(extra_context or {})})
        # Seen once the list has been shown. The page still has the dots, because it keeps the rows it loaded.
        if "cl" in (getattr(response, "context_data", None) or {}):
            shown = [notice.pk for notice in response.context_data["cl"].result_list]
            mark_opened(request, Notice.objects.filter(pk__in=shown))
        return response
