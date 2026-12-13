import django.db.models.deletion
from django.db import migrations, models
from django.utils.text import slugify


def give_cases(apps, schema_editor):
    """The same as give_case() in petition.py, for the petitions that are already here."""
    Case = apps.get_model("cases", "Case")
    Report = apps.get_model("reports", "Report")
    for petition in apps.get_model("reports", "Petition").objects.order_by("pk"):
        reports = Report.objects.filter(petitions=petition)
        first = reports.order_by("created_at").first()
        without = list(reports.filter(case=None).values_list("pk", flat=True))
        if not without:
            continue
        case = Case.objects.filter(reports__in=reports).order_by("-pk").first() or Case.objects.create(
            title=first.building_name[:120],
            slug=f"{slugify(first.building_name)[:60]}-predstavka-{petition.pk}".strip("-"),
            place=f"{first.building_name[:80]}, {first.municipality.split(': ')[0]}",
            municipality=first.municipality,
        )
        Report.objects.filter(pk__in=without).update(case=case)


class Migration(migrations.Migration):
    dependencies = [
        ("cases", "0004_case_summary_optional"),
        ("reports", "0009_report_numbers"),
    ]

    operations = [
        migrations.AlterField(
            model_name="report",
            name="case",
            field=models.ForeignKey(
                blank=True,
                help_text="Ako ga nema, napraviće se uz predstavku. Vidi se samo u administraciji.",
                null=True,
                on_delete=django.db.models.deletion.SET_NULL,
                related_name="reports",
                to="cases.case",
                verbose_name="slučaj",
            ),
        ),
        migrations.RunPython(give_cases, migrations.RunPython.noop),
    ]
