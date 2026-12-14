from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("reports", "0013_opened_at"),
    ]

    operations = [
        migrations.AddField(
            model_name="message",
            name="is_receipt",
            field=models.BooleanField(
                default=False,
                help_text="Na primer automatski odgovor ili broj predmeta. Na sajtu se ne računa kao odgovor inspekcije.",
                verbose_name="samo potvrda prijema",
            ),
        ),
    ]
