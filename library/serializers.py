from rest_framework import serializers
from .models import (Category, Author, Publisher, Book, Member, Borrow, Review, Fine,
                     Reservation, Announcement, LibraryEvent, BookRequest)


class CategorySerializer(serializers.ModelSerializer):
    class Meta:
        model = Category
        fields = "__all__"


class AuthorSerializer(serializers.ModelSerializer):
    class Meta:
        model = Author
        fields = "__all__"


class PublisherSerializer(serializers.ModelSerializer):
    class Meta:
        model = Publisher
        fields = "__all__"


class BookSerializer(serializers.ModelSerializer):
    # read-only helper fields so API users see names, not just ids
    author_name = serializers.CharField(source="author.name", read_only=True)
    category_name = serializers.CharField(source="category.name", read_only=True)

    class Meta:
        model = Book
        fields = ["id", "title", "author", "author_name", "category", "category_name",
                  "publisher", "isbn", "price", "published_year",
                  "copies_available", "language", "description"]


class MemberSerializer(serializers.ModelSerializer):
    class Meta:
        model = Member
        fields = "__all__"


class BorrowSerializer(serializers.ModelSerializer):
    is_overdue = serializers.BooleanField(read_only=True)

    class Meta:
        model = Borrow
        fields = ["id", "book", "member", "borrowed_date", "due_date",
                  "returned_date", "is_overdue"]
        read_only_fields = ["returned_date"]

    def validate_book(self, book):
        if self.instance is None and book.copies_available < 1:
            raise serializers.ValidationError("No copies available.")
        return book

    def create(self, validated_data):
        borrow = super().create(validated_data)
        borrow.book.copies_available -= 1
        borrow.book.save()
        return borrow


class ReviewSerializer(serializers.ModelSerializer):
    class Meta:
        model = Review
        fields = "__all__"


class FineSerializer(serializers.ModelSerializer):
    class Meta:
        model = Fine
        fields = "__all__"


class ReservationSerializer(serializers.ModelSerializer):
    class Meta:
        model = Reservation
        fields = "__all__"


class AnnouncementSerializer(serializers.ModelSerializer):
    class Meta:
        model = Announcement
        fields = "__all__"


class LibraryEventSerializer(serializers.ModelSerializer):
    is_upcoming = serializers.BooleanField(read_only=True)

    class Meta:
        model = LibraryEvent
        fields = "__all__"


class BookRequestSerializer(serializers.ModelSerializer):
    class Meta:
        model = BookRequest
        fields = "__all__"
