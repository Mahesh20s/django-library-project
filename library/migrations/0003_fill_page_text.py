from django.db import migrations

PAGES = ["Dashboard", "Book", "Author", "Category", "Publisher", "Announcement", "Member", "Borrow",
         "IssueBook", "Reservation", "Fine", "Event", "BookRequest", "Login"]


def add_rows(apps, schema_editor):
    """Create one row per page, holding the current wording, so it can be edited in the admin."""
    for name in PAGES:
        model = apps.get_model("library", f"{name}Page")
        if not model.objects.exists():
            model.objects.create()


class Migration(migrations.Migration):
    dependencies = [("library", "0002_page_text")]
    operations = [migrations.RunPython(add_rows, migrations.RunPython.noop)]
