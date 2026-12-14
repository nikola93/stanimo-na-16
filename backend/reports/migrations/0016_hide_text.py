from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("reports", "0015_text_public"),
    ]

    operations = [
        migrations.RemoveField(model_name="message", name="text_public"),
        migrations.RemoveField(model_name="petition", name="text_public"),
        migrations.AddField(
            model_name="message",
            name="hide_text",
            field=models.BooleanField(default=False, editable=False, verbose_name="tekst sakriven"),
        ),
        migrations.AddField(
            model_name="petition",
            name="hide_text",
            field=models.BooleanField(default=False, editable=False, verbose_name="tekst sakriven"),
        ),
    ]
