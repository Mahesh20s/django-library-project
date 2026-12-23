from django.urls import path
from . import views

urlpatterns = [
    path("", views.home, name="home"),

    # books
    path("books/", views.book_list, name="book_list"),
    path("books/add/", views.BookCreateView.as_view(), name="book_create"),
    path("books/<int:pk>/", views.book_detail, name="book_detail"),
    path("books/<int:pk>/edit/", views.BookUpdateView.as_view(), name="book_update"),
    path("books/<int:pk>/delete/", views.BookDeleteView.as_view(), name="book_delete"),
    path("books/<int:pk>/reserve/", views.reserve_book, name="reserve_book"),

    # authors and categories
    path("authors/", views.AuthorListView.as_view(), name="author_list"),
    path("authors/<int:pk>/", views.AuthorDetailView.as_view(), name="author_detail"),
    path("categories/", views.CategoryListView.as_view(), name="category_list"),

    # members
    path("members/", views.MemberListView.as_view(), name="member_list"),
    path("members/add/", views.MemberCreateView.as_view(), name="member_create"),
    path("members/<int:pk>/", views.MemberDetailView.as_view(), name="member_detail"),

    # circulation
    path("borrows/", views.BorrowListView.as_view(), name="borrow_list"),
    path("borrows/add/", views.borrow_create, name="borrow_create"),
    path("borrows/<int:pk>/return/", views.return_book, name="return_book"),
    path("reservations/", views.ReservationListView.as_view(), name="reservation_list"),
    path("reservations/<int:pk>/cancel/", views.cancel_reservation, name="cancel_reservation"),
    path("fines/", views.FineListView.as_view(), name="fine_list"),
    path("fines/<int:pk>/pay/", views.pay_fine, name="pay_fine"),

    # community
    path("events/", views.EventListView.as_view(), name="event_list"),
    path("events/add/", views.EventCreateView.as_view(), name="event_create"),
    path("requests/", views.BookRequestListView.as_view(), name="request_list"),
    path("requests/add/", views.BookRequestCreateView.as_view(), name="request_create"),
]
