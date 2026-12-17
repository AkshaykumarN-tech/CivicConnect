from django.db import migrations

def seed(apps,schema_editor):
    for name in ["Water Supply","Roads and Infrastructure","Electricity","Sanitation and Waste Management","Public Health","Police and Public Safety"]:
        apps.get_model("civic","Department").objects.get_or_create(name=name)

class Migration(migrations.Migration):
    dependencies=[("civic","0001_initial")]
    operations=[migrations.RunPython(seed,migrations.RunPython.noop)]
