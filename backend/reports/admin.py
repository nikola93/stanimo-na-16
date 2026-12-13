from django.conf import settings
from django.contrib import admin
from django.core.exceptions import PermissionDenied
from django.db.models import Count
from django.http import FileResponse
from django.shortcuts import get_object_or_404, render
from django.urls import path, reverse
from django.utils.html import format_html

from .inspections import inspections_for
from .models import Issue, Report, ReportPhoto
from .petition import petition_subject, petition_text


admin.site.site_header = "Stanimo na 16"
admin.site.site_title = "Stanimo na 16"
admin.site.index_title = "Administracija"
admin.site.site_url = settings.SITE_URL
# The list of reports needs the width more than the menu does.
admin.site.enable_nav_sidebar = False


class IssueFilter(admin.SimpleListFilter):
    title = "šta je primećeno"
    parameter_name = "issue"

    def lookups(self, request, model_admin):
        return Issue.choices

    def queryset(self, request, queryset):
        return queryset.filter(issues__contains=[self.value()]) if self.value() else queryset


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
        "building_name",
        "municipality",
        "issue_list",
        "photo_count",
    ]
    list_filter = [
        "status",
        # Only municipalities that have reports, instead of all of them.
        ("municipality", admin.AllValuesFieldListFilter),
        "building_type",
        IssueFilter,
    ]
    search_fields = ["reference", "building_name", "address", "description", "internal_note"]
    date_hierarchy = "created_at"
    inlines = [ReportPhotoInline]
    fieldsets = [
        ("Obrada", {"fields": ["reference", "created_at", "status", "internal_note"]}),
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

    @admin.display(description="fotografije", ordering="photo_count")
    def photo_count(self, report):
        return report.photo_count

    @admin.display(description="mesto na mapi", empty_value="Nije označeno")
    def map_link(self, report):
        if report.latitude is None:
            return None
        return format_html(
            '<a href="https://www.openstreetmap.org/?mlat={0}&amp;mlon={1}#map=18/{0}/{1}" target="_blank">{0}, {1}</a>',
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
        return FileResponse(
            photo.image.open("rb"), content_type="image/jpeg", filename=f"{photo.report.reference}-{photo.pk}.jpg"
        )

    def petition_view(self, request, pk):
        """A petition for the inspection, to copy and send by hand. Nothing is sent or saved here."""
        report = get_object_or_404(Report, pk=pk)
        if not self.has_view_permission(request, report):
            raise PermissionDenied
        inspections = inspections_for(report.municipality)
        chosen = [inspection for inspection in inspections if inspection.key in request.GET.getlist("to")]
        chosen = chosen or inspections[:1]
        context = {
            **self.admin_site.each_context(request),
            "title": "Predstavka",
            "opts": self.opts,
            "report": report,
            "inspections": inspections,
            "chosen": chosen,
            "emails": ",".join(inspection.email for inspection in chosen if inspection.email),
            "subject": petition_subject(report),
            "text": petition_text(report, chosen, request.user),
            "guide_url": f"{settings.SITE_URL.rstrip('/')}/kome-se-prijavljuje#nadleznost",
        }
        return render(request, "admin/reports/report/petition.html", context)
