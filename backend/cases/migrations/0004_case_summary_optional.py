from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("cases", "0003_case_municipality"),
    ]

    operations = [
        migrations.AlterField(
            model_name="case",
            name="summary",
            field=models.TextField(
                blank=True,
                help_text="Jedna do tri rečenice, vide se i na kartici. Bez njega slučaj ne može da se objavi.",
                max_length=300,
                verbose_name="sažetak",
            ),
        ),
    ]
