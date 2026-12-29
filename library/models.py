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


class ContactMessage(models.Model):
    name = models.CharField("full name", max_length=100)
    email = models.EmailField()
    mobile = models.CharField("mobile number", max_length=15)
    message = models.TextField(max_length=2000)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.name} ({self.email})"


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
    status = models.CharField(max_length=10, default="placed", choices=[
        ("placed", "Order placed"), ("packed", "Packed"), ("shipped", "Shipped"), ("delivered", "Delivered")])
    shiprocket_order_id = models.CharField(max_length=60, blank=True, editable=False)
    created_at = models.DateTimeField(auto_now_add=True)

    @property
    def amount(self):
        return self.book_price * self.quantity + self.delivery_charge

    def __str__(self):
        return f"Order {self.pk}: {self.book} x {self.quantity}"


class BookListText(models.Model):
    """Every word shown on the Books page. Books themselves are in the Book model."""
    page_title = models.CharField(max_length=100, default="Books")
    heading = models.CharField(max_length=100, default="Books")
    subheading = models.CharField(max_length=100, default="", blank=True)
    book_word = models.CharField(max_length=100, default="book")
    found_word = models.CharField(max_length=100, default="found")
    add_button = models.CharField(max_length=100, default="Add book")
    search_placeholder = models.CharField(max_length=100, default="Search by title or author")
    all_categories = models.CharField(max_length=100, default="All categories")
    sort_title = models.CharField(max_length=100, default="Sort: Title A-Z")
    sort_newest = models.CharField(max_length=100, default="Sort: Newest added")
    sort_price_low = models.CharField(max_length=100, default="Sort: Price low to high")
    sort_price_high = models.CharField(max_length=100, default="Sort: Price high to low")
    sort_year = models.CharField(max_length=100, default="Sort: Publication year")
    in_stock_only = models.CharField(max_length=100, default="In stock only")
    apply_button = models.CharField(max_length=100, default="Apply")
    reset_button = models.CharField(max_length=100, default="Reset")
    currency = models.CharField(max_length=100, default="Rs.")
    in_stock = models.CharField(max_length=100, default="in stock")
    out_of_stock = models.CharField(max_length=100, default="Out of stock")
    empty_title = models.CharField(max_length=100, default="No books match your search")
    empty_message = models.CharField(max_length=100, default="Try a different word or clear the filters.")
    previous_button = models.CharField(max_length=100, default="← Previous")
    page_word = models.CharField(max_length=100, default="Page")
    of_word = models.CharField(max_length=100, default="of")
    next_button = models.CharField(max_length=100, default="Next →")

    class Meta:
        verbose_name = verbose_name_plural = "Books page text"

    def __str__(self):
        return "Books page text"


class BookCardText(models.Model):
    """Every word in _book_card.html."""
    rs = models.CharField(max_length=200, blank=True, default='Rs.')
    in_stock = models.CharField(max_length=200, blank=True, default='in stock')
    out_of_stock = models.CharField(max_length=200, blank=True, default='Out of stock')

    class Meta:
        verbose_name = verbose_name_plural = "Book card page text"

    def __str__(self):
        return "Book card page text"


class PaginationText(models.Model):
    """Every word in _pagination.html."""
    previous = models.CharField(max_length=200, blank=True, default='← Previous')
    page = models.CharField(max_length=200, blank=True, default='Page')
    of = models.CharField(max_length=200, blank=True, default='of')
    next = models.CharField(max_length=200, blank=True, default='Next →')

    class Meta:
        verbose_name = verbose_name_plural = "Pagination page text"

    def __str__(self):
        return "Pagination page text"


class AnnouncementListText(models.Model):
    """Every word in announcement_list.html."""
    heading = models.CharField(max_length=200, blank=True, default='Announcements')
    description = models.TextField(blank=True, default='Notices from the library.')
    add_announcement = models.CharField(max_length=200, blank=True, default='Add announcement')
    hidden = models.CharField(max_length=200, blank=True, default='(hidden)')
    edit = models.CharField(max_length=200, blank=True, default='Edit')
    delete_text = models.CharField(max_length=200, blank=True, default='Delete')
    no_announcements_yet = models.CharField(max_length=200, blank=True, default='No announcements yet.')

    class Meta:
        verbose_name = verbose_name_plural = "Announcement list page text"

    def __str__(self):
        return "Announcement list page text"


class AuthorDetailText(models.Model):
    """Every word in author_detail.html."""
    authors = models.CharField(max_length=200, blank=True, default='Authors')
    books_by = models.CharField(max_length=200, blank=True, default='Books by')
    no_books_by_this_author = models.CharField(max_length=200, blank=True, default='No books by this author yet.')
    no_bio_has_been_added = models.CharField(max_length=200, blank=True, default='No bio has been added yet.')

    class Meta:
        verbose_name = verbose_name_plural = "Author detail page text"

    def __str__(self):
        return "Author detail page text"


class AuthorListText(models.Model):
    """Every word in author_list.html."""
    heading = models.CharField(max_length=200, blank=True, default='Authors')
    description = models.TextField(blank=True, default='The writers behind your collection.')
    search_authors_by_name = models.CharField(max_length=200, blank=True, default='Search authors by name')
    search = models.CharField(max_length=200, blank=True, default='Search')
    reset = models.CharField(max_length=200, blank=True, default='Reset')
    book = models.CharField(max_length=200, blank=True, default='book')
    no_authors_found = models.CharField(max_length=200, blank=True, default='No authors found')
    previous = models.CharField(max_length=200, blank=True, default='← Previous')
    page = models.CharField(max_length=200, blank=True, default='Page')
    of = models.CharField(max_length=200, blank=True, default='of')
    next = models.CharField(max_length=200, blank=True, default='Next →')
    no_bio_yet = models.CharField(max_length=200, blank=True, default='No bio yet.')

    class Meta:
        verbose_name = verbose_name_plural = "Author list page text"

    def __str__(self):
        return "Author list page text"


class BaseText(models.Model):
    scan_books = models.CharField(max_length=200, blank=True, default="Scan books")
    """Every word in base.html."""
    dashboard = models.CharField(max_length=200, blank=True, default='Dashboard')
    my_library = models.CharField(max_length=200, blank=True, default='| My Library')
    my_library_2 = models.CharField(max_length=200, blank=True, default='My Library')
    management_system = models.CharField(max_length=200, blank=True, default='Management System')
    menu = models.CharField(max_length=200, blank=True, default='Menu')
    overview = models.CharField(max_length=200, blank=True, default='Overview')
    catalog = models.CharField(max_length=200, blank=True, default='Catalog')
    books = models.CharField(max_length=200, blank=True, default='Books')
    authors = models.CharField(max_length=200, blank=True, default='Authors')
    categories = models.CharField(max_length=200, blank=True, default='Categories')
    publishers = models.CharField(max_length=200, blank=True, default='Publishers')
    circulation = models.CharField(max_length=200, blank=True, default='Circulation')
    borrowing = models.CharField(max_length=200, blank=True, default='Borrowing')
    reservations = models.CharField(max_length=200, blank=True, default='Reservations')
    fines = models.CharField(max_length=200, blank=True, default='Fines')
    community = models.CharField(max_length=200, blank=True, default='Community')
    members = models.CharField(max_length=200, blank=True, default='Members')
    events = models.CharField(max_length=200, blank=True, default='Events')
    book_requests = models.CharField(max_length=200, blank=True, default='Book requests')
    contact = models.CharField(max_length=200, blank=True, default='Contact')
    announcements = models.CharField(max_length=200, blank=True, default='Announcements')
    reports = models.CharField(max_length=200, blank=True, default='Reports')
    my_account = models.CharField(max_length=200, blank=True, default='My account')
    developer = models.CharField(max_length=200, blank=True, default='Developer')
    rest_api = models.CharField(max_length=200, blank=True, default='REST API')
    admin_panel = models.CharField(max_length=200, blank=True, default='Admin panel')
    search_books_or_authors = models.CharField(max_length=200, blank=True, default='Search books or authors...')
    search = models.CharField(max_length=200, blank=True, default='Search')
    staff = models.CharField(max_length=200, blank=True, default='· staff')
    log_out = models.CharField(max_length=200, blank=True, default='Log out')
    staff_login = models.CharField(max_length=200, blank=True, default='Staff login')
    my_library_built_with_django = models.CharField(max_length=200, blank=True, default='My Library · Built with Django & Django REST Framework')
    msg_thanks_your_review_was_added = models.CharField(max_length=250, blank=True, default='Thanks, your review was added.')
    msg_book_added_to_the_catalog = models.CharField(max_length=250, blank=True, default='Book added to the catalog.')
    msg_book_updated = models.CharField(max_length=250, blank=True, default='Book updated.')
    msg_member_added = models.CharField(max_length=250, blank=True, default='Member added.')
    msg_member_updated = models.CharField(max_length=250, blank=True, default='Member updated.')
    msg_member_deleted = models.CharField(max_length=250, blank=True, default='Member deleted.')
    msg_issued_to = models.CharField(max_length=250, blank=True, default='{book} issued to {member}.')
    msg_book_returned_on_time = models.CharField(max_length=250, blank=True, default='Book returned on time.')
    msg_member_s_are_waiting_for_this_book = models.CharField(max_length=250, blank=True, default='{waiting} member(s) are waiting for this book.')
    msg_has_already_reserved_this_book = models.CharField(max_length=250, blank=True, default='{member} has already reserved this book.')
    msg_reserved_for = models.CharField(max_length=250, blank=True, default='{book} reserved for {member}.')
    msg_please_choose_a_member_to_reserve_the_book_fo = models.CharField(max_length=250, blank=True, default='Please choose a member to reserve the book for.')
    msg_reservation_cancelled = models.CharField(max_length=250, blank=True, default='Reservation cancelled.')
    msg_fine_of_rs_marked_as_paid = models.CharField(max_length=250, blank=True, default='Fine of Rs.{amount} marked as paid.')
    msg_event_created = models.CharField(max_length=250, blank=True, default='Event created.')
    msg_event_updated = models.CharField(max_length=250, blank=True, default='Event updated.')
    msg_event_deleted = models.CharField(max_length=250, blank=True, default='Event deleted.')
    msg_request_submitted_the_librarian_will_review_i = models.CharField(max_length=250, blank=True, default='Request submitted. The librarian will review it.')
    msg_request_updated = models.CharField(max_length=250, blank=True, default='Request updated.')
    msg_request_deleted = models.CharField(max_length=250, blank=True, default='Request deleted.')
    msg_publisher_added = models.CharField(max_length=250, blank=True, default='Publisher added.')
    msg_publisher_updated = models.CharField(max_length=250, blank=True, default='Publisher updated.')
    msg_publisher_deleted = models.CharField(max_length=250, blank=True, default='Publisher deleted.')
    msg_announcement_added = models.CharField(max_length=250, blank=True, default='Announcement added.')
    msg_announcement_updated = models.CharField(max_length=250, blank=True, default='Announcement updated.')
    msg_announcement_deleted = models.CharField(max_length=250, blank=True, default='Announcement deleted.')
    msg_thank_you_your_message_has_been_sent = models.CharField(max_length=250, blank=True, default='Thank you, your message has been sent.')
    msg_online_payment_is_not_set_up_yet = models.CharField(max_length=250, blank=True, default='Online payment is not set up yet.')
    msg_could_not_reach_the_payment_service_please_tr = models.CharField(max_length=250, blank=True, default='Could not reach the payment service. Please try again.')
    msg_payment_received_thank_you = models.CharField(max_length=250, blank=True, default='Payment received. Thank you.')
    msg_payment_could_not_be_verified = models.CharField(max_length=250, blank=True, default='Payment could not be verified.')
    msg_only_in_stock = models.CharField(max_length=250, blank=True, default='Only {copies_available} in stock.')
    msg_could_not_reach_the_payment_service_refresh_t = models.CharField(max_length=250, blank=True, default='Could not reach the payment service. Refresh to try again.')
    msg_payment_received_your_order_is_placed = models.CharField(max_length=250, blank=True, default='Payment received. Your order is placed.')
    msg_book_or_member_not_found = models.CharField(max_length=250, blank=True, default='Book or member not found.')
    msg_this_member_does_not_have_this_book = models.CharField(max_length=250, blank=True, default='This member does not have this book.')
    msg_book_issued = models.CharField(max_length=250, blank=True, default='Book issued.')
    msg_no_copies_of_this_book_are_available = models.CharField(max_length=250, blank=True, default='No copies of this book are available.')
    msg_no_copies_of_this_book_are_available_right_no = models.CharField(max_length=250, blank=True, default='No copies of this book are available right now. You can reserve it instead.')
    msg_returned_day_s_late_fine_rs = models.CharField(max_length=250, blank=True, default='Returned {days} day(s) late. Fine: Rs.{amount}')
    msg_this_field_is_required = models.CharField(max_length=250, blank=True, default='This field is required.')
    msg_enter_a_valid_email_address = models.CharField(max_length=250, blank=True, default='Enter a valid email address.')
    msg_enter_a_10_digit_mobile_number = models.CharField(max_length=250, blank=True, default='Enter a 10-digit mobile number.')
    msg_enter_a_6_digit_pincode = models.CharField(max_length=250, blank=True, default='Enter a 6-digit pincode.')
    msg_please_enter_a_correct_username_and_password = models.CharField(max_length=250, blank=True, default='Please enter a correct username and password. Note that both fields may be case-sensitive.')

    class Meta:
        verbose_name = verbose_name_plural = "Base page text"

    def __str__(self):
        return "Base page text"


class BookConfirmDeleteText(models.Model):
    """Every word in book_confirm_delete.html."""
    delete_book = models.CharField(max_length=200, blank=True, default='Delete book')
    delete_text = models.CharField(max_length=200, blank=True, default='Delete')
    this_permanently_removes_the_book = models.CharField(max_length=200, blank=True, default='This permanently removes the book together with its reviews, borrow records and reservations. This cannot be undone.')
    yes_delete_it = models.CharField(max_length=200, blank=True, default='Yes, delete it')
    cancel = models.CharField(max_length=200, blank=True, default='Cancel')

    class Meta:
        verbose_name = verbose_name_plural = "Book confirm delete page text"

    def __str__(self):
        return "Book confirm delete page text"


class BookDetailText(models.Model):
    """Every word in book_detail.html."""
    buy_this_book_rs = models.CharField(max_length=200, blank=True, default='Buy this book (Rs.')
    books = models.CharField(max_length=200, blank=True, default='Books')
    by = models.CharField(max_length=200, blank=True, default='by')
    cop = models.CharField(max_length=200, blank=True, default='cop')
    available = models.CharField(max_length=200, blank=True, default='available')
    out_of_stock = models.CharField(max_length=200, blank=True, default='Out of stock')
    borrowed = models.CharField(max_length=200, blank=True, default='Borrowed')
    time = models.CharField(max_length=200, blank=True, default='time')
    price = models.CharField(max_length=200, blank=True, default='Price')
    rs = models.CharField(max_length=200, blank=True, default='Rs.')
    published = models.CharField(max_length=200, blank=True, default='Published')
    language = models.CharField(max_length=200, blank=True, default='Language')
    isbn = models.CharField(max_length=200, blank=True, default='ISBN')
    publisher = models.CharField(max_length=200, blank=True, default='Publisher')
    category = models.CharField(max_length=200, blank=True, default='Category')
    issue_this_book = models.CharField(max_length=200, blank=True, default='Issue this book')
    edit = models.CharField(max_length=200, blank=True, default='Edit')
    delete_text = models.CharField(max_length=200, blank=True, default='Delete')
    reviews = models.CharField(max_length=200, blank=True, default='Reviews (')
    no_reviews_yet_be_the = models.CharField(max_length=200, blank=True, default='No reviews yet. Be the first to review this book.')
    write_a_review = models.CharField(max_length=200, blank=True, default='Write a review')
    submit_review = models.CharField(max_length=200, blank=True, default='Submit review')
    reviews_are_added_by_library = models.CharField(max_length=200, blank=True, default='Reviews are added by library staff.')
    staff_login = models.CharField(max_length=200, blank=True, default='Staff login')
    reserve_this_book = models.CharField(max_length=200, blank=True, default='Reserve this book')
    reserve_a_copy_for_a = models.CharField(max_length=200, blank=True, default='Reserve a copy for a member, especially when it is out of stock.')
    reserve = models.CharField(max_length=200, blank=True, default='Reserve')
    staff_can_reserve_a_copy = models.CharField(max_length=200, blank=True, default='Staff can reserve a copy for a member here.')
    waiting_list = models.CharField(max_length=200, blank=True, default='Waiting list (')
    more_in = models.CharField(max_length=200, blank=True, default='More in')
    no_description_has_been_added = models.CharField(max_length=200, blank=True, default='No description has been added yet.')
    not_set = models.CharField(max_length=200, blank=True, default='Not set')
    no_comment = models.CharField(max_length=200, blank=True, default='(no comment)')
    label_member = models.CharField(max_length=250, blank=True, default='Member')
    empty_member = models.CharField(max_length=250, blank=True, default='- Select an option -')
    label_rating = models.CharField(max_length=250, blank=True, default='Rating')
    choice_rating_blank = models.CharField(max_length=250, blank=True, default='- Select an option -')
    choice_rating_1 = models.CharField(max_length=250, blank=True, default='1 star')
    choice_rating_2 = models.CharField(max_length=250, blank=True, default='2 stars')
    choice_rating_3 = models.CharField(max_length=250, blank=True, default='3 stars')
    choice_rating_4 = models.CharField(max_length=250, blank=True, default='4 stars')
    choice_rating_5 = models.CharField(max_length=250, blank=True, default='5 stars')
    label_comment = models.CharField(max_length=250, blank=True, default='Comment')

    class Meta:
        verbose_name = verbose_name_plural = "Book detail page text"

    def __str__(self):
        return "Book detail page text"


class BookFormText(models.Model):
    """Every word in book_form.html."""
    edit_book = models.CharField(max_length=200, blank=True, default='Edit book')
    add_book = models.CharField(max_length=200, blank=True, default='Add book')
    add_a_new_book = models.CharField(max_length=200, blank=True, default='Add a new book')
    update_the_details_of = models.CharField(max_length=200, blank=True, default='Update the details of')
    fill_in_the_details_to = models.CharField(max_length=200, blank=True, default='Fill in the details to add a book to the catalog.')
    save_book = models.CharField(max_length=200, blank=True, default='Save book')
    cancel = models.CharField(max_length=200, blank=True, default='Cancel')
    label_title = models.CharField(max_length=250, blank=True, default='Title')
    label_author = models.CharField(max_length=250, blank=True, default='Author')
    empty_author = models.CharField(max_length=250, blank=True, default='- Select an option -')
    label_category = models.CharField(max_length=250, blank=True, default='Category')
    empty_category = models.CharField(max_length=250, blank=True, default='- Select an option -')
    label_publisher = models.CharField(max_length=250, blank=True, default='Publisher')
    empty_publisher = models.CharField(max_length=250, blank=True, default='- Select an option -')
    label_isbn = models.CharField(max_length=250, blank=True, default='Isbn')
    label_price = models.CharField(max_length=250, blank=True, default='Price')
    label_published_year = models.CharField(max_length=250, blank=True, default='Published year')
    label_copies_available = models.CharField(max_length=250, blank=True, default='Copies available')
    label_language = models.CharField(max_length=250, blank=True, default='Language')
    label_description = models.CharField(max_length=250, blank=True, default='Description')

    class Meta:
        verbose_name = verbose_name_plural = "Book form page text"

    def __str__(self):
        return "Book form page text"


class BookrequestFormText(models.Model):
    """Every word in bookrequest_form.html."""
    edit_request = models.CharField(max_length=200, blank=True, default='Edit request')
    request_a_book = models.CharField(max_length=200, blank=True, default='Request a book')
    change_the_details_or_the = models.CharField(max_length=200, blank=True, default='Change the details or the status of this request.')
    can_t_find_a_book = models.CharField(max_length=200, blank=True, default="Can't find a book? Ask the library to add it.")
    submit_request = models.CharField(max_length=200, blank=True, default='Submit request')
    cancel = models.CharField(max_length=200, blank=True, default='Cancel')
    label_member = models.CharField(max_length=250, blank=True, default='Member')
    empty_member = models.CharField(max_length=250, blank=True, default='- Select an option -')
    label_title = models.CharField(max_length=250, blank=True, default='Title')
    label_author_name = models.CharField(max_length=250, blank=True, default='Author name')
    label_reason = models.CharField(max_length=250, blank=True, default='Reason')
    label_status = models.CharField(max_length=250, blank=True, default='Status')
    choice_status_pending = models.CharField(max_length=250, blank=True, default='Pending')
    choice_status_approved = models.CharField(max_length=250, blank=True, default='Approved')
    choice_status_purchased = models.CharField(max_length=250, blank=True, default='Purchased')
    choice_status_rejected = models.CharField(max_length=250, blank=True, default='Rejected')

    class Meta:
        verbose_name = verbose_name_plural = "Bookrequest form page text"

    def __str__(self):
        return "Bookrequest form page text"


class BookrequestListText(models.Model):
    """Every word in bookrequest_list.html."""
    heading = models.CharField(max_length=200, blank=True, default='Book requests')
    description = models.TextField(blank=True, default='Books members would like the library to buy. Staff can approve or reject them with Edit.')
    new_request = models.CharField(max_length=200, blank=True, default='New request')
    book = models.CharField(max_length=200, blank=True, default='Book')
    requested_by = models.CharField(max_length=200, blank=True, default='Requested by')
    reason = models.CharField(max_length=200, blank=True, default='Reason')
    date = models.CharField(max_length=200, blank=True, default='Date')
    status = models.CharField(max_length=200, blank=True, default='Status')
    edit = models.CharField(max_length=200, blank=True, default='Edit')
    delete_text = models.CharField(max_length=200, blank=True, default='Delete')
    no_requests_yet = models.CharField(max_length=200, blank=True, default='No requests yet.')
    status_pending = models.CharField(max_length=250, blank=True, default='Pending')
    status_approved = models.CharField(max_length=250, blank=True, default='Approved')
    status_purchased = models.CharField(max_length=250, blank=True, default='Purchased')
    status_rejected = models.CharField(max_length=250, blank=True, default='Rejected')

    class Meta:
        verbose_name = verbose_name_plural = "Bookrequest list page text"

    def __str__(self):
        return "Bookrequest list page text"


class BorrowFormText(models.Model):
    """Every word in borrow_form.html."""
    heading = models.CharField(max_length=200, blank=True, default='Issue a book')
    description = models.TextField(blank=True, default='Lend a book to a member. The default loan period is 14 days.')
    issue_book = models.CharField(max_length=200, blank=True, default='Issue book')
    cancel = models.CharField(max_length=200, blank=True, default='Cancel')
    label_book = models.CharField(max_length=250, blank=True, default='Book')
    empty_book = models.CharField(max_length=250, blank=True, default='- Select an option -')
    label_member = models.CharField(max_length=250, blank=True, default='Member')
    empty_member = models.CharField(max_length=250, blank=True, default='- Select an option -')
    label_due_date = models.CharField(max_length=250, blank=True, default='Due date')

    class Meta:
        verbose_name = verbose_name_plural = "Borrow form page text"

    def __str__(self):
        return "Borrow form page text"


class BorrowListText(models.Model):
    """Every word in borrow_list.html."""
    heading = models.CharField(max_length=200, blank=True, default='Borrowing')
    description = models.TextField(blank=True, default='Every book issued, and where it stands.')
    issue_a_book = models.CharField(max_length=200, blank=True, default='Issue a book')
    all = models.CharField(max_length=200, blank=True, default='All')
    currently_out = models.CharField(max_length=200, blank=True, default='Currently out')
    overdue = models.CharField(max_length=200, blank=True, default='Overdue')
    returned = models.CharField(max_length=200, blank=True, default='Returned')
    book = models.CharField(max_length=200, blank=True, default='Book')
    member = models.CharField(max_length=200, blank=True, default='Member')
    borrowed = models.CharField(max_length=200, blank=True, default='Borrowed')
    due = models.CharField(max_length=200, blank=True, default='Due')
    status = models.CharField(max_length=200, blank=True, default='Status')
    mark_returned = models.CharField(max_length=200, blank=True, default='Mark returned')
    no_borrow_records_here = models.CharField(max_length=200, blank=True, default='No borrow records here.')

    class Meta:
        verbose_name = verbose_name_plural = "Borrow list page text"

    def __str__(self):
        return "Borrow list page text"


class BuyText(models.Model):
    """Every word in buy.html."""
    heading = models.CharField(max_length=200, blank=True, default='Buy this book')
    description = models.TextField(blank=True, default='Enter your delivery address.')
    buy = models.CharField(max_length=200, blank=True, default='Buy')
    price_rs = models.CharField(max_length=200, blank=True, default='Price Rs.')
    each_plus_rs = models.CharField(max_length=200, blank=True, default='each, plus Rs.')
    delivery = models.CharField(max_length=200, blank=True, default='delivery.')
    continue_to_payment = models.CharField(max_length=200, blank=True, default='Continue to payment')
    delivery_charge = models.DecimalField("delivery charge (Rs.)", max_digits=7, decimal_places=2,
                                          default=50, validators=[MinValueValidator(0)])
    label_quantity = models.CharField(max_length=250, blank=True, default='Quantity')
    label_name = models.CharField(max_length=250, blank=True, default='Full name')
    label_email = models.CharField(max_length=250, blank=True, default='Email')
    label_phone = models.CharField(max_length=250, blank=True, default='Phone')
    label_address = models.CharField(max_length=250, blank=True, default='Address')
    label_city = models.CharField(max_length=250, blank=True, default='City')
    label_state = models.CharField(max_length=250, blank=True, default='State')
    label_pincode = models.CharField(max_length=250, blank=True, default='Pincode')

    class Meta:
        verbose_name = verbose_name_plural = "Buy page text"

    def __str__(self):
        return "Buy page text"


class CategoryListText(models.Model):
    """Every word in category_list.html."""
    heading = models.CharField(max_length=200, blank=True, default='Categories')
    description = models.TextField(blank=True, default='Browse the collection by subject.')
    no_categories_yet = models.CharField(max_length=200, blank=True, default='No categories yet')
    add_some_in_the_admin = models.CharField(max_length=200, blank=True, default='Add some in the admin panel.')

    class Meta:
        verbose_name = verbose_name_plural = "Category list page text"

    def __str__(self):
        return "Category list page text"


class CheckoutText(models.Model):
    """Every word in checkout.html."""
    payment = models.CharField(max_length=200, blank=True, default='Payment')
    rs = models.CharField(max_length=200, blank=True, default='Rs.')
    paid = models.CharField(max_length=200, blank=True, default='Paid')
    pay_with_razorpay = models.CharField(max_length=200, blank=True, default='Pay with Razorpay')
    online_payment_is_not_available = models.CharField(max_length=200, blank=True, default='Online payment is not available right now.')
    my_library = models.CharField(max_length=200, blank=True, default='My Library')
    status_placed = models.CharField(max_length=250, blank=True, default='Order placed')
    status_packed = models.CharField(max_length=250, blank=True, default='Packed')
    status_shipped = models.CharField(max_length=250, blank=True, default='Shipped')
    status_delivered = models.CharField(max_length=250, blank=True, default='Delivered')

    class Meta:
        verbose_name = verbose_name_plural = "Checkout page text"

    def __str__(self):
        return "Checkout page text"


class ConfirmDeleteText(models.Model):
    """Every word in confirm_delete.html."""
    delete_text = models.CharField(max_length=200, blank=True, default='Delete')
    this_cannot_be_undone = models.CharField(max_length=200, blank=True, default='This cannot be undone.')
    yes_delete_it = models.CharField(max_length=200, blank=True, default='Yes, delete it')
    cancel = models.CharField(max_length=200, blank=True, default='Cancel')
    what_member = models.CharField(max_length=250, blank=True, default='member')
    warning_member = models.CharField(max_length=250, blank=True, default="This also deletes the member's borrow records, reviews and reservations.")
    what_event = models.CharField(max_length=250, blank=True, default='event')
    what_request = models.CharField(max_length=250, blank=True, default='request')
    what_publisher = models.CharField(max_length=250, blank=True, default='publisher')
    warning_publisher = models.CharField(max_length=250, blank=True, default='Books from this publisher are kept, without a publisher.')
    what_announcement = models.CharField(max_length=250, blank=True, default='announcement')

    class Meta:
        verbose_name = verbose_name_plural = "Confirm delete page text"

    def __str__(self):
        return "Confirm delete page text"


class ContactText(models.Model):
    """Every word in contact.html."""
    heading = models.CharField(max_length=200, blank=True, default='Contact My Library')
    description = models.TextField(blank=True, default='Have questions or need support? Send us a message.')
    contact = models.CharField(max_length=200, blank=True, default='Contact')
    visit_our_office = models.CharField(max_length=200, blank=True, default='Visit our office')
    office_map = models.CharField(max_length=200, blank=True, default='Office map')
    contact_form = models.CharField(max_length=200, blank=True, default='Contact form')
    submit = models.CharField(max_length=200, blank=True, default='Submit')
    address = models.TextField(default="Plot No 34, 5th Floor, Silicon Valley, Image Garden Lane, Madhapur, Hyderabad 500081")
    map_search = models.CharField("place shown on the map", max_length=200, default="Madhapur, Hyderabad 500081")
    label_name = models.CharField(max_length=250, blank=True, default='Full name')
    label_email = models.CharField(max_length=250, blank=True, default='Email')
    label_mobile = models.CharField(max_length=250, blank=True, default='Mobile number')
    label_message = models.CharField(max_length=250, blank=True, default='Message')

    class Meta:
        verbose_name = verbose_name_plural = "Contact page text"

    def __str__(self):
        return "Contact page text"


class EventFormText(models.Model):
    """Every word in event_form.html."""
    edit_event = models.CharField(max_length=200, blank=True, default='Edit event')
    create_event = models.CharField(max_length=200, blank=True, default='Create event')
    create_an_event = models.CharField(max_length=200, blank=True, default='Create an event')
    it_will_appear_on_the = models.CharField(max_length=200, blank=True, default='It will appear on the dashboard and the events page.')
    save_event = models.CharField(max_length=200, blank=True, default='Save event')
    cancel = models.CharField(max_length=200, blank=True, default='Cancel')
    label_title = models.CharField(max_length=250, blank=True, default='Title')
    label_description = models.CharField(max_length=250, blank=True, default='Description')
    label_event_date = models.CharField(max_length=250, blank=True, default='Event date')
    label_location = models.CharField(max_length=250, blank=True, default='Location')

    class Meta:
        verbose_name = verbose_name_plural = "Event form page text"

    def __str__(self):
        return "Event form page text"


class EventListText(models.Model):
    """Every word in event_list.html."""
    heading = models.CharField(max_length=200, blank=True, default='Events')
    description = models.TextField(blank=True, default='Reading clubs, workshops and author talks.')
    create_event = models.CharField(max_length=200, blank=True, default='Create event')
    upcoming = models.CharField(max_length=200, blank=True, default='Upcoming')
    edit = models.CharField(max_length=200, blank=True, default='Edit')
    delete_text = models.CharField(max_length=200, blank=True, default='Delete')
    no_upcoming_events = models.CharField(max_length=200, blank=True, default='No upcoming events')
    create_the_first_one = models.CharField(max_length=200, blank=True, default='Create the first one')
    past_events = models.CharField(max_length=200, blank=True, default='Past events')

    class Meta:
        verbose_name = verbose_name_plural = "Event list page text"

    def __str__(self):
        return "Event list page text"


class FineListText(models.Model):
    """Every word in fine_list.html."""
    heading = models.CharField(max_length=200, blank=True, default='Fines')
    description = models.TextField(blank=True, default='Late fees are created automatically when a book is returned after its due date (Rs.5 per day).')
    rs = models.CharField(max_length=200, blank=True, default='Rs.')
    unpaid = models.CharField(max_length=200, blank=True, default='Unpaid')
    collected = models.CharField(max_length=200, blank=True, default='Collected')
    member = models.CharField(max_length=200, blank=True, default='Member')
    book = models.CharField(max_length=200, blank=True, default='Book')
    amount = models.CharField(max_length=200, blank=True, default='Amount')
    status = models.CharField(max_length=200, blank=True, default='Status')
    paid = models.CharField(max_length=200, blank=True, default='Paid')
    pay_online = models.CharField(max_length=200, blank=True, default='Pay online')
    mark_paid = models.CharField(max_length=200, blank=True, default='Mark paid')
    no_fines_everyone_returned_on = models.CharField(max_length=200, blank=True, default='No fines. Everyone returned on time.')

    class Meta:
        verbose_name = verbose_name_plural = "Fine list page text"

    def __str__(self):
        return "Fine list page text"


class HomeText(models.Model):
    """Every word in home.html."""
    heading = models.CharField(max_length=200, blank=True, default='Dashboard')
    description = models.TextField(blank=True, default='A quick look at what is happening in the library today.')
    issue_a_book = models.CharField(max_length=200, blank=True, default='Issue a book')
    add_book = models.CharField(max_length=200, blank=True, default='Add book')
    add_member = models.CharField(max_length=200, blank=True, default='Add member')
    books_in_catalog = models.CharField(max_length=200, blank=True, default='Books in catalog')
    members = models.CharField(max_length=200, blank=True, default='Members')
    books_borrowed_now = models.CharField(max_length=200, blank=True, default='Books borrowed now')
    overdue_books = models.CharField(max_length=200, blank=True, default='Overdue books')
    active_reservations = models.CharField(max_length=200, blank=True, default='Active reservations')
    rs = models.CharField(max_length=200, blank=True, default='Rs.')
    unpaid_fines = models.CharField(max_length=200, blank=True, default='Unpaid fines')
    announcements = models.CharField(max_length=200, blank=True, default='Announcements')
    view_all = models.CharField(max_length=200, blank=True, default='View all')
    book = models.CharField(max_length=200, blank=True, default='Book')
    member = models.CharField(max_length=200, blank=True, default='Member')
    due = models.CharField(max_length=200, blank=True, default='Due')
    nothing_overdue_great = models.CharField(max_length=200, blank=True, default='Nothing overdue. Great!')
    most_borrowed_books = models.CharField(max_length=200, blank=True, default='Most borrowed books')
    borrow = models.CharField(max_length=200, blank=True, default='borrow')
    no_data_yet = models.CharField(max_length=200, blank=True, default='No data yet.')
    upcoming_events = models.CharField(max_length=200, blank=True, default='Upcoming events')
    no_upcoming_events = models.CharField(max_length=200, blank=True, default='No upcoming events.')
    create_one = models.CharField(max_length=200, blank=True, default='Create one')
    books_by_category = models.CharField(max_length=200, blank=True, default='Books by category')
    no_categories_yet = models.CharField(max_length=200, blank=True, default='No categories yet.')
    recent_reviews = models.CharField(max_length=200, blank=True, default='Recent reviews')
    by = models.CharField(max_length=200, blank=True, default='by')
    no_reviews_yet = models.CharField(max_length=200, blank=True, default='No reviews yet.')
    newly_added_books = models.CharField(max_length=200, blank=True, default='Newly added books')
    the_catalog_is_empty = models.CharField(max_length=200, blank=True, default='The catalog is empty')
    add_the_first_book = models.CharField(max_length=200, blank=True, default='Add the first book')

    class Meta:
        verbose_name = verbose_name_plural = "Home page text"

    def __str__(self):
        return "Home page text"


class LoginText(models.Model):
    """Every word in login.html."""
    heading = models.CharField(max_length=200, blank=True, default='Staff login')
    description = models.TextField(blank=True, default='Anyone can browse the library. Only staff can add, edit or delete records.')
    log_in = models.CharField(max_length=200, blank=True, default='Log in')
    cancel = models.CharField(max_length=200, blank=True, default='Cancel')
    label_username = models.CharField(max_length=250, blank=True, default='Username')
    label_password = models.CharField(max_length=250, blank=True, default='Password')

    class Meta:
        verbose_name = verbose_name_plural = "Login page text"

    def __str__(self):
        return "Login page text"


class MemberDetailText(models.Model):
    """Every word in member_detail.html."""
    members = models.CharField(max_length=200, blank=True, default='Members')
    member_since = models.CharField(max_length=200, blank=True, default='· Member since')
    owes_rs = models.CharField(max_length=200, blank=True, default='Owes Rs.')
    edit = models.CharField(max_length=200, blank=True, default='Edit')
    delete_text = models.CharField(max_length=200, blank=True, default='Delete')
    borrowing_history = models.CharField(max_length=200, blank=True, default='Borrowing history')
    book = models.CharField(max_length=200, blank=True, default='Book')
    borrowed = models.CharField(max_length=200, blank=True, default='Borrowed')
    due = models.CharField(max_length=200, blank=True, default='Due')
    status = models.CharField(max_length=200, blank=True, default='Status')
    returned = models.CharField(max_length=200, blank=True, default='Returned')
    overdue = models.CharField(max_length=200, blank=True, default='Overdue')
    this_member_has_not_borrowed = models.CharField(max_length=200, blank=True, default='This member has not borrowed anything yet.')
    reviews_written = models.CharField(max_length=200, blank=True, default='Reviews written')
    no_reviews_yet = models.CharField(max_length=200, blank=True, default='No reviews yet.')
    reservations = models.CharField(max_length=200, blank=True, default='Reservations')
    none = models.CharField(max_length=200, blank=True, default='None.')
    fines = models.CharField(max_length=200, blank=True, default='Fines')
    rs = models.CharField(max_length=200, blank=True, default='Rs.')
    paid = models.CharField(max_length=200, blank=True, default='Paid')
    unpaid = models.CharField(max_length=200, blank=True, default='Unpaid')
    no_fines = models.CharField(max_length=200, blank=True, default='No fines.')
    book_requests = models.CharField(max_length=200, blank=True, default='Book requests')
    status_active = models.CharField(max_length=250, blank=True, default='Active')
    status_fulfilled = models.CharField(max_length=250, blank=True, default='Fulfilled')
    status_cancelled = models.CharField(max_length=250, blank=True, default='Cancelled')
    status_pending = models.CharField(max_length=250, blank=True, default='Pending')
    status_approved = models.CharField(max_length=250, blank=True, default='Approved')
    status_purchased = models.CharField(max_length=250, blank=True, default='Purchased')
    status_rejected = models.CharField(max_length=250, blank=True, default='Rejected')

    class Meta:
        verbose_name = verbose_name_plural = "Member detail page text"

    def __str__(self):
        return "Member detail page text"


class MemberFormText(models.Model):
    """Every word in member_form.html."""
    edit_member = models.CharField(max_length=200, blank=True, default='Edit member')
    add_member = models.CharField(max_length=200, blank=True, default='Add member')
    add_a_member = models.CharField(max_length=200, blank=True, default='Add a member')
    update_the_details_of = models.CharField(max_length=200, blank=True, default='Update the details of')
    register_a_new_library_member = models.CharField(max_length=200, blank=True, default='Register a new library member.')
    save_member = models.CharField(max_length=200, blank=True, default='Save member')
    cancel = models.CharField(max_length=200, blank=True, default='Cancel')
    label_name = models.CharField(max_length=250, blank=True, default='Name')
    label_email = models.CharField(max_length=250, blank=True, default='Email')
    label_phone = models.CharField(max_length=250, blank=True, default='Phone')

    class Meta:
        verbose_name = verbose_name_plural = "Member form page text"

    def __str__(self):
        return "Member form page text"


class MemberListText(models.Model):
    """Every word in member_list.html."""
    heading = models.CharField(max_length=200, blank=True, default='Members')
    description = models.TextField(blank=True, default='People registered with the library.')
    add_member = models.CharField(max_length=200, blank=True, default='Add member')
    search_by_name_or_email = models.CharField(max_length=200, blank=True, default='Search by name or email')
    search = models.CharField(max_length=200, blank=True, default='Search')
    reset = models.CharField(max_length=200, blank=True, default='Reset')
    member = models.CharField(max_length=200, blank=True, default='Member')
    phone = models.CharField(max_length=200, blank=True, default='Phone')
    joined = models.CharField(max_length=200, blank=True, default='Joined')
    books_out = models.CharField(max_length=200, blank=True, default='Books out')
    no_members_found = models.CharField(max_length=200, blank=True, default='No members found.')
    previous = models.CharField(max_length=200, blank=True, default='← Previous')
    page = models.CharField(max_length=200, blank=True, default='Page')
    of = models.CharField(max_length=200, blank=True, default='of')
    next = models.CharField(max_length=200, blank=True, default='Next →')

    class Meta:
        verbose_name = verbose_name_plural = "Member list page text"

    def __str__(self):
        return "Member list page text"


class MyAccountText(models.Model):
    """Every word in my_account.html."""
    my_account = models.CharField(max_length=200, blank=True, default='My account')
    my_books = models.CharField(max_length=200, blank=True, default='My books')
    due = models.CharField(max_length=200, blank=True, default='Due')
    returned = models.CharField(max_length=200, blank=True, default=', returned')
    pay_fine_rs = models.CharField(max_length=200, blank=True, default='Pay fine Rs.')
    no_books_borrowed_yet = models.CharField(max_length=200, blank=True, default='No books borrowed yet.')
    my_orders = models.CharField(max_length=200, blank=True, default='My orders')
    no_orders_yet = models.CharField(max_length=200, blank=True, default='No orders yet.')
    this_login_is_not_linked = models.CharField(max_length=200, blank=True, default='This login is not linked to a member yet. Please ask the library staff.')

    class Meta:
        verbose_name = verbose_name_plural = "My account page text"

    def __str__(self):
        return "My account page text"


class PublisherListText(models.Model):
    """Every word in publisher_list.html."""
    heading = models.CharField(max_length=200, blank=True, default='Publishers')
    description = models.TextField(blank=True, default='Who publishes the books in the collection.')
    add_publisher = models.CharField(max_length=200, blank=True, default='Add publisher')
    book = models.CharField(max_length=200, blank=True, default='book')
    edit = models.CharField(max_length=200, blank=True, default='Edit')
    delete_text = models.CharField(max_length=200, blank=True, default='Delete')
    no_publishers_yet = models.CharField(max_length=200, blank=True, default='No publishers yet.')
    city_not_set = models.CharField(max_length=200, blank=True, default='City not set')

    class Meta:
        verbose_name = verbose_name_plural = "Publisher list page text"

    def __str__(self):
        return "Publisher list page text"


class ReportsText(models.Model):
    """Every word in reports.html."""
    reports = models.CharField(max_length=200, blank=True, default='Reports')
    sales_and_most_borrowed_books = models.CharField(max_length=200, blank=True, default='Sales and most borrowed books.')
    rs = models.CharField(max_length=200, blank=True, default='Rs.')
    paid_orders_with_delivery = models.CharField(max_length=200, blank=True, default='Paid orders, with delivery')
    copies_sold = models.CharField(max_length=200, blank=True, default='Copies sold')
    most_borrowed = models.CharField(max_length=200, blank=True, default='Most borrowed')
    no_borrows_yet = models.CharField(max_length=200, blank=True, default='No borrows yet.')

    class Meta:
        verbose_name = verbose_name_plural = "Reports page text"

    def __str__(self):
        return "Reports page text"


class ReservationListText(models.Model):
    """Every word in reservation_list.html."""
    heading = models.CharField(max_length=200, blank=True, default='Reservations')
    description = models.TextField(blank=True, default='Members waiting for a book. Reserve from any book page.')
    all = models.CharField(max_length=200, blank=True, default='All')
    active = models.CharField(max_length=200, blank=True, default='Active')
    fulfilled = models.CharField(max_length=200, blank=True, default='Fulfilled')
    cancelled = models.CharField(max_length=200, blank=True, default='Cancelled')
    book = models.CharField(max_length=200, blank=True, default='Book')
    member = models.CharField(max_length=200, blank=True, default='Member')
    reserved_on = models.CharField(max_length=200, blank=True, default='Reserved on')
    stock_now = models.CharField(max_length=200, blank=True, default='Stock now')
    status = models.CharField(max_length=200, blank=True, default='Status')
    available = models.CharField(max_length=200, blank=True, default='available')
    none = models.CharField(max_length=200, blank=True, default='None')
    cancel = models.CharField(max_length=200, blank=True, default='Cancel')
    no_reservations_yet = models.CharField(max_length=200, blank=True, default='No reservations yet.')
    status_active = models.CharField(max_length=250, blank=True, default='Active')
    status_fulfilled = models.CharField(max_length=250, blank=True, default='Fulfilled')
    status_cancelled = models.CharField(max_length=250, blank=True, default='Cancelled')

    class Meta:
        verbose_name = verbose_name_plural = "Reservation list page text"

    def __str__(self):
        return "Reservation list page text"


class SimpleFormText(models.Model):
    """Every word in simple_form.html."""
    edit = models.CharField(max_length=200, blank=True, default='Edit')
    add = models.CharField(max_length=200, blank=True, default='Add')
    save_text = models.CharField(max_length=200, blank=True, default='Save')
    cancel = models.CharField(max_length=200, blank=True, default='Cancel')
    label_name = models.CharField(max_length=250, blank=True, default='Name')
    label_city = models.CharField(max_length=250, blank=True, default='City')
    label_title = models.CharField(max_length=250, blank=True, default='Title')
    label_message = models.CharField(max_length=250, blank=True, default='Message')
    label_is_active = models.CharField(max_length=250, blank=True, default='Is active')
    what_publisher = models.CharField(max_length=250, blank=True, default='publisher')
    what_announcement = models.CharField(max_length=250, blank=True, default='announcement')

    class Meta:
        verbose_name = verbose_name_plural = "Simple form page text"

    def __str__(self):
        return "Simple form page text"


class ScanText(models.Model):
    """Every word in scan.html."""
    heading = models.CharField(max_length=200, blank=True, default='Scan books')
    description = models.CharField(max_length=200, blank=True, default='Scan or type the ISBN, choose the member, then press Issue or Return.')
    isbn_label = models.CharField(max_length=200, blank=True, default='ISBN')
    member_label = models.CharField(max_length=200, blank=True, default='Member')
    choose_member = models.CharField(max_length=200, blank=True, default='Choose a member')
    issue_button = models.CharField(max_length=200, blank=True, default='Issue')
    return_button = models.CharField(max_length=200, blank=True, default='Return')

    class Meta:
        verbose_name = verbose_name_plural = "Scan page text"

    def __str__(self):
        return "Scan page text"


class FooterText(models.Model):
    """Every word in the footer. Leave a box empty to hide it (year: empty means the current year)."""
    title = models.CharField(max_length=200, blank=True, default='My Library')
    description = models.TextField(blank=True, default='Management System. Browse, borrow, reserve and buy books in one place.')
    contact_heading = models.CharField(max_length=200, blank=True, default='Get in touch')
    address = models.TextField(blank=True, default='Plot No 34, 5th Floor, Silicon Valley, Image Garden Lane, Madhapur, Hyderabad 500081')
    phone = models.CharField(max_length=200, blank=True, default='')
    email = models.CharField(max_length=200, blank=True, default='')
    contact_link = models.CharField(max_length=200, blank=True, default='Send us a message')
    quick_heading = models.CharField(max_length=200, blank=True, default='Quick links')
    dashboard = models.CharField(max_length=200, blank=True, default='Dashboard')
    books = models.CharField(max_length=200, blank=True, default='Books')
    events = models.CharField(max_length=200, blank=True, default='Events')
    announcements = models.CharField(max_length=200, blank=True, default='Announcements')
    contact = models.CharField(max_length=200, blank=True, default='Contact')
    explore_heading = models.CharField(max_length=200, blank=True, default='Explore')
    authors = models.CharField(max_length=200, blank=True, default='Authors')
    categories = models.CharField(max_length=200, blank=True, default='Categories')
    publishers = models.CharField(max_length=200, blank=True, default='Publishers')
    book_requests = models.CharField(max_length=200, blank=True, default='Book requests')
    copyright_symbol = models.CharField(max_length=200, blank=True, default='©')
    year = models.CharField(max_length=200, blank=True, default='')
    bottom_text = models.CharField(max_length=200, blank=True, default='My Library · Built with Django & Django REST Framework')

    class Meta:
        verbose_name = verbose_name_plural = "Footer text"

    def __str__(self):
        return "Footer text"
