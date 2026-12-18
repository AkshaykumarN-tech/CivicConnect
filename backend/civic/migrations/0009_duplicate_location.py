from django.db import migrations, models
from civic.location_v1 import same_location


def classify_existing(apps, schema_editor):
    matches = apps.get_model("civic", "DuplicateMatch").objects.using(schema_editor.connection.alias)
    rows = matches.values_list("pk", "petition__location", "petition__pin",
                               "other__location", "other__pin").order_by("pk")
    accepted = []
    for pk, area, pin, other_area, other_pin in rows.iterator(chunk_size=500):
        if same_location(area, pin, other_area, other_pin):
            accepted.append(pk)
        if len(accepted) >= 500:
            matches.filter(pk__in=accepted).update(location_match=True)
            accepted.clear()
    if accepted:
        matches.filter(pk__in=accepted).update(location_match=True)


class Migration(migrations.Migration):
    dependencies = [("civic", "0008_google_identity")]
    operations = [
        migrations.AddField(model_name="duplicatematch", name="location_match",
                            field=models.BooleanField(default=False)),
        migrations.RunPython(classify_existing, migrations.RunPython.noop),
    ]
