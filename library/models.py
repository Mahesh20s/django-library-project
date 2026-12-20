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
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["title"]

    def __str__(self):
        return self.title

    def get_absolute_url(self):
        return reverse("book_detail", args=[self.pk])


class Member(models.Model):
    name = models.CharField(max_length=100)
    email = models.EmailField(unique=True)
    phone = models.CharField(max_length=15, blank=True)
    joined_date = models.DateField(auto_now_add=True)

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return self.name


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

    def __str__(self):
        return f"Fine Rs.{self.amount} for {self.borrow}"
