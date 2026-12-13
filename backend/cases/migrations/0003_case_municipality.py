from django.db import migrations, models

import reports.models

# The cases from first_cases/cases.json. Any other case gets its municipality when somebody saves it in the admin.
FIRST_CASES = {
    "prokop": "Beograd: Savski venac",
    "gak-visegradska": "Beograd: Savski venac",
    "deseta-gimnazija": "Beograd: Novi Beograd",
}


def fill_in(apps, schema_editor):
    for slug, municipality in FIRST_CASES.items():
        # update() does not change the time of the last change.
        apps.get_model("cases", "Case").objects.filter(slug=slug).update(municipality=municipality)


class Migration(migrations.Migration):
    dependencies = [
        ("cases", "0002_case_image_source"),
    ]

    operations = [
        migrations.AddField(
            model_name="case",
            name="municipality",
            field=models.CharField(
                choices=reports.models.municipality_choices,
                default="",
                max_length=60,
                verbose_name="opština ili grad",
            ),
            preserve_default=False,
        ),
        migrations.RunPython(fill_in, migrations.RunPython.noop),
    ]
