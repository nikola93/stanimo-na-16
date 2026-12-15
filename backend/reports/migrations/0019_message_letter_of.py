import django.db.models.deletion
from django.db import migrations, models


def fill(apps, schema_editor):
    """The petitions that were sent before this get their first message, see send_petition()."""
    Message = apps.get_model("reports", "Message")
    Petition = apps.get_model("reports", "Petition")
    for petition in Petition.objects.filter(sent_at__isnull=False, letter=None):
        Message.objects.create(
            letter_of=petition,
            incoming=False,
            address=petition.sent_to[0] if petition.sent_to else "",
            subject=petition.subject,
            text=petition.text,
            sent_at=petition.sent_at,
            sent_by=petition.sent_by,
        )


class Migration(migrations.Migration):
    dependencies = [
        ("reports", "0018_message_municipality"),
    ]

    operations = [
        migrations.AddField(
            model_name="message",
            name="letter_of",
            field=models.OneToOneField(
                editable=False,
                null=True,
                on_delete=django.db.models.deletion.CASCADE,
                related_name="letter",
                to="reports.petition",
            ),
        ),
        migrations.RunPython(fill, migrations.RunPython.noop),
    ]
