from django.urls import path, include
from rest_framework.routers import DefaultRouter
from . import api_views

# The router builds all the URLs for us:
#   /api/books/  /api/books/1/  /api/authors/  ... etc.
router = DefaultRouter()
router.register("categories", api_views.CategoryViewSet)
router.register("authors", api_views.AuthorViewSet)
router.register("publishers", api_views.PublisherViewSet)
router.register("books", api_views.BookViewSet)
router.register("members", api_views.MemberViewSet)
router.register("borrows", api_views.BorrowViewSet)
router.register("reviews", api_views.ReviewViewSet)
router.register("fines", api_views.FineViewSet)
router.register("reservations", api_views.ReservationViewSet)
router.register("announcements", api_views.AnnouncementViewSet)
router.register("events", api_views.LibraryEventViewSet)
router.register("book-requests", api_views.BookRequestViewSet)

urlpatterns = [path("", include(router.urls))]
