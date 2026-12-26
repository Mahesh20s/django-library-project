"""REST API views. Each ViewSet gives list / create / retrieve / update / delete for free."""
from decimal import Decimal

from django.utils import timezone
from rest_framework.permissions import IsAdminUser
from rest_framework import viewsets, filters, status
from rest_framework.decorators import action
from rest_framework.response import Response

from .models import (Category, Author, Publisher, Book, Member, Borrow, Review, Fine,
                     Reservation, Announcement, LibraryEvent, BookRequest)
from .serializers import (CategorySerializer, AuthorSerializer, PublisherSerializer,
                          BookSerializer, MemberSerializer, BorrowSerializer,
                          ReviewSerializer, FineSerializer, ReservationSerializer,
                          AnnouncementSerializer, LibraryEventSerializer, BookRequestSerializer)


class CategoryViewSet(viewsets.ModelViewSet):
    queryset = Category.objects.all()
    serializer_class = CategorySerializer


class AuthorViewSet(viewsets.ModelViewSet):
    queryset = Author.objects.all()
    serializer_class = AuthorSerializer
    filter_backends = [filters.SearchFilter]
    search_fields = ["name"]


class PublisherViewSet(viewsets.ModelViewSet):
    queryset = Publisher.objects.order_by("name")
    serializer_class = PublisherSerializer


class BookViewSet(viewsets.ModelViewSet):
    queryset = Book.objects.select_related("author", "category")
    serializer_class = BookSerializer
    filter_backends = [filters.SearchFilter, filters.OrderingFilter]
    search_fields = ["title", "author__name", "isbn"]   # /api/books/?search=python
    ordering_fields = ["title", "price", "published_year"]  # /api/books/?ordering=-price

    @action(detail=True, methods=["get"])
    def reviews(self, request, pk=None):
        """GET /api/books/<id>/reviews/ -> all reviews of one book"""
        book = self.get_object()
        return Response(ReviewSerializer(book.reviews.all(), many=True).data)


class MemberViewSet(viewsets.ModelViewSet):
    permission_classes = [IsAdminUser]   # personal data
    queryset = Member.objects.all()
    serializer_class = MemberSerializer
    filter_backends = [filters.SearchFilter]
    search_fields = ["name", "email"]


class BorrowViewSet(viewsets.ModelViewSet):
    permission_classes = [IsAdminUser]   # personal data
    queryset = Borrow.objects.select_related("book", "member")
    serializer_class = BorrowSerializer

    @action(detail=True, methods=["post"], url_path="return")
    def return_book(self, request, pk=None):
        """POST /api/borrows/<id>/return/ -> mark returned, add stock back, add fine if late"""
        borrow = self.get_object()
        if borrow.is_returned:
            return Response({"detail": "Already returned."}, status=status.HTTP_400_BAD_REQUEST)
        today = timezone.localdate()
        borrow.returned_date = today
        borrow.save()
        borrow.book.copies_available += 1
        borrow.book.save()
        days_late = (today - borrow.due_date).days
        if days_late > 0:
            Fine.objects.create(borrow=borrow, amount=Decimal("5.00") * days_late)
        return Response(self.get_serializer(borrow).data)


class ReviewViewSet(viewsets.ModelViewSet):
    queryset = Review.objects.select_related("book", "member")
    serializer_class = ReviewSerializer


class FineViewSet(viewsets.ModelViewSet):
    permission_classes = [IsAdminUser]   # personal data
    queryset = Fine.objects.order_by("-id")
    serializer_class = FineSerializer


class ReservationViewSet(viewsets.ModelViewSet):
    permission_classes = [IsAdminUser]   # personal data
    queryset = Reservation.objects.select_related("book", "member")
    serializer_class = ReservationSerializer


class AnnouncementViewSet(viewsets.ModelViewSet):
    queryset = Announcement.objects.all()
    serializer_class = AnnouncementSerializer


class LibraryEventViewSet(viewsets.ModelViewSet):
    queryset = LibraryEvent.objects.all()
    serializer_class = LibraryEventSerializer


class BookRequestViewSet(viewsets.ModelViewSet):
    queryset = BookRequest.objects.select_related("member")
    serializer_class = BookRequestSerializer
