from datetime import timedelta

from django.core.mail import send_mail
from django.core.management.base import BaseCommand
from django.utils import timezone

from library.models import Borrow


class Command(BaseCommand):
    help = "Email members whose books are overdue or due within 2 days."

    def handle(self, *args, **options):
        limit = timezone.localdate() + timedelta(days=2)
        due = Borrow.objects.filter(returned_date=None, due_date__lte=limit).select_related("book", "member")
        for b in due:
            send_mail("Library book reminder",
                      f"Hello {b.member.name}, please return '{b.book.title}' by {b.due_date:%d %b %Y}.",
                      None, [b.member.email])
        self.stdout.write(f"{len(due)} reminder(s) sent.")
