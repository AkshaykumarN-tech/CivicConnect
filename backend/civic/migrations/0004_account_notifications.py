from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("civic", "0003_authority_request")]
    operations = [
        migrations.AlterField(
            model_name="notification",
            name="petition",
            field=models.ForeignKey(null=True, on_delete=models.CASCADE, to="civic.petition"),
        )
    ]
