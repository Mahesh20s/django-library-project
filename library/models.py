import uuid
from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator, RegexValidator
from django.db import models
from django.urls import reverse
from django.utils import timezone
from datetime import timedelta


def default_due_date():
    """A borrowed book is due 14 days from today."""
    return timezone.localdate() + timedelta(days=14)


class Category(models.Model):
    name = models.CharField(max_length=100, unique=True)

    class Meta:
        verbose_name_plural = "categories"
        ordering = ["name"]

    def __str__(self):
        return self.name


class Author(models.Model):
    name = models.CharField(max_length=100)
    bio = models.TextField(blank=True)

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return self.name

    def get_absolute_url(self):
        return reverse("author_detail", args=[self.pk])


class Publisher(models.Model):
    name = models.CharField(max_length=100)
    city = models.CharField(max_length=100, blank=True)

    def __str__(self):
        return self.name


class Book(models.Model):
    title = models.CharField(max_length=200)
    # ForeignKey = "many books belong to one author"
    author = models.ForeignKey(Author, on_delete=models.CASCADE, related_name="books")
    category = models.ForeignKey(Category, on_delete=models.PROTECT, related_name="books")
    publisher = models.ForeignKey(Publisher, on_delete=models.SET_NULL, null=True, blank=True, related_name="books")
    isbn = models.CharField(max_length=20, unique=True)
    price = models.DecimalField(max_digits=7, decimal_places=2)
    published_year = models.PositiveIntegerField()
    copies_available = models.PositiveIntegerField(default=1)
    description = models.TextField(blank=True)
    language = models.CharField(max_length=30, default="English")
    created_at = models.DateTimeField(auto_now_add=True)

    COVER_COLORS = ["#1f3a5f", "#2e7d6b", "#7c3aed", "#c0392b", "#d97706", "#2563eb"]

    class Meta:
        ordering = ["title"]

    def __str__(self):
        return self.title

    def get_absolute_url(self):
        return reverse("book_detail", args=[self.pk])

    @property
    def cover_color(self):
        """A colour for the book's cover card (picked from its id)."""
        return self.COVER_COLORS[(self.pk or 0) % len(self.COVER_COLORS)]


class Member(models.Model):
    name = models.CharField(max_length=100)
    email = models.EmailField(unique=True)
    phone = models.CharField(max_length=15, blank=True)
    joined_date = models.DateField(auto_now_add=True)
    user = models.OneToOneField(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
                                verbose_name="login account")

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return self.name

    def get_absolute_url(self):
        return reverse("member_detail", args=[self.pk])


class Borrow(models.Model):
    book = models.ForeignKey(Book, on_delete=models.CASCADE, related_name="borrows")
    member = models.ForeignKey(Member, on_delete=models.CASCADE, related_name="borrows")
    borrowed_date = models.DateField(default=timezone.localdate)
    due_date = models.DateField(default=default_due_date)
    returned_date = models.DateField(null=True, blank=True)

    class Meta:
        ordering = ["-borrowed_date", "-id"]

    def __str__(self):
        return f"{self.book} -> {self.member}"

    @property
    def is_returned(self):
        return self.returned_date is not None

    @property
    def is_overdue(self):
        return not self.is_returned and timezone.localdate() > self.due_date


class Review(models.Model):
    RATING_CHOICES = [(i, f"{i} star{'s' if i > 1 else ''}") for i in range(1, 6)]

    book = models.ForeignKey(Book, on_delete=models.CASCADE, related_name="reviews")
    member = models.ForeignKey(Member, on_delete=models.CASCADE, related_name="reviews")
    rating = models.PositiveSmallIntegerField(choices=RATING_CHOICES)
    comment = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.book} - {self.rating}/5"


class Fine(models.Model):
    # OneToOne = each borrow has at most one fine
    borrow = models.OneToOneField(Borrow, on_delete=models.CASCADE, related_name="fine")
    amount = models.DecimalField(max_digits=7, decimal_places=2)
    paid = models.BooleanField(default=False)
    razorpay_order_id = models.CharField(max_length=60, blank=True, editable=False)
    razorpay_payment_id = models.CharField(max_length=60, blank=True, editable=False)

    def __str__(self):
        return f"Fine Rs.{self.amount} for {self.borrow}"


class Reservation(models.Model):
    """A member reserves a book (usually because no copies are available)."""
    STATUS_CHOICES = [("active", "Active"), ("fulfilled", "Fulfilled"), ("cancelled", "Cancelled")]

    book = models.ForeignKey(Book, on_delete=models.CASCADE, related_name="reservations")
    member = models.ForeignKey(Member, on_delete=models.CASCADE, related_name="reservations")
    status = models.CharField(max_length=10, choices=STATUS_CHOICES, default="active")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.member} reserved {self.book}"


class Announcement(models.Model):
    """A notice shown on the dashboard (holiday hours, new arrivals...)."""
    title = models.CharField(max_length=150)
    message = models.TextField()
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return self.title


class LibraryEvent(models.Model):
    """Reading clubs, workshops, author talks..."""
    title = models.CharField(max_length=150)
    description = models.TextField(blank=True)
    event_date = models.DateTimeField()
    location = models.CharField(max_length=150, blank=True)

    class Meta:
        ordering = ["event_date"]

    def __str__(self):
        return self.title

    @property
    def is_upcoming(self):
        return self.event_date >= timezone.now()


class BookRequest(models.Model):
    """A member asks the library to buy a book it does not have."""
    STATUS_CHOICES = [("pending", "Pending"), ("approved", "Approved"),
                      ("purchased", "Purchased"), ("rejected", "Rejected")]

    member = models.ForeignKey(Member, on_delete=models.CASCADE, related_name="book_requests")
    title = models.CharField(max_length=200)
    author_name = models.CharField(max_length=100, blank=True)
    reason = models.TextField(blank=True)
    status = models.CharField(max_length=10, choices=STATUS_CHOICES, default="pending")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return self.title


# ---------------------------------------------------------------- Editable page text (one model per page)
class PageText(models.Model):
    """Shared behaviour only; abstract, so it has no table of its own."""
    class Meta:
        abstract = True

    def __str__(self):
        return self.heading


class DashboardPage(PageText):
    heading = models.CharField(max_length=100, default="Dashboard")
    description = models.TextField(blank=True, default="A quick look at what is happening in the library today.")


class BookPage(PageText):
    heading = models.CharField(max_length=100, default="Books")
    description = models.TextField(blank=True, default="")


class AuthorPage(PageText):
    heading = models.CharField(max_length=100, default="Authors")
    description = models.TextField(blank=True, default="The writers behind your collection.")


class CategoryPage(PageText):
    heading = models.CharField(max_length=100, default="Categories")
    description = models.TextField(blank=True, default="Browse the collection by subject.")


class PublisherPage(PageText):
    heading = models.CharField(max_length=100, default="Publishers")
    description = models.TextField(blank=True, default="Who publishes the books in the collection.")


class AnnouncementPage(PageText):
    heading = models.CharField(max_length=100, default="Announcements")
    description = models.TextField(blank=True, default="Notices from the library.")


class MemberPage(PageText):
    heading = models.CharField(max_length=100, default="Members")
    description = models.TextField(blank=True, default="People registered with the library.")


class BorrowPage(PageText):
    heading = models.CharField(max_length=100, default="Borrowing")
    description = models.TextField(blank=True, default="Every book issued, and where it stands.")


class IssueBookPage(PageText):
    heading = models.CharField(max_length=100, default="Issue a book")
    description = models.TextField(blank=True, default="Lend a book to a member. The default loan period is 14 days.")


class ReservationPage(PageText):
    heading = models.CharField(max_length=100, default="Reservations")
    description = models.TextField(blank=True, default="Members waiting for a book. Reserve from any book page.")


class FinePage(PageText):
    heading = models.CharField(max_length=100, default="Fines")
    description = models.TextField(blank=True, default="Late fees are created automatically when a book is returned after its due date (Rs.5 per day).")


class EventPage(PageText):
    heading = models.CharField(max_length=100, default="Events")
    description = models.TextField(blank=True, default="Reading clubs, workshops and author talks.")


class BookRequestPage(PageText):
    heading = models.CharField(max_length=100, default="Book requests")
    description = models.TextField(blank=True, default="Books members would like the library to buy. Staff can approve or reject them with Edit.")


class LoginPage(PageText):
    heading = models.CharField(max_length=100, default="Staff login")
    description = models.TextField(blank=True, default="Anyone can browse the library. Only staff can add, edit or delete records.")


class SiteText(models.Model):
    """Every other piece of text on the website: menu, buttons, labels, messages."""
    page = models.CharField(max_length=50)
    original = models.CharField(max_length=300)
    text = models.CharField("new text", max_length=300, blank=True)

    class Meta:
        unique_together = ("page", "original")
        ordering = ["page", "original"]

    def __str__(self):
        return f"{self.page}: {self.original}"


class ContactMessage(models.Model):
    name = models.CharField("full name", max_length=100)
    email = models.EmailField()
    mobile = models.CharField("mobile number", max_length=15)
    message = models.TextField(max_length=2000)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.name} ({self.email})"


class ContactPage(PageText):
    heading = models.CharField(max_length=100, default="Contact My Library")
    description = models.TextField(blank=True, default="Have questions or need support? Send us a message.")
    address = models.TextField(default="Plot No 34, 5th Floor, Silicon Valley, Image Garden Lane, Madhapur, Hyderabad 500081")
    map_search = models.CharField("place shown on the map", max_length=200, default="Madhapur, Hyderabad 500081")


class BuyPage(PageText):
    heading = models.CharField(max_length=100, default="Buy this book")
    description = models.TextField(blank=True, default="Enter your delivery address.")
    delivery_charge = models.DecimalField("delivery charge (Rs.)", max_digits=7, decimal_places=2,
                                          default=50, validators=[MinValueValidator(0)])


class BookOrder(models.Model):
    token = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    book = models.ForeignKey(Book, on_delete=models.PROTECT, related_name="orders")
    quantity = models.PositiveSmallIntegerField(default=1, validators=[MinValueValidator(1), MaxValueValidator(10)])
    name = models.CharField("full name", max_length=100)
    email = models.EmailField()
    phone = models.CharField(max_length=10, validators=[RegexValidator(r"^[6-9]\d{9}$", "Enter a 10-digit mobile number.")])
    address = models.CharField(max_length=250)
    city = models.CharField(max_length=60)
    state = models.CharField(max_length=60)
    pincode = models.CharField(max_length=6, validators=[RegexValidator(r"^\d{6}$", "Enter a 6-digit pincode.")])
    book_price = models.DecimalField(max_digits=8, decimal_places=2, editable=False)
    delivery_charge = models.DecimalField(max_digits=7, decimal_places=2, editable=False)
    paid = models.BooleanField(default=False, editable=False)
    razorpay_order_id = models.CharField(max_length=60, blank=True, editable=False)
    razorpay_payment_id = models.CharField(max_length=60, blank=True, editable=False)
    shiprocket_order_id = models.CharField(max_length=60, blank=True, editable=False)
    created_at = models.DateTimeField(auto_now_add=True)

    @property
    def amount(self):
        return self.book_price * self.quantity + self.delivery_charge

    def __str__(self):
        return f"Order {self.pk}: {self.book} x {self.quantity}"
