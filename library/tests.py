from datetime import timedelta
from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from .models import (Announcement, Author, Book, BookRequest, Borrow, Category, Fine,
                     LibraryEvent, Member, Reservation)


class LibraryTests(TestCase):
    def setUp(self):
        self.author = Author.objects.create(name="Test Author")
        self.category = Category.objects.create(name="Test Cat")
        self.book = Book.objects.create(
            title="Test Book", author=self.author, category=self.category,
            isbn="111", price=100, published_year=2020, copies_available=2)
        self.member = Member.objects.create(name="Tester", email="t@example.com")

    # ---- website pages
    def test_pages_load(self):
        for name, args in [("home", []), ("book_list", []), ("book_detail", [self.book.pk]),
                           ("author_list", []), ("author_detail", [self.author.pk]),
                           ("category_list", []), ("member_list", []),
                           ("borrow_list", []), ("borrow_create", []), ("book_create", []),
                           ("member_detail", [self.member.pk]), ("reservation_list", []),
                           ("fine_list", []), ("event_list", []), ("event_create", []),
                           ("request_list", []), ("request_create", []),
                           ("member_create", [])]:
            response = self.client.get(reverse(name, args=args))
            self.assertEqual(response.status_code, 200, name)

    def test_book_list_shows_database_data_and_search(self):
        self.assertContains(self.client.get(reverse("book_list")), "Test Book")
        self.assertNotContains(self.client.get(reverse("book_list"), {"q": "zzz"}), "Test Book")

    def test_borrow_and_return_with_fine(self):
        self.client.post(reverse("borrow_create"), {
            "book": self.book.pk, "member": self.member.pk,
            "due_date": (timezone.localdate() - timedelta(days=3)).isoformat()})
        self.book.refresh_from_db()
        self.assertEqual(self.book.copies_available, 1)

        borrow = Borrow.objects.get()
        self.client.post(reverse("return_book", args=[borrow.pk]))
        self.book.refresh_from_db()
        self.assertEqual(self.book.copies_available, 2)
        self.assertEqual(Fine.objects.get().amount, 15)  # 3 days x Rs.5

    # ---- REST API
    def test_api_read_is_public(self):
        response = self.client.get("/api/books/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["results"][0]["title"], "Test Book")

    def test_api_write_needs_login(self):
        payload = {"name": "New Cat"}
        self.assertEqual(self.client.post("/api/categories/", payload).status_code, 403)
        user = get_user_model().objects.create_user("u", password="p")
        self.client.force_login(user)
        self.assertEqual(self.client.post("/api/categories/", payload).status_code, 201)

    def test_api_search_and_return_action(self):
        self.assertEqual(self.client.get("/api/books/", {"search": "zzz"}).json()["count"], 0)
        user = get_user_model().objects.create_user("u2", password="p")
        self.client.force_login(user)
        borrow = Borrow.objects.create(book=self.book, member=self.member)
        response = self.client.post(f"/api/borrows/{borrow.pk}/return/")
        self.assertEqual(response.status_code, 200)
        self.assertIsNotNone(response.json()["returned_date"])

    # ---- new features
    def test_reserve_and_cancel(self):
        self.client.post(reverse("reserve_book", args=[self.book.pk]), {"member": self.member.pk})
        reservation = Reservation.objects.get()
        self.assertEqual(reservation.status, "active")
        # reserving twice does not create a duplicate
        self.client.post(reverse("reserve_book", args=[self.book.pk]), {"member": self.member.pk})
        self.assertEqual(Reservation.objects.count(), 1)
        self.client.post(reverse("cancel_reservation", args=[reservation.pk]))
        reservation.refresh_from_db()
        self.assertEqual(reservation.status, "cancelled")

    def test_borrow_fulfils_reservation(self):
        Reservation.objects.create(book=self.book, member=self.member)
        self.client.post(reverse("borrow_create"), {
            "book": self.book.pk, "member": self.member.pk,
            "due_date": (timezone.localdate() + timedelta(days=14)).isoformat()})
        self.assertEqual(Reservation.objects.get().status, "fulfilled")

    def test_pay_fine(self):
        borrow = Borrow.objects.create(book=self.book, member=self.member)
        fine = Fine.objects.create(borrow=borrow, amount=20)
        self.client.post(reverse("pay_fine", args=[fine.pk]))
        fine.refresh_from_db()
        self.assertTrue(fine.paid)

    def test_dashboard_shows_announcements_and_events(self):
        Announcement.objects.create(title="Hello Readers", message="Welcome")
        LibraryEvent.objects.create(title="Quiz Night", event_date=timezone.now() + timedelta(days=2))
        page = self.client.get(reverse("home"))
        self.assertContains(page, "Hello Readers")
        self.assertContains(page, "Quiz Night")

    def test_create_event_and_book_request(self):
        self.client.post(reverse("event_create"), {
            "title": "Poetry Night", "description": "", "location": "Hall",
            "event_date": "2030-01-15T18:30"})
        self.assertTrue(LibraryEvent.objects.filter(title="Poetry Night").exists())
        self.client.post(reverse("request_create"), {
            "member": self.member.pk, "title": "Sapiens", "author_name": "Harari", "reason": ""})
        self.assertEqual(BookRequest.objects.get().status, "pending")

    def test_new_api_endpoints(self):
        for name in ("reservations", "announcements", "events", "book-requests"):
            self.assertEqual(self.client.get(f"/api/{name}/").status_code, 200, name)
