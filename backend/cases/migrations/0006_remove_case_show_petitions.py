from django.db import migrations


class Migration(migrations.Migration):
    dependencies = [
        ("cases", "0005_case_show_petitions"),
    ]

    operations = [
        migrations.RemoveField(model_name="case", name="show_petitions"),
    ]
