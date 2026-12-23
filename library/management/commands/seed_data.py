"""Fill the database with sample data:  python manage.py seed_data"""
from datetime import timedelta
from django.core.management.base import BaseCommand
from django.utils import timezone

from library.models import (Category, Author, Publisher, Book, Member, Borrow, Review,
                            Reservation, Announcement, LibraryEvent, BookRequest)


class Command(BaseCommand):
    help = "Create sample categories, authors, books, members, borrows and reviews"

    def handle(self, *args, **options):
        if Book.objects.exists():
            self.stdout.write("Data already exists, skipping.")
            return

        programming = Category.objects.create(name="Programming")
        fiction = Category.objects.create(name="Fiction")
        science = Category.objects.create(name="Science")

        oreilly = Publisher.objects.create(name="O'Reilly", city="Sebastopol")
        penguin = Publisher.objects.create(name="Penguin", city="London")

        matthes = Author.objects.create(name="Eric Matthes", bio="Author of Python Crash Course.")
        ramalho = Author.objects.create(name="Luciano Ramalho", bio="Python expert and author.")
        orwell = Author.objects.create(name="George Orwell", bio="English novelist and essayist.")
        sagan = Author.objects.create(name="Carl Sagan", bio="Astronomer and science communicator.")

        # (title, author, category, publisher, isbn, price, year, copies)
        rows = [
            ("Python Crash Course", matthes, programming, oreilly, "9781593279288", 499, 2019, 3),
            ("Fluent Python", ramalho, programming, oreilly, "9781492056355", 899, 2022, 2),
            ("Effective Python", ramalho, programming, oreilly, "9780134034287", 749, 2019, 1),
            ("Python Workout", matthes, programming, oreilly, "9781617295508", 599, 2020, 2),
            ("1984", orwell, fiction, penguin, "9780451524935", 299, 1949, 4),
            ("Animal Farm", orwell, fiction, penguin, "9780451526342", 199, 1945, 3),
            ("Cosmos", sagan, science, penguin, "9780345539434", 450, 1980, 2),
            ("Pale Blue Dot", sagan, science, penguin, "9780345376596", 420, 1994, 1),
        ]
        books = [
            Book.objects.create(title=t, author=a, category=c, publisher=p, isbn=i,
                                price=pr, published_year=y, copies_available=n,
                                description=f"{t} - a sample book.")
            for t, a, c, p, i, pr, y, n in rows
        ]

        asha = Member.objects.create(name="Asha Patil", email="asha@example.com", phone="9000000001")
        ravi = Member.objects.create(name="Ravi Kulkarni", email="ravi@example.com", phone="9000000002")
        neha = Member.objects.create(name="Neha Joshi", email="neha@example.com")

        today = timezone.localdate()
        # An overdue borrow, a normal borrow, and an already-returned borrow
        Borrow.objects.create(book=books[0], member=asha,
                              borrowed_date=today - timedelta(days=20),
                              due_date=today - timedelta(days=6))
        Borrow.objects.create(book=books[4], member=ravi)
        Borrow.objects.create(book=books[6], member=neha,
                              borrowed_date=today - timedelta(days=10),
                              due_date=today + timedelta(days=4),
                              returned_date=today - timedelta(days=2))
        for b in (books[0], books[4]):      # two books are currently out
            b.copies_available -= 1
            b.save()

        Review.objects.create(book=books[0], member=asha, rating=5, comment="Great for beginners.")
        Review.objects.create(book=books[0], member=ravi, rating=4, comment="Clear examples.")
        Review.objects.create(book=books[4], member=neha, rating=5, comment="A classic.")

        # Hindi/Marathi titles show off the new "language" field
        Book.objects.filter(title__in=["Animal Farm"]).update(language="English")

        # --- new sections ---
        Reservation.objects.create(book=books[0], member=neha)   # waiting for a borrowed book
        Reservation.objects.create(book=books[4], member=asha)

        Announcement.objects.create(
            title="New arrivals this week",
            message="Eight new titles in Programming and Science are now on the shelves.")
        Announcement.objects.create(
            title="Holiday timings",
            message="The library closes at 2 PM on public holidays.")

        now = timezone.now()
        LibraryEvent.objects.create(
            title="Python Reading Club", location="Reading Hall",
            description="Monthly discussion of Python books and projects.",
            event_date=now + timedelta(days=5))
        LibraryEvent.objects.create(
            title="Author Talk: Space and Science", location="Main Auditorium",
            description="A talk on making science stories for everyone.",
            event_date=now + timedelta(days=12))
        LibraryEvent.objects.create(
            title="Book Fair", location="Courtyard",
            event_date=now - timedelta(days=20))

        BookRequest.objects.create(member=ravi, title="Designing Data-Intensive Applications",
                                   author_name="Martin Kleppmann",
                                   reason="Useful for backend interview preparation.")
        BookRequest.objects.create(member=neha, title="Sapiens", author_name="Yuval Noah Harari",
                                   status="approved")

        self.stdout.write(self.style.SUCCESS("Sample data created."))
