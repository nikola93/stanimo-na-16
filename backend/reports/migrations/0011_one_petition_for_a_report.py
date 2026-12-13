import django.db.models.deletion
from django.db import migrations, models
from django.db.models import F


def keep_one_petition(apps, schema_editor):
    """A report that was in more petitions stays in the last one that was sent, or else in the last draft."""
    Report = apps.get_model("reports", "Report")
    Petition = apps.get_model("reports", "Petition")
    for report in Report.objects.all():
        petitions = Petition.objects.filter(old_reports=report).order_by(F("sent_at").desc(nulls_last=True), "-pk")
        Report.objects.filter(pk=report.pk).update(petition=petitions.first())


class Migration(migrations.Migration):
    dependencies = [("reports", "0010_petitions_have_cases")]

    operations = [
        migrations.RenameField("petition", "reports", "old_reports"),
        migrations.AddField(
            model_name="report",
            name="petition",
            field=models.ForeignKey(
                editable=False,
                null=True,
                on_delete=django.db.models.deletion.SET_NULL,
                related_name="reports",
                to="reports.petition",
                verbose_name="predstavka",
            ),
        ),
        migrations.RunPython(keep_one_petition, migrations.RunPython.noop),
        migrations.RemoveField("petition", "old_reports"),
    ]
