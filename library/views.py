"""
Views for the library website.

Two styles are used on purpose, so you can compare them:
  * Function-Based Views (FBV): home, book_list, book_detail, borrow_create, return_book
  * Class-Based Views (CBV):    everything that ends in ...View
"""
from datetime import timedelta
from decimal import Decimal

from django.contrib import messages
from django.core.paginator import Paginator
from django.db.models import Avg, Q
from django.shortcuts import render, get_object_or_404, redirect
from django.urls import reverse_lazy
from django.utils import timezone
from django.views.decorators.http import require_POST
from django.views.generic import (ListView, DetailView, CreateView,
                                  UpdateView, DeleteView)

from .forms import BookForm, MemberForm, BorrowForm, ReviewForm
from .models import Author, Book, Borrow, Category, Fine, Member

FINE_PER_DAY = Decimal("5.00")  # Rs. 5 for every day a book is late


# ---------------------------------------------------------------- FBVs
def home(request):
    context = {
        "book_count": Book.objects.count(),
        "member_count": Member.objects.count(),
        "borrowed_now": Borrow.objects.filter(returned_date__isnull=True).count(),
        "latest_books": Book.objects.select_related("author")[:5],
    }
    return render(request, "library/home.html", context)


def book_list(request):
    books = Book.objects.select_related("author", "category")

    q = request.GET.get("q", "").strip()
    if q:
        books = books.filter(Q(title__icontains=q) | Q(author__name__icontains=q))

    category_id = request.GET.get("category")
    if category_id:
        books = books.filter(category_id=category_id)

    page = Paginator(books, 6).get_page(request.GET.get("page"))  # 6 books per page
    context = {
        "page_obj": page,
        "categories": Category.objects.all(),
        "q": q,
        "selected_category": category_id,
    }
    return render(request, "library/book_list.html", context)


def book_detail(request, pk):
    book = get_object_or_404(Book.objects.select_related("author", "category"), pk=pk)

    if request.method == "POST":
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
    }
    return render(request, "library/book_detail.html", context)


def borrow_create(request):
    if request.method == "POST":
        form = BorrowForm(request.POST)
        if form.is_valid():
            borrow = form.save()
            borrow.book.copies_available -= 1
            borrow.book.save()
            messages.success(request, f"{borrow.book} issued to {borrow.member}.")
            return redirect("borrow_list")
    else:
        form = BorrowForm()
    return render(request, "library/borrow_form.html", {"form": form})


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
    return redirect("borrow_list")


# ---------------------------------------------------------------- CBVs
class BookCreateView(CreateView):
    model = Book
    form_class = BookForm
    template_name = "library/book_form.html"  # after save -> Book.get_absolute_url


class BookUpdateView(UpdateView):
    model = Book
    form_class = BookForm
    template_name = "library/book_form.html"


class BookDeleteView(DeleteView):
    model = Book
    template_name = "library/book_confirm_delete.html"
    success_url = reverse_lazy("book_list")


class AuthorListView(ListView):
    model = Author
    template_name = "library/author_list.html"
    context_object_name = "authors"
    paginate_by = 8


class AuthorDetailView(DetailView):
    model = Author
    template_name = "library/author_detail.html"
    context_object_name = "author"


class CategoryListView(ListView):
    model = Category
    template_name = "library/category_list.html"
    context_object_name = "categories"


class MemberListView(ListView):
    model = Member
    template_name = "library/member_list.html"
    context_object_name = "members"
    paginate_by = 8


class MemberCreateView(CreateView):
    model = Member
    form_class = MemberForm
    template_name = "library/member_form.html"
    success_url = reverse_lazy("member_list")


class BorrowListView(ListView):
    model = Borrow
    template_name = "library/borrow_list.html"
    context_object_name = "borrows"
    paginate_by = 10

    def get_queryset(self):
        return Borrow.objects.select_related("book", "member")
