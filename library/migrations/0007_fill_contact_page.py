from django.db import migrations


def add_row(apps, schema_editor):
    model = apps.get_model("library", "ContactPage")
    if not model.objects.exists():
        model.objects.create()


class Migration(migrations.Migration):
    dependencies = [("library", "0006_contact_payment")]
    operations = [migrations.RunPython(add_row, migrations.RunPython.noop)]
