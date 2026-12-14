from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("reports", "0011_one_petition_for_a_report"),
    ]

    operations = [
        migrations.AddField(
            model_name="reportphoto",
            name="taken_on",
            field=models.DateField(blank=True, editable=False, null=True, verbose_name="snimljena"),
        ),
        migrations.AddField(
            model_name="petition",
            name="checked",
            field=models.TextField(
                blank=True,
                help_text="Ko je i kako proverio da prijave i fotografije zaista prikazuju ovaj objekat. Ne šalje se inspekciji.",
                verbose_name="provera",
            ),
        ),
    ]
