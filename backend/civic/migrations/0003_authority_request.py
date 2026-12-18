from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("civic", "0002_departments")]
    operations = [
        migrations.CreateModel(
            name="AuthorityRequest",
            fields=[
                ("id", models.BigAutoField(primary_key=True, auto_created=True, serialize=False, verbose_name="ID")),
                ("created", models.DateTimeField(auto_now_add=True)),
                ("updated", models.DateTimeField(auto_now=True)),
                ("full_name", models.CharField(max_length=100)),
                ("designation", models.CharField(max_length=100)),
                ("office", models.CharField(max_length=150)),
                ("status", models.CharField(max_length=12, default="PENDING", db_index=True)),
                ("department", models.ForeignKey(on_delete=models.PROTECT, to="civic.department")),
                ("user", models.OneToOneField(on_delete=models.CASCADE, related_name="application", to="civic.user")),
            ],
        )
    ]
