"""
Views for the library website.

Two styles are used on purpose, so you can compare them:
  * Function-Based Views (FBV): home, book_list, book_detail, borrow_create, ...
  * Class-Based Views (CBV):    everything that ends in ...View
"""
from decimal import Decimal
from functools import wraps

from django.contrib import messages
from django.contrib.auth.mixins import UserPassesTestMixin
from django.contrib.auth.views import redirect_to_login
from django.contrib.messages.views import SuccessMessageMixin
from django.core.exceptions import PermissionDenied
from django.core.paginator import Paginator
from django.db.models import Avg, Count, Q, Sum
from django.shortcuts import render, get_object_or_404, redirect
from django.urls import reverse_lazy
from django.utils import timezone
from django.views.decorators.http import require_POST
from django.views.generic import (ListView, DetailView, CreateView,
                                  UpdateView, DeleteView)

from .forms import (BookForm, MemberForm, BorrowForm, ReviewForm, ReservationForm,
                    EventForm, BookRequestForm, BookRequestUpdateForm,
                    PublisherForm, AnnouncementForm)
from .models import (Announcement, Author, Book, BookRequest, Borrow, Category, Fine,
                     LibraryEvent, Member, Publisher, Reservation, Review)

FINE_PER_DAY = Decimal("5.00")  # Rs. 5 for every day a book is late


# ---------------------------------------------------------------- Access control
# Rule: anyone can BROWSE the site. Only logged-in STAFF users can CHANGE data.
def staff_denied(request):
    """Return None if the user is staff, otherwise a response (login redirect or 403)."""
    if not request.user.is_authenticated:
        return redirect_to_login(request.get_full_path())   # -> /login/?next=...
    if not request.user.is_staff:
        raise PermissionDenied                               # logged in, but not staff -> 403
    return None


def staff_required(view_func):
    """Decorator for function-based views."""
    @wraps(view_func)
    def wrapper(request, *args, **kwargs):
        denied = staff_denied(request)
        return denied if denied else view_func(request, *args, **kwargs)
    return wrapper


class StaffRequiredMixin(UserPassesTestMixin):
    """Mixin for class-based views. Put it FIRST in the list of parent classes."""
    def test_func(self):
        return self.request.user.is_authenticated and self.request.user.is_staff


# ---------------------------------------------------------------- Dashboard
def home(request):
    today = timezone.localdate()
    overdue = Borrow.objects.filter(returned_date__isnull=True, due_date__lt=today) \
                            .select_related("book", "member")

    categories = list(Category.objects.annotate(total=Count("books")))
    top = max([c.total for c in categories], default=1) or 1
    for c in categories:
        c.pct = int(c.total * 100 / top)

    context = {
        "book_count": Book.objects.count(),
        "member_count": Member.objects.count(),
        "borrowed_now": Borrow.objects.filter(returned_date__isnull=True).count(),
        "overdue_count": overdue.count(),
        "reservation_count": Reservation.objects.filter(status="active").count(),
        "unpaid_fines": Fine.objects.filter(paid=False).aggregate(t=Sum("amount"))["t"] or 0,
        "announcements": Announcement.objects.filter(is_active=True)[:3],
        "upcoming_events": LibraryEvent.objects.filter(event_date__gte=timezone.now())[:3],
        "overdue_borrows": overdue[:5],
        "popular_books": Book.objects.select_related("author")
                             .annotate(borrow_count=Count("borrows"))
                             .order_by("-borrow_count", "title")[:5],
        "latest_books": Book.objects.select_related("author", "category").order_by("-created_at")[:6],
        "recent_reviews": Review.objects.select_related("book", "member")[:4],
        "category_stats": categories,
    }
    return render(request, "library/home.html", context)


# ---------------------------------------------------------------- Books
SORT_OPTIONS = {
    "title": "title",
    "newest": "-created_at",
    "price_low": "price",
    "price_high": "-price",
    "year": "-published_year",
}


def book_list(request):
    books = Book.objects.select_related("author", "category").annotate(avg_rating=Avg("reviews__rating"))

    q = request.GET.get("q", "").strip()
    if q:
        books = books.filter(Q(title__icontains=q) | Q(author__name__icontains=q))

    category_id = request.GET.get("category")
    if category_id:
        books = books.filter(category_id=category_id)

    if request.GET.get("available") == "1":
        books = books.filter(copies_available__gt=0)

    sort = request.GET.get("sort", "title")
    books = books.order_by(SORT_OPTIONS.get(sort, "title"))

    page = Paginator(books, 8).get_page(request.GET.get("page"))  # 8 books per page
    context = {
        "page_obj": page,
        "categories": Category.objects.all(),
        "q": q,
        "selected_category": category_id,
        "sort": sort,
        "available": request.GET.get("available") == "1",
        "total": books.count(),
    }
    return render(request, "library/book_list.html", context)


def book_detail(request, pk):
    book = get_object_or_404(Book.objects.select_related("author", "category", "publisher"), pk=pk)

    if request.method == "POST":
        denied = staff_denied(request)
        if denied:
            return denied
        form = ReviewForm(request.POST)
        if form.is_valid():
            review = form.save(commit=False)
            review.book = book
            review.save()
            messages.success(request, "Thanks, your review was added.")
            return redirect(book)  # uses Book.get_absolute_url
    else:
        form = ReviewForm()

    context = {
        "book": book,
        "reviews": book.reviews.select_related("member"),
        "avg_rating": book.reviews.aggregate(avg=Avg("rating"))["avg"],
        "form": form,
        "reserve_form": ReservationForm(),
        "waiting": book.reservations.filter(status="active").select_related("member"),
        "times_borrowed": book.borrows.count(),
        "related_books": Book.objects.filter(category=book.category).exclude(pk=book.pk)
                             .select_related("author", "category")[:4],
    }
    return render(request, "library/book_detail.html", context)


class BookCreateView(StaffRequiredMixin, SuccessMessageMixin, CreateView):
    model = Book
    form_class = BookForm
    template_name = "library/book_form.html"
    success_message = "Book added to the catalog."


class BookUpdateView(StaffRequiredMixin, SuccessMessageMixin, UpdateView):
    model = Book
    form_class = BookForm
    template_name = "library/book_form.html"
    success_message = "Book updated."


class BookDeleteView(StaffRequiredMixin, DeleteView):
    model = Book
    template_name = "library/book_confirm_delete.html"
    success_url = reverse_lazy("book_list")


# ---------------------------------------------------------------- Authors / categories
class AuthorListView(ListView):
    model = Author
    template_name = "library/author_list.html"
    context_object_name = "authors"
    paginate_by = 9

    def get_queryset(self):
        qs = Author.objects.annotate(book_total=Count("books")).order_by("name")
        q = self.request.GET.get("q", "").strip()
        return qs.filter(name__icontains=q) if q else qs

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["q"] = self.request.GET.get("q", "").strip()
        return context


class AuthorDetailView(DetailView):
    model = Author
    template_name = "library/author_detail.html"
    context_object_name = "author"


class CategoryListView(ListView):
    model = Category
    template_name = "library/category_list.html"
    context_object_name = "categories"

    def get_queryset(self):
        return Category.objects.annotate(book_total=Count("books")).order_by("name")


# ---------------------------------------------------------------- Members
class MemberListView(StaffRequiredMixin, ListView):
    model = Member
    template_name = "library/member_list.html"
    context_object_name = "members"
    paginate_by = 10

    def get_queryset(self):
        qs = Member.objects.annotate(
            active_borrows=Count("borrows", filter=Q(borrows__returned_date__isnull=True), distinct=True)
        ).order_by("name")
        q = self.request.GET.get("q", "").strip()
        if q:
            qs = qs.filter(Q(name__icontains=q) | Q(email__icontains=q))
        return qs

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["q"] = self.request.GET.get("q", "").strip()
        return context


class MemberDetailView(StaffRequiredMixin, DetailView):
    model = Member
    template_name = "library/member_detail.html"
    context_object_name = "member"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        member = self.object
        context["borrows"] = member.borrows.select_related("book")[:10]
        context["reservations"] = member.reservations.select_related("book")[:10]
        context["reviews"] = member.reviews.select_related("book")[:5]
        context["requests"] = member.book_requests.all()[:5]
        context["fines"] = Fine.objects.filter(borrow__member=member).select_related("borrow__book")
        context["unpaid_total"] = context["fines"].filter(paid=False).aggregate(t=Sum("amount"))["t"] or 0
        return context


class MemberCreateView(StaffRequiredMixin, SuccessMessageMixin, CreateView):
    model = Member
    form_class = MemberForm
    template_name = "library/member_form.html"
    success_url = reverse_lazy("member_list")
    success_message = "Member added."


class MemberUpdateView(StaffRequiredMixin, SuccessMessageMixin, UpdateView):
    model = Member
    form_class = MemberForm
    template_name = "library/member_form.html"
    success_message = "Member updated."          # after saving -> Member.get_absolute_url


class MemberDeleteView(StaffRequiredMixin, SuccessMessageMixin, DeleteView):
    model = Member
    template_name = "library/confirm_delete.html"
    success_url = reverse_lazy("member_list")
    success_message = "Member deleted."
    extra_context = {
        "what": "member",
        "warning": "This also deletes the member's borrow records, reviews and reservations.",
        "back_url": reverse_lazy("member_list"),
    }


# ---------------------------------------------------------------- Borrowing
class BorrowListView(StaffRequiredMixin, ListView):
    model = Borrow
    template_name = "library/borrow_list.html"
    context_object_name = "borrows"
    paginate_by = 10

    def get_queryset(self):
        qs = Borrow.objects.select_related("book", "member")
        status = self.request.GET.get("status")
        today = timezone.localdate()
        if status == "out":
            qs = qs.filter(returned_date__isnull=True)
        elif status == "overdue":
            qs = qs.filter(returned_date__isnull=True, due_date__lt=today)
        elif status == "returned":
            qs = qs.filter(returned_date__isnull=False)
        return qs

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["status"] = self.request.GET.get("status", "")
        return context


@staff_required
def borrow_create(request):
    if request.method == "POST":
        form = BorrowForm(request.POST)
        if form.is_valid():
            borrow = form.save()
            borrow.book.copies_available -= 1
            borrow.book.save()
            # If this member had reserved the book, that reservation is now done
            Reservation.objects.filter(book=borrow.book, member=borrow.member,
                                       status="active").update(status="fulfilled")
            messages.success(request, f"{borrow.book} issued to {borrow.member}.")
            return redirect("borrow_list")
    else:
        form = BorrowForm(initial={"book": request.GET.get("book")})
    return render(request, "library/borrow_form.html", {"form": form})


@staff_required
@require_POST
def return_book(request, pk):
    borrow = get_object_or_404(Borrow, pk=pk, returned_date__isnull=True)
    today = timezone.localdate()
    borrow.returned_date = today
    borrow.save()
    borrow.book.copies_available += 1
    borrow.book.save()

    days_late = (today - borrow.due_date).days
    if days_late > 0:
        Fine.objects.create(borrow=borrow, amount=FINE_PER_DAY * days_late)
        messages.warning(request, f"Returned {days_late} day(s) late. Fine: Rs.{FINE_PER_DAY * days_late}")
    else:
        messages.success(request, "Book returned on time.")

    waiting = borrow.book.reservations.filter(status="active").count()
    if waiting:
        messages.info(request, f"{waiting} member(s) are waiting for this book.")
    return redirect("borrow_list")


# ---------------------------------------------------------------- Reservations
class ReservationListView(StaffRequiredMixin, ListView):
    model = Reservation
    template_name = "library/reservation_list.html"
    context_object_name = "reservations"
    paginate_by = 10

    def get_queryset(self):
        qs = Reservation.objects.select_related("book", "member")
        status = self.request.GET.get("status")
        return qs.filter(status=status) if status in ("active", "fulfilled", "cancelled") else qs

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["status"] = self.request.GET.get("status", "")
        return context


@staff_required
@require_POST
def reserve_book(request, pk):
    book = get_object_or_404(Book, pk=pk)
    form = ReservationForm(request.POST)
    if form.is_valid():
        member = form.cleaned_data["member"]
        if Reservation.objects.filter(book=book, member=member, status="active").exists():
            messages.warning(request, f"{member} has already reserved this book.")
        else:
            Reservation.objects.create(book=book, member=member)
            messages.success(request, f"{book} reserved for {member}.")
    else:
        messages.error(request, "Please choose a member to reserve the book for.")
    return redirect(book)


@staff_required
@require_POST
def cancel_reservation(request, pk):
    reservation = get_object_or_404(Reservation, pk=pk, status="active")
    reservation.status = "cancelled"
    reservation.save()
    messages.success(request, "Reservation cancelled.")
    return redirect("reservation_list")


# ---------------------------------------------------------------- Fines
class FineListView(StaffRequiredMixin, ListView):
    model = Fine
    template_name = "library/fine_list.html"
    context_object_name = "fines"
    paginate_by = 10

    def get_queryset(self):
        return Fine.objects.select_related("borrow__book", "borrow__member").order_by("paid", "-id")

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["unpaid_total"] = Fine.objects.filter(paid=False).aggregate(t=Sum("amount"))["t"] or 0
        context["paid_total"] = Fine.objects.filter(paid=True).aggregate(t=Sum("amount"))["t"] or 0
        return context


@staff_required
@require_POST
def pay_fine(request, pk):
    fine = get_object_or_404(Fine, pk=pk, paid=False)
    fine.paid = True
    fine.save()
    messages.success(request, f"Fine of Rs.{fine.amount} marked as paid.")
    return redirect("fine_list")


# ---------------------------------------------------------------- Events
class EventListView(ListView):
    model = LibraryEvent
    template_name = "library/event_list.html"
    context_object_name = "events"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        now = timezone.now()
        context["upcoming"] = LibraryEvent.objects.filter(event_date__gte=now)
        context["past"] = LibraryEvent.objects.filter(event_date__lt=now).order_by("-event_date")[:6]
        return context


class EventCreateView(StaffRequiredMixin, SuccessMessageMixin, CreateView):
    model = LibraryEvent
    form_class = EventForm
    template_name = "library/event_form.html"
    success_url = reverse_lazy("event_list")
    success_message = "Event created."


class EventUpdateView(StaffRequiredMixin, SuccessMessageMixin, UpdateView):
    model = LibraryEvent
    form_class = EventForm
    template_name = "library/event_form.html"
    success_url = reverse_lazy("event_list")
    success_message = "Event updated."


class EventDeleteView(StaffRequiredMixin, SuccessMessageMixin, DeleteView):
    model = LibraryEvent
    template_name = "library/confirm_delete.html"
    success_url = reverse_lazy("event_list")
    success_message = "Event deleted."
    extra_context = {"what": "event", "warning": "", "back_url": reverse_lazy("event_list")}


# ---------------------------------------------------------------- Book requests
class BookRequestListView(ListView):
    model = BookRequest
    template_name = "library/bookrequest_list.html"
    context_object_name = "requests"
    paginate_by = 10

    def get_queryset(self):
        return BookRequest.objects.select_related("member")


class BookRequestCreateView(StaffRequiredMixin, SuccessMessageMixin, CreateView):
    model = BookRequest
    form_class = BookRequestForm
    template_name = "library/bookrequest_form.html"
    success_url = reverse_lazy("request_list")
    success_message = "Request submitted. The librarian will review it."


class BookRequestUpdateView(StaffRequiredMixin, SuccessMessageMixin, UpdateView):
    model = BookRequest
    form_class = BookRequestUpdateForm
    template_name = "library/bookrequest_form.html"
    success_url = reverse_lazy("request_list")
    success_message = "Request updated."


class BookRequestDeleteView(StaffRequiredMixin, SuccessMessageMixin, DeleteView):
    model = BookRequest
    template_name = "library/confirm_delete.html"
    success_url = reverse_lazy("request_list")
    success_message = "Request deleted."
    extra_context = {"what": "request", "warning": "", "back_url": reverse_lazy("request_list")}


# ---------------------------------------------------------------- Publishers and announcements
class PublisherListView(ListView):
    template_name = "library/publisher_list.html"
    context_object_name = "publishers"
    paginate_by = 10

    def get_queryset(self):
        return Publisher.objects.annotate(book_total=Count("books")).order_by("name")


class AnnouncementListView(ListView):
    template_name = "library/announcement_list.html"
    context_object_name = "announcements"
    paginate_by = 10

    def get_queryset(self):
        if self.request.user.is_staff:          # staff also see hidden ones
            return Announcement.objects.all()
        return Announcement.objects.filter(is_active=True)


class PublisherCreateView(StaffRequiredMixin, SuccessMessageMixin, CreateView):
    model = Publisher
    form_class = PublisherForm
    template_name = "library/simple_form.html"
    success_url = reverse_lazy("publisher_list")
    success_message = "Publisher added."
    extra_context = {"what": "publisher", "back_url": reverse_lazy("publisher_list")}


class PublisherUpdateView(StaffRequiredMixin, SuccessMessageMixin, UpdateView):
    model = Publisher
    form_class = PublisherForm
    template_name = "library/simple_form.html"
    success_url = reverse_lazy("publisher_list")
    success_message = "Publisher updated."
    extra_context = {"what": "publisher", "back_url": reverse_lazy("publisher_list")}


class PublisherDeleteView(StaffRequiredMixin, SuccessMessageMixin, DeleteView):
    model = Publisher
    template_name = "library/confirm_delete.html"
    success_url = reverse_lazy("publisher_list")
    success_message = "Publisher deleted."
    extra_context = {"what": "publisher", "warning": "Books from this publisher are kept, without a publisher.", "back_url": reverse_lazy("publisher_list")}


class AnnouncementCreateView(StaffRequiredMixin, SuccessMessageMixin, CreateView):
    model = Announcement
    form_class = AnnouncementForm
    template_name = "library/simple_form.html"
    success_url = reverse_lazy("announcement_list")
    success_message = "Announcement added."
    extra_context = {"what": "announcement", "back_url": reverse_lazy("announcement_list")}


class AnnouncementUpdateView(StaffRequiredMixin, SuccessMessageMixin, UpdateView):
    model = Announcement
    form_class = AnnouncementForm
    template_name = "library/simple_form.html"
    success_url = reverse_lazy("announcement_list")
    success_message = "Announcement updated."
    extra_context = {"what": "announcement", "back_url": reverse_lazy("announcement_list")}


class AnnouncementDeleteView(StaffRequiredMixin, SuccessMessageMixin, DeleteView):
    model = Announcement
    template_name = "library/confirm_delete.html"
    success_url = reverse_lazy("announcement_list")
    success_message = "Announcement deleted."
    extra_context = {"what": "announcement", "warning": "", "back_url": reverse_lazy("announcement_list")}
