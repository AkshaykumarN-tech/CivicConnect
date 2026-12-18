from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("civic", "0005_petition_pin")]
    operations = [
        migrations.AddField(model_name="petition", name="rating",
                            field=models.PositiveSmallIntegerField(blank=True, null=True)),
    ]
