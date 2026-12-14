from django.db import migrations, models
from django.db.models import F, Q


def open_processed(apps, schema_editor):
    """What somebody has already worked on is not new. The rest is, until it is opened."""
    reports = apps.get_model("reports", "Report").objects
    reports.filter(~Q(status="new") | Q(petition__isnull=False)).update(opened_at=F("created_at"))
    messages = apps.get_model("reports", "Message").objects
    answered = messages.filter(answers__isnull=False).values("answers")
    messages.filter(incoming=True, pk__in=answered).update(opened_at=F("created_at"))


class Migration(migrations.Migration):
    dependencies = [("reports", "0012_photo_date_and_petition_check")]

    operations = [
        migrations.AddField(
            model_name="report",
            name="opened_at",
            field=models.DateTimeField(editable=False, null=True, verbose_name="otvorena"),
        ),
        migrations.AddField(
            model_name="message",
            name="opened_at",
            field=models.DateTimeField(editable=False, null=True, verbose_name="otvorena"),
        ),
        migrations.RunPython(open_processed, migrations.RunPython.noop),
    ]
