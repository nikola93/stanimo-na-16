from django.contrib import admin
from django.core.exceptions import PermissionDenied
from django.http import FileResponse
from django.shortcuts import get_object_or_404
from django.urls import path, reverse
from django.utils.html import format_html

from .models import Issue, Report, ReportPhoto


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
    list_display = ["reference", "created_at", "status", "building_name", "municipality", "building_type"]
    list_filter = ["status", "building_type", "created_at", "municipality"]
    search_fields = ["reference", "building_name", "address", "description"]
    date_hierarchy = "created_at"
    inlines = [ReportPhotoInline]
    # Reports are evidence: staff can change the status, not what was reported.
    fields = [
        "reference",
        "created_at",
        "status",
        "building_type",
        "building_name",
        "municipality",
        "address",
        "issue_list",
        "location_in_building",
        "description",
        "noticed_on",
        "previous_reports",
    ]
    readonly_fields = [name for name in fields if name != "status"]

    @admin.display(description="šta je primećeno")
    def issue_list(self, report):
        return ", ".join(Issue(value).label for value in report.issues)

    def has_add_permission(self, request):
        return False

    def get_urls(self):
        photo_url = path(
            "photo/<int:pk>/",
            self.admin_site.admin_view(self.photo_view),
            name="reports_photo",
        )
        return [photo_url, *super().get_urls()]

    def photo_view(self, request, pk):
        if not self.has_view_permission(request):
            raise PermissionDenied
        photo = get_object_or_404(ReportPhoto, pk=pk)
        return FileResponse(photo.image.open("rb"), content_type="image/jpeg")
