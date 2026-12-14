from django.db import migrations, models


def fill(apps, schema_editor):
    """Requests that were sent before this: the place whose inspection uses the domain of the address."""
    from reports.inspections import place_of_address

    Message = apps.get_model("reports", "Message")
    requests = Message.objects.filter(incoming=False, petition=None, answers=None, request=None, municipality="")
    for message in requests:
        if place := place_of_address(message.address):
            message.municipality = place
            message.save(update_fields=["municipality"])


class Migration(migrations.Migration):
    dependencies = [
        ("reports", "0017_message_request"),
    ]

    operations = [
        migrations.AddField(
            model_name="message",
            name="municipality",
            field=models.CharField(blank=True, max_length=60, verbose_name="opština ili grad"),
        ),
        migrations.RunPython(fill, migrations.RunPython.noop),
    ]
