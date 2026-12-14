import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("reports", "0016_hide_text"),
    ]

    operations = [
        migrations.AddField(
            model_name="message",
            name="request",
            field=models.ForeignKey(
                blank=True,
                help_text="Naša poruka bez predstavke, na primer zahtev za informacije, na koju se ova poruka odnosi.",
                null=True,
                on_delete=django.db.models.deletion.SET_NULL,
                related_name="replies",
                to="reports.message",
                verbose_name="zahtev",
            ),
        ),
    ]
