"""
Automated tests. Run them with:  python manage.py test

Rule being tested: anyone can BROWSE, only logged-in STAFF can CHANGE data.
"""
from datetime import timedelta

from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from .models import (Announcement, Author, Book, BookRequest, Borrow, Category, Fine,
                     LibraryEvent, Member, Publisher, Reservation, Review)

User = get_user_model()


# A fast (insecure) password hasher keeps the tests quick. It is used ONLY while testing.
@override_settings(PASSWORD_HASHERS=["django.contrib.auth.hashers.MD5PasswordHasher"])
class BaseTestCase(TestCase):
    """Creates a small library plus a staff user and a normal (non-staff) user."""

    def setUp(self):
        self.author = Author.objects.create(name="Test Author")
        self.category = Category.objects.create(name="Test Cat")
        self.book = Book.objects.create(
            title="Test Book", author=self.author, category=self.category,
            isbn="111", price=100, published_year=2020, copies_available=2)
        self.member = Member.objects.create(name="Tester", email="t@example.com")
        self.staff = User.objects.create_user("staff", password="pw", is_staff=True)
        self.visitor = User.objects.create_user("visitor", password="pw")

    def login_staff(self):
        self.client.force_login(self.staff)

    def assertRedirectsToLogin(self, response):
        self.assertEqual(response.status_code, 302)
        self.assertTrue(response.url.startswith("/login/"), response.url)


# =========================================================== public pages
class PublicPagesTests(BaseTestCase):
    def test_visitors_can_browse_every_read_only_page(self):
        pages = [("home", []), ("book_list", []), ("book_detail", [self.book.pk]),
                 ("author_list", []), ("author_detail", [self.author.pk]),
                 ("category_list", []),
                 ("event_list", []), ("request_list", []), ("login", [])]
        for name, args in pages:
            response = self.client.get(reverse(name, args=args))
            self.assertEqual(response.status_code, 200, name)

    def test_book_list_shows_database_data_and_search(self):
        self.assertContains(self.client.get(reverse("book_list")), "Test Book")
        self.assertNotContains(self.client.get(reverse("book_list"), {"q": "zzz"}), "Test Book")

    def test_book_list_filters_and_sorting(self):
        Book.objects.create(title="Empty Shelf", author=self.author, category=self.category,
                            isbn="222", price=50, published_year=2021, copies_available=0)
        in_stock = self.client.get(reverse("book_list"), {"available": "1"})
        self.assertContains(in_stock, "Test Book")
        self.assertNotContains(in_stock, "Empty Shelf")
        cheap_first = self.client.get(reverse("book_list"), {"sort": "price_low"})
        titles = [b.title for b in cheap_first.context["page_obj"]]
        self.assertEqual(titles, ["Empty Shelf", "Test Book"])

    def test_dashboard_shows_announcements_and_events(self):
        Announcement.objects.create(title="Hello Readers", message="Welcome")
        LibraryEvent.objects.create(title="Quiz Night", event_date=timezone.now() + timedelta(days=2))
        page = self.client.get(reverse("home"))
        self.assertContains(page, "Hello Readers")
        self.assertContains(page, "Quiz Night")

    def test_tables_are_marked_for_the_mobile_card_layout(self):
        Borrow.objects.create(book=self.book, member=self.member)
        self.client.force_login(get_user_model().objects.create_user("s", password="pw", is_staff=True))
        page = self.client.get(reverse("borrow_list"))
        self.assertContains(page, 'class="responsive"')
        self.assertContains(page, 'data-label="Status"')

    def test_seed_command_creates_sample_data(self):
        Book.objects.all().delete()
        call_command("seed_data", verbosity=0)
        self.assertGreaterEqual(Book.objects.count(), 8)
        self.assertTrue(LibraryEvent.objects.exists())


# =========================================================== access control
class AccessControlTests(BaseTestCase):
    WRITE_PAGES = [("book_create", []), ("member_create", []), ("borrow_create", []),
                   ("event_create", []), ("request_create", [])]

    def edit_pages(self):
        event = LibraryEvent.objects.create(title="E", event_date=timezone.now() + timedelta(days=1))
        req = BookRequest.objects.create(member=self.member, title="R")
        return [("book_update", [self.book.pk]), ("book_delete", [self.book.pk]),
                ("member_update", [self.member.pk]), ("member_delete", [self.member.pk]),
                ("event_update", [event.pk]), ("event_delete", [event.pk]),
                ("request_update", [req.pk]), ("request_delete", [req.pk])]

    def test_visitors_are_sent_to_login_for_every_write_page(self):
        for name, args in self.WRITE_PAGES + self.edit_pages():
            self.assertRedirectsToLogin(self.client.get(reverse(name, args=args)))

    def test_visitors_cannot_post_changes(self):
        borrow = Borrow.objects.create(book=self.book, member=self.member)
        fine = Fine.objects.create(borrow=borrow, amount=10)
        reservation = Reservation.objects.create(book=self.book, member=self.member)
        self.assertRedirectsToLogin(self.client.post(reverse("return_book", args=[borrow.pk])))
        self.assertRedirectsToLogin(self.client.post(reverse("pay_fine", args=[fine.pk])))
        self.assertRedirectsToLogin(self.client.post(reverse("cancel_reservation", args=[reservation.pk])))
        self.assertRedirectsToLogin(self.client.post(reverse("reserve_book", args=[self.book.pk]),
                                                     {"member": self.member.pk}))
        self.assertRedirectsToLogin(self.client.post(reverse("book_detail", args=[self.book.pk]),
                                                     {"member": self.member.pk, "rating": 5, "comment": "x"}))
        # nothing changed
        borrow.refresh_from_db(); fine.refresh_from_db(); reservation.refresh_from_db()
        self.assertIsNone(borrow.returned_date)
        self.assertFalse(fine.paid)
        self.assertEqual(reservation.status, "active")
        self.assertEqual(Review.objects.count(), 0)

    def test_logged_in_non_staff_gets_403(self):
        self.client.force_login(self.visitor)
        response = self.client.get(reverse("book_create"))
        self.assertEqual(response.status_code, 403)
        self.assertEqual(self.client.post(reverse("book_delete", args=[self.book.pk])).status_code, 403)
        self.assertTrue(Book.objects.filter(pk=self.book.pk).exists())

    def test_staff_can_open_every_write_page(self):
        self.login_staff()
        for name, args in self.WRITE_PAGES + self.edit_pages():
            self.assertEqual(self.client.get(reverse(name, args=args)).status_code, 200, name)

    def test_buttons_are_hidden_from_visitors_and_shown_to_staff(self):
        self.assertNotContains(self.client.get(reverse("home")), "Issue a book")
        self.assertNotContains(self.client.get(reverse("book_detail", args=[self.book.pk])), "Delete")
        self.assertContains(self.client.get(reverse("home")), "Staff login")
        self.login_staff()
        self.assertContains(self.client.get(reverse("home")), "Issue a book")
        self.assertContains(self.client.get(reverse("book_detail", args=[self.book.pk])), "Delete")
        self.assertContains(self.client.get(reverse("home")), "Log out")

    def test_login_and_logout(self):
        response = self.client.post(reverse("login"), {"username": "staff", "password": "pw"})
        self.assertRedirects(response, "/", fetch_redirect_response=False)
        self.assertEqual(self.client.get(reverse("book_create")).status_code, 200)
        self.client.post(reverse("logout"))
        self.assertRedirectsToLogin(self.client.get(reverse("book_create")))

    def test_wrong_password_is_rejected(self):
        response = self.client.post(reverse("login"), {"username": "staff", "password": "nope"})
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Please enter a correct")

    def test_login_sends_you_back_to_the_page_you_wanted(self):
        response = self.client.post(reverse("login") + "?next=/books/add/",
                                    {"username": "staff", "password": "pw", "next": "/books/add/"})
        self.assertRedirects(response, "/books/add/", fetch_redirect_response=False)


# =========================================================== staff workflows
class StaffWorkflowTests(BaseTestCase):
    def setUp(self):
        super().setUp()
        self.login_staff()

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

    def test_cannot_borrow_a_book_with_no_copies(self):
        self.book.copies_available = 0
        self.book.save()
        response = self.client.post(reverse("borrow_create"), {
            "book": self.book.pk, "member": self.member.pk,
            "due_date": (timezone.localdate() + timedelta(days=14)).isoformat()})
        self.assertEqual(response.status_code, 200)       # form shown again with an error
        self.assertContains(response, "No copies")
        self.assertEqual(Borrow.objects.count(), 0)

    def test_reserve_and_cancel(self):
        self.client.post(reverse("reserve_book", args=[self.book.pk]), {"member": self.member.pk})
        reservation = Reservation.objects.get()
        self.assertEqual(reservation.status, "active")
        self.client.post(reverse("reserve_book", args=[self.book.pk]), {"member": self.member.pk})
        self.assertEqual(Reservation.objects.count(), 1)   # no duplicate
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

    def test_add_review(self):
        self.client.post(reverse("book_detail", args=[self.book.pk]),
                         {"member": self.member.pk, "rating": 5, "comment": "Great"})
        self.assertEqual(Review.objects.get().rating, 5)

    def test_create_event_and_book_request(self):
        self.client.post(reverse("event_create"), {
            "title": "Poetry Night", "description": "", "location": "Hall",
            "event_date": "2030-01-15T18:30"})
        self.assertTrue(LibraryEvent.objects.filter(title="Poetry Night").exists())
        self.client.post(reverse("request_create"), {
            "member": self.member.pk, "title": "Sapiens", "author_name": "Harari", "reason": ""})
        self.assertEqual(BookRequest.objects.get().status, "pending")

    def test_create_and_edit_and_delete_book(self):
        self.client.post(reverse("book_create"), {
            "title": "New Book", "author": self.author.pk, "category": self.category.pk,
            "isbn": "999", "price": "250.00", "published_year": 2024,
            "copies_available": 3, "language": "Hindi", "description": ""})
        book = Book.objects.get(title="New Book")
        self.assertEqual(book.language, "Hindi")
        self.client.post(reverse("book_update", args=[book.pk]), {
            "title": "New Book 2nd Ed", "author": self.author.pk, "category": self.category.pk,
            "isbn": "999", "price": "300.00", "published_year": 2025,
            "copies_available": 3, "language": "Hindi", "description": ""})
        book.refresh_from_db()
        self.assertEqual(book.title, "New Book 2nd Ed")
        self.client.post(reverse("book_delete", args=[book.pk]))
        self.assertFalse(Book.objects.filter(pk=book.pk).exists())

    def test_edit_and_delete_member(self):
        response = self.client.post(reverse("member_update", args=[self.member.pk]),
                                    {"name": "Tester Renamed", "email": "t@example.com", "phone": "123"})
        self.assertRedirects(response, reverse("member_detail", args=[self.member.pk]))
        self.member.refresh_from_db()
        self.assertEqual(self.member.name, "Tester Renamed")
        self.client.post(reverse("member_delete", args=[self.member.pk]))
        self.assertFalse(Member.objects.filter(pk=self.member.pk).exists())

    def test_edit_and_delete_event(self):
        event = LibraryEvent.objects.create(title="Old Title", event_date=timezone.now() + timedelta(days=3))
        self.client.post(reverse("event_update", args=[event.pk]), {
            "title": "New Title", "description": "", "location": "Hall",
            "event_date": "2031-05-01T10:00"})
        event.refresh_from_db()
        self.assertEqual(event.title, "New Title")
        self.client.post(reverse("event_delete", args=[event.pk]))
        self.assertFalse(LibraryEvent.objects.filter(pk=event.pk).exists())

    def test_staff_can_approve_and_delete_book_request(self):
        req = BookRequest.objects.create(member=self.member, title="Sapiens")
        self.client.post(reverse("request_update", args=[req.pk]), {
            "title": "Sapiens", "author_name": "Harari", "reason": "", "status": "approved"})
        req.refresh_from_db()
        self.assertEqual(req.status, "approved")
        self.client.post(reverse("request_delete", args=[req.pk]))
        self.assertFalse(BookRequest.objects.filter(pk=req.pk).exists())


# =========================================================== REST API
class ApiTests(BaseTestCase):
    def test_read_is_public(self):
        response = self.client.get("/api/books/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["results"][0]["title"], "Test Book")

    def test_every_endpoint_can_be_read(self):
        for name in ("categories", "authors", "publishers", "books",
                     "reviews", "announcements", "events", "book-requests"):
            self.assertEqual(self.client.get(f"/api/{name}/").status_code, 200, name)

    def test_visitors_cannot_write(self):
        self.assertEqual(self.client.post("/api/categories/", {"name": "X"}).status_code, 403)

    def test_logged_in_non_staff_cannot_write(self):
        self.client.force_login(self.visitor)
        self.assertEqual(self.client.post("/api/categories/", {"name": "X"}).status_code, 403)
        self.assertEqual(self.client.delete(f"/api/books/{self.book.pk}/").status_code, 403)
        self.assertTrue(Book.objects.filter(pk=self.book.pk).exists())

    def test_post_creates(self):
        self.login_staff()
        response = self.client.post("/api/categories/", {"name": "New Cat"})
        self.assertEqual(response.status_code, 201)
        self.assertTrue(Category.objects.filter(name="New Cat").exists())

    def test_patch_changes_only_the_fields_sent(self):
        self.login_staff()
        response = self.client.patch(f"/api/books/{self.book.pk}/", {"price": "550.00"},
                                     content_type="application/json")
        self.assertEqual(response.status_code, 200)
        self.book.refresh_from_db()
        self.assertEqual(float(self.book.price), 550.0)
        self.assertEqual(self.book.title, "Test Book")       # untouched

    def test_put_replaces_the_whole_record(self):
        self.login_staff()
        response = self.client.put(f"/api/categories/{self.category.pk}/", {"name": "Renamed"},
                                   content_type="application/json")
        self.assertEqual(response.status_code, 200)
        self.category.refresh_from_db()
        self.assertEqual(self.category.name, "Renamed")

    def test_put_with_missing_fields_is_rejected(self):
        self.login_staff()
        response = self.client.put(f"/api/books/{self.book.pk}/", {"title": "Only a title"},
                                   content_type="application/json")
        self.assertEqual(response.status_code, 400)

    def test_delete_removes_the_record(self):
        self.login_staff()
        self.assertEqual(self.client.delete(f"/api/books/{self.book.pk}/").status_code, 204)
        self.assertFalse(Book.objects.filter(pk=self.book.pk).exists())

    def test_missing_record_gives_404(self):
        self.assertEqual(self.client.get("/api/books/99999/").status_code, 404)

    def test_search_and_ordering(self):
        self.assertEqual(self.client.get("/api/books/", {"search": "zzz"}).json()["count"], 0)
        self.assertEqual(self.client.get("/api/books/", {"search": "Test"}).json()["count"], 1)
        Book.objects.create(title="Cheap", author=self.author, category=self.category,
                            isbn="333", price=10, published_year=2000)
        titles = [b["title"] for b in self.client.get("/api/books/", {"ordering": "-price"}).json()["results"]]
        self.assertEqual(titles, ["Test Book", "Cheap"])

    def test_book_reviews_action(self):
        Review.objects.create(book=self.book, member=self.member, rating=4, comment="ok")
        data = self.client.get(f"/api/books/{self.book.pk}/reviews/").json()
        self.assertEqual(len(data), 1)
        self.assertEqual(data[0]["rating"], 4)

    def test_borrow_through_api_reduces_stock(self):
        self.login_staff()
        response = self.client.post("/api/borrows/", {
            "book": self.book.pk, "member": self.member.pk,
            "due_date": (timezone.localdate() + timedelta(days=14)).isoformat()})
        self.assertEqual(response.status_code, 201)
        self.book.refresh_from_db()
        self.assertEqual(self.book.copies_available, 1)

    def test_borrow_with_no_copies_is_rejected(self):
        self.login_staff()
        self.book.copies_available = 0
        self.book.save()
        response = self.client.post("/api/borrows/", {
            "book": self.book.pk, "member": self.member.pk,
            "due_date": (timezone.localdate() + timedelta(days=14)).isoformat()})
        self.assertEqual(response.status_code, 400)

    def test_return_action_adds_fine_and_cannot_repeat(self):
        self.login_staff()
        borrow = Borrow.objects.create(book=self.book, member=self.member,
                                       due_date=timezone.localdate() - timedelta(days=3))
        response = self.client.post(f"/api/borrows/{borrow.pk}/return/")
        self.assertEqual(response.status_code, 200)
        self.assertIsNotNone(response.json()["returned_date"])
        self.assertEqual(Fine.objects.get().amount, 15)
        self.assertEqual(self.client.post(f"/api/borrows/{borrow.pk}/return/").status_code, 400)


class PublisherAnnouncementPageTests(TestCase):
    def setUp(self):
        self.staff = get_user_model().objects.create_user("boss", password="pw", is_staff=True)

    def test_staff_can_add_edit_delete(self):
        self.client.force_login(self.staff)
        for model, name, data in [
                (Publisher, "publisher", {"name": "Penguin", "city": "Pune"}),
                (Announcement, "announcement", {"title": "Hi", "message": "Open", "is_active": "on"})]:
            self.client.post(reverse(f"{name}_create"), data)
            item = model.objects.get()
            key = "name" if model is Publisher else "title"
            self.client.post(reverse(f"{name}_update", args=[item.pk]), {**data, key: "Changed"})
            item.refresh_from_db()
            self.assertEqual(str(item), "Changed")
            self.client.post(reverse(f"{name}_delete", args=[item.pk]))
            self.assertFalse(model.objects.exists())

    def test_visitors_can_read_but_not_change(self):
        Announcement.objects.create(title="Secret draft", message="x", is_active=False)
        response = self.client.get(reverse("announcement_list"))
        self.assertNotContains(response, "Secret draft")
        self.assertEqual(self.client.get(reverse("publisher_list")).status_code, 200)
        for name in ["publisher_create", "announcement_create"]:
            self.assertEqual(self.client.get(reverse(name)).status_code, 302)



class ContactAndPaymentTests(TestCase):
    def test_contact_form_saves_message(self):
        from library.models import ContactMessage
        self.client.post("/contact/", {"name": "Asha", "email": "a@example.com",
                                       "mobile": "9000000000", "message": "Hello"})
        self.assertEqual(ContactMessage.objects.count(), 1)
        self.assertContains(self.client.get("/contact/"), "output=embed")

    def test_fake_fine_payment(self):
        from django.core.management import call_command
        from library.models import Borrow, Fine
        call_command("seed_data", verbosity=0)
        fine, _ = Fine.objects.get_or_create(borrow=Borrow.objects.first(), defaults={"amount": 10})
        Fine.objects.filter(pk=fine.pk).update(paid=False)
        url = f"/fines/{fine.pk}/verify/"
        self.client.post(url, {"method": "upi"})                 # not logged in
        fine.refresh_from_db()
        self.assertFalse(fine.paid)
        self.client.force_login(get_user_model().objects.create_user("s", password="pw", is_staff=True))
        self.assertContains(self.client.get(f"/fines/{fine.pk}/checkout/"), "Demo payment")
        self.client.post(url, {"method": "cash"})
        fine.refresh_from_db()
        self.assertFalse(fine.paid)
        self.client.post(url, {"method": "upi"})
        fine.refresh_from_db()
        self.assertTrue(fine.paid)


class BuyBookTests(TestCase):
    def test_order_total_and_stock(self):
        from django.core.management import call_command
        from library.models import Book, BookOrder
        call_command("seed_data", verbosity=0)
        book = Book.objects.filter(copies_available__gt=1).first()
        data = {"quantity": 2, "name": "Asha Patil", "email": "a@example.com", "phone": "9000000000",
                "address": "1 Main Road", "city": "Pune", "state": "Maharashtra", "pincode": "411001"}
        self.client.post(f"/books/{book.pk}/buy/", data)
        order = BookOrder.objects.get()
        self.assertEqual(order.amount, book.price * 2 + 50)
        self.assertContains(self.client.get(f"/orders/{order.token}/"), "Net banking")
        for _ in range(2):
            self.client.post(f"/orders/{order.token}/verify/", {"method": "card"})
        stock = book.copies_available
        book.refresh_from_db()
        self.assertEqual(book.copies_available, stock - 2)


class DeliveryAndStockTests(TestCase):
    def test_pincode_check(self):
        self.assertTrue(self.client.get("/delivery-check/?pin=411001").json()["ok"])
        self.assertFalse(self.client.get("/delivery-check/?pin=12").json()["ok"])

    def test_sold_out_order_is_not_marked_paid(self):
        from django.core import mail
        from django.core.management import call_command
        from library.models import Book, BookOrder
        call_command("seed_data", verbosity=0)
        book = Book.objects.filter(copies_available__gt=0).first()
        order = BookOrder.objects.create(book=book, name="Asha", email="a@example.com", phone="9000000000",
                                         address="1 Road", city="Pune", state="MH", pincode="411001",
                                         book_price=book.price, delivery_charge=50)
        Book.objects.filter(pk=book.pk).update(copies_available=0)
        self.client.post(f"/orders/{order.token}/verify/", {"method": "upi"})
        order.refresh_from_db()
        self.assertFalse(order.paid)
        self.assertEqual(len(mail.outbox), 0)
        Book.objects.filter(pk=book.pk).update(copies_available=1)
        self.client.post(f"/orders/{order.token}/verify/", {"method": "upi"})
        order.refresh_from_db()
        self.assertTrue(order.paid)
        self.assertEqual(len(mail.outbox), 1)


class MemberAccountTests(TestCase):
    def test_personal_pages_are_private(self):
        from library.models import Member
        user = get_user_model().objects.create_user("asha", password="pw")
        Member.objects.create(name="Asha Patil", email="asha@example.com", user=user)
        for url in ["/members/", "/borrows/", "/fines/", "/api/members/"]:
            self.assertNotEqual(self.client.get(url).status_code, 200, url)
        self.client.force_login(user)
        self.assertContains(self.client.get("/my/"), "Asha Patil")
        self.assertEqual(self.client.get("/members/").status_code, 403)
        self.assertEqual(self.client.get("/reports/").status_code, 403)
        self.client.logout()
        self.assertNotContains(self.client.get("/"), "?status=overdue")


class TemplateTextTests(TestCase):
    def test_every_template_reads_its_own_text_model(self):
        from library.context_processors import TEXT_MODELS
        from library.models import BaseText, HomeText, BookListText
        for model in (BaseText, HomeText, BookListText):
            self.assertIn(model, TEXT_MODELS.values())
        HomeText.objects.update(heading="Welcome desk")
        BookListText.objects.update(add_button="New book", empty_title="Nothing here")
        self.assertContains(self.client.get("/"), "Welcome desk")
        self.assertContains(self.client.get("/books/"), "Nothing here")

    def test_no_typed_text_tags_left(self):
        from pathlib import Path
        for path in Path(__file__).parent.joinpath("templates/library").glob("*.html"):
            self.assertNotIn("{% t ", path.read_text(encoding="utf-8"), path.name)


class ScanTests(TestCase):
    def test_issue_then_return_by_isbn(self):
        from library.models import Book, Borrow, Member
        from django.core.management import call_command
        call_command("seed_data", verbosity=0)
        self.client.force_login(get_user_model().objects.create_user("s", password="pw", is_staff=True))
        book, member = Book.objects.filter(copies_available__gt=0).first(), Member.objects.first()
        Borrow.objects.filter(book=book, member=member).delete()
        data = {"isbn": book.isbn, "member": member.pk}
        for action, change in [("issue", -1), ("return", 0)]:
            self.client.post("/scan/", {**data, "action": action})
            self.assertEqual(Book.objects.get(pk=book.pk).copies_available, book.copies_available + change)


class NoSiteTextTests(TestCase):
    def test_labels_and_messages_come_from_template_models(self):
        from library.models import BaseText, ContactText
        ContactText.objects.update(label_name="Your name")
        BaseText.objects.update(msg_thank_you_your_message_has_been_sent="Got it!")
        self.assertContains(self.client.get("/contact/"), "Your name")
        data = {"name": "A", "email": "a@example.com", "mobile": "9000000000", "message": "Hi"}
        self.assertContains(self.client.post("/contact/", data, follow=True), "Got it!")
