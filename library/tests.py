from datetime import timedelta
from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from .models import Author, Book, Borrow, Category, Fine, Member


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
                           ("borrow_list", []), ("borrow_create", []), ("book_create", [])]:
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
