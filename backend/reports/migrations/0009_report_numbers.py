from django.db import migrations, models
from django.db.models.functions import Concat


def write_new_numbers(apps, schema_editor):
    """Petitions that were sent stay as they were sent. The drafts get the new numbers of their reports."""
    for petition in apps.get_model("reports", "Petition").objects.filter(sent_at=None):
        text = petition.text
        for report in petition.reports.all():
            old, new = report.reference, f"PRIJAVA-{report.pk}"
            for before, after in ((f"prijave broj {old}", f"prijave {new}"), (f"Prijava broj {old}", new), (old, new)):
                text = text.replace(before, after)
        if text != petition.text:
            petition.text = text
            petition.save(update_fields=["text"])


class Migration(migrations.Migration):
    dependencies = [
        ("reports", "0008_message_answer_requested_at"),
    ]

    operations = [
        migrations.RunPython(write_new_numbers, migrations.RunPython.noop),
        migrations.RemoveField(model_name="report", name="reference"),
        migrations.AddField(
            model_name="report",
            name="reference",
            field=models.GeneratedField(
                db_persist=True,
                expression=Concat(models.Value("PRIJAVA-"), "id", output_field=models.CharField()),
                output_field=models.CharField(max_length=30),
                unique=True,
                verbose_name="broj prijave",
            ),
        ),
    ]
