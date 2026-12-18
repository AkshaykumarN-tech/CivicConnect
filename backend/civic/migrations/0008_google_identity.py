from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("civic", "0007_department_tasks")]
    operations = [
        migrations.AddField(
            model_name="user", name="google_sub",
            field=models.CharField(max_length=255, unique=True, null=True, editable=False),
        ),
    ]
