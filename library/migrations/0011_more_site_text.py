from django.db import migrations

TEXTS = [('author_list', 'Next →'), ('author_list', '← Previous'), ('base', 'Contact'), ('base', 'My Library · Built with Django & Django REST Framework'), ('base', 'My account'), ('base', 'Reports'), ('base', '· staff'), ('book_detail', 'Buy this book (Rs.'), ('buy', 'Buy'), ('buy', 'Continue to payment'), ('buy', 'Price Rs.'), ('buy', 'delivery.'), ('buy', 'each, plus Rs.'), ('checkout', 'Online payment is not available right now.'), ('checkout', 'Paid'), ('checkout', 'Pay with Razorpay'), ('checkout', 'Payment'), ('checkout', 'Rs.'), ('contact', 'Contact'), ('contact', 'Contact form'), ('contact', 'Office map'), ('contact', 'Submit'), ('contact', 'Visit our office'), ('fine_list', 'Pay online'), ('member_detail', '· Member since'), ('member_list', 'Next →'), ('member_list', '← Previous'), ('my_account', ', returned'), ('my_account', 'Due'), ('my_account', 'My account'), ('my_account', 'My books'), ('my_account', 'My orders'), ('my_account', 'No books borrowed yet.'), ('my_account', 'No orders yet.'), ('my_account', 'Pay fine Rs.'), ('pagination', 'Next →'), ('pagination', '← Previous'), ('reports', 'Copies sold'), ('reports', 'Most borrowed'), ('reports', 'No borrows yet.'), ('reports', 'Paid orders, with delivery'), ('reports', 'Reports'), ('reports', 'Rs.'), ('reports', 'Sales and most borrowed books.')]


def add_rows(apps, schema_editor):
    SiteText = apps.get_model("library", "SiteText")
    for page, original in TEXTS:
        SiteText.objects.get_or_create(page=page, original=original)


class Migration(migrations.Migration):
    dependencies = [("library", "0010_member_login")]
    operations = [migrations.RunPython(add_rows, migrations.RunPython.noop)]
