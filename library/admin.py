from django.contrib import admin
from .models import (Category, Author, Publisher, Book, Member, Borrow, Review, Fine,
                     Reservation, Announcement, LibraryEvent, BookRequest)


@admin.register(Book)
class BookAdmin(admin.ModelAdmin):
    list_display = ("title", "author", "category", "price", "copies_available")
    search_fields = ("title", "isbn", "author__name")
    list_filter = ("category",)


@admin.register(Borrow)
class BorrowAdmin(admin.ModelAdmin):
    list_display = ("book", "member", "borrowed_date", "due_date", "returned_date")
    list_filter = ("returned_date",)


admin.site.register(Category)
admin.site.register(Author)
admin.site.register(Publisher)
admin.site.register(Member)
admin.site.register(Review)
admin.site.register(Fine)


@admin.register(Reservation)
class ReservationAdmin(admin.ModelAdmin):
    list_display = ("book", "member", "status", "created_at")
    list_filter = ("status",)


@admin.register(Announcement)
class AnnouncementAdmin(admin.ModelAdmin):
    list_display = ("title", "is_active", "created_at")
    list_filter = ("is_active",)


@admin.register(LibraryEvent)
class LibraryEventAdmin(admin.ModelAdmin):
    list_display = ("title", "event_date", "location")


@admin.register(BookRequest)
class BookRequestAdmin(admin.ModelAdmin):
    list_display = ("title", "member", "status", "created_at")
    list_filter = ("status",)
