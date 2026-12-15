import django.utils.timezone
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("reports", "0020_message_sender_checked"),
    ]

    operations = [
        migrations.CreateModel(
            name="Notice",
            fields=[
                (
                    "id",
                    models.BigAutoField(
                        auto_created=True,
                        primary_key=True,
                        serialize=False,
                        verbose_name="ID",
                    ),
                ),
                (
                    "level",
                    models.CharField(
                        choices=[("info", "Obaveštenje"), ("error", "Greška")],
                        default="error",
                        max_length=10,
                        verbose_name="vrsta",
                    ),
                ),
                ("source", models.CharField(max_length=100, verbose_name="odakle")),
                ("text", models.TextField(verbose_name="šta se desilo")),
                ("count", models.PositiveIntegerField(default=1, verbose_name="puta")),
                (
                    "created_at",
                    models.DateTimeField(auto_now_add=True, verbose_name="prvi put"),
                ),
                (
                    "last_at",
                    models.DateTimeField(
                        default=django.utils.timezone.now, verbose_name="poslednji put"
                    ),
                ),
                (
                    "opened_at",
                    models.DateTimeField(
                        editable=False, null=True, verbose_name="otvoreno"
                    ),
                ),
            ],
            options={
                "verbose_name": "obaveštenje",
                "verbose_name_plural": "obaveštenja",
                "ordering": ["-last_at"],
            },
        ),
    ]
