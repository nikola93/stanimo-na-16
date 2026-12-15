from django.db import migrations, models


def keep_shown(apps, schema_editor):
    """The emails received before this were already shown on the site, and a person has seen them."""
    apps.get_model("reports", "Message").objects.filter(incoming=True).update(sender_checked=True)


class Migration(migrations.Migration):
    dependencies = [
        ("reports", "0019_message_letter_of"),
    ]

    operations = [
        migrations.AddField(
            model_name="message",
            name="sender_checked",
            field=models.BooleanField(
                default=False,
                help_text="Označite kada ste sigurni da je imejl zaista poslala ova adresa, na primer kada ste "
                "proverili broj predmeta. Tek tada se vidi na sajtu.",
                verbose_name="pošiljalac je proveren",
            ),
        ),
        migrations.RunPython(keep_shown, migrations.RunPython.noop),
    ]
