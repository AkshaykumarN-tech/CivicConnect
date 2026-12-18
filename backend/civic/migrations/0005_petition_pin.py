from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("civic", "0004_account_notifications")]
    operations = [
        migrations.AddField(model_name="petition", name="pin", field=models.JSONField(null=True, blank=True)),
        migrations.AddField(model_name="petition", name="share_pin", field=models.BooleanField(default=False)),
    ]
