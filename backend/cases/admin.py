from django.conf import settings
from django.contrib import admin
from django.contrib.admin.widgets import AdminTextInputWidget
from django.core.files.uploadedfile import UploadedFile
from django.db import models
from django.forms import ModelForm, Textarea
from django.urls import reverse
from django.utils.html import format_html

from reports.admin import MunicipalityFilter
from reports.images import validate_photo

from .models import Case, CaseEvent, CaseSource


class CaseForm(ModelForm):
    def clean_image(self):
        image = self.cleaned_data["image"]
        if isinstance(image, UploadedFile):
            validate_photo(image)
        return image

    def clean(self):
        data = super().clean()
        if data.get("image") and not data.get("image_alt"):
            self.add_error("image_alt", "Opišite šta se vidi na fotografiji.")
        return data


class CaseEventInline(admin.TabularInline):
    model = CaseEvent
    extra = 0
    formfield_overrides = {models.TextField: {"widget": Textarea(attrs={"rows": 4, "cols": 70})}}


class CaseSourceInline(admin.TabularInline):
    model = CaseSource
    extra = 0


@admin.register(Case)
class CaseAdmin(admin.ModelAdmin):
    form = CaseForm
    list_display = ["title", "place", "municipality", "petition_count", "is_published", "updated_at"]
    list_filter = [MunicipalityFilter, "is_published"]
    show_facets = admin.ShowFacets.ALWAYS
    search_fields = ["title", "place", "summary", "text"]
    prepopulated_fields = {"slug": ["title"]}
    inlines = [CaseEventInline, CaseSourceInline]
    save_on_top = True
    fieldsets = [
        (None, {"fields": ["is_published", "title", "slug", "place", "municipality", "summary"]}),
        ("Fotografija", {"fields": ["image", "image_alt", "image_caption", "image_source"]}),
        ("Članak", {"fields": ["text", "demands"]}),
    ]

    def get_queryset(self, request):
        # Petitions are connected to a case through their reports.
        return super().get_queryset(request).annotate(petition_count=models.Count("reports__petitions", distinct=True))

    @admin.display(description="predstavke", ordering="petition_count")
    def petition_count(self, case):
        if not case.petition_count:
            return 0
        url = reverse("admin:reports_petition_changelist", query={"case": case.pk})
        return format_html('<a href="{}">{}</a>', url, case.petition_count)

    def formfield_for_dbfield(self, db_field, request, **kwargs):
        rows = {"summary": 3, "text": 18, "demands": 6}.get(db_field.name)
        if rows:
            kwargs["widget"] = Textarea(attrs={"rows": rows, "cols": 100})
        elif db_field.name in ("title", "place", "image_alt", "image_caption"):
            kwargs["widget"] = AdminTextInputWidget(attrs={"style": "width: 100%; max-width: 48rem"})
        return super().formfield_for_dbfield(db_field, request, **kwargs)

    def get_prepopulated_fields(self, request, obj=None):
        # The address of an existing page must not follow changes of its title.
        return {} if obj else self.prepopulated_fields

    def view_on_site(self, case):
        return f"{settings.SITE_URL.rstrip('/')}/slucajevi/{case.slug}" if case.is_published else None

    def changelist_view(self, request, extra_context=None):
        return super().changelist_view(request, {"title": "Slučajevi", **(extra_context or {})})

    def changeform_view(self, request, object_id=None, form_url="", extra_context=None):
        title = "Slučaj" if object_id else "Nov slučaj"
        return super().changeform_view(request, object_id, form_url, {"title": title, **(extra_context or {})})
