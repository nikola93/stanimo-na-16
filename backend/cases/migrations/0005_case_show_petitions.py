from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("cases", "0004_case_summary_optional"),
    ]

    operations = [
        migrations.AddField(
            model_name="case",
            name="show_petitions",
            field=models.BooleanField(
                default=False,
                help_text="Na stranici se vide poslate predstavke: kada i kome, rok i da li je inspekcija odgovorila. "
                "Tekst predstavki, prijava i poruka se ne vidi.",
                verbose_name="prikaži predstavke",
            ),
        ),
    ]
