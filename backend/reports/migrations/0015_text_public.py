from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("reports", "0014_message_is_receipt"),
    ]

    operations = [
        migrations.AddField(
            model_name="message",
            name="text_public",
            field=models.BooleanField(default=False, editable=False, verbose_name="tekst objavljen"),
        ),
        migrations.AddField(
            model_name="petition",
            name="text_public",
            field=models.BooleanField(default=False, editable=False, verbose_name="tekst objavljen"),
        ),
    ]
