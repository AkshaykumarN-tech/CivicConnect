from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("civic", "0006_petition_rating")]
    operations = [
        migrations.CreateModel(name="DepartmentTask", fields=[
            ("id", models.BigAutoField(primary_key=True, auto_created=True, serialize=False, verbose_name="ID")),
            ("created", models.DateTimeField(auto_now_add=True)),
            ("updated", models.DateTimeField(auto_now=True)),
            ("department", models.ForeignKey(on_delete=models.PROTECT, to="civic.department")),
            ("officer", models.ForeignKey(null=True, on_delete=models.PROTECT, to="civic.user")),
            ("petition", models.ForeignKey(on_delete=models.CASCADE, to="civic.petition")),
            ("score", models.FloatField(null=True)),
            ("status", models.CharField(max_length=32, default="UNDER_REVIEW")),
        ], options={"unique_together": {("petition","department")}}),
    ]
