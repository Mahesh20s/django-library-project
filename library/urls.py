from django.contrib.auth import views as auth_views
from django.urls import path
from . import extra_views, views

urlpatterns = [
    path("scan/", extra_views.scan, name="scan"),
    path("my/", extra_views.my_account, name="my_account"),
    path("reports/", extra_views.reports, name="reports"),
    path("books/<int:pk>/buy/", extra_views.buy_book, name="buy_book"),
    path("orders/<uuid:token>/", extra_views.order_page, name="order"),
    path("orders/<uuid:token>/verify/", extra_views.verify_order, name="verify_order"),
    path("delivery-check/", extra_views.delivery_check, name="delivery_check"),
    path("contact/", extra_views.contact, name="contact"),
    path("fines/<int:pk>/checkout/", extra_views.checkout, name="checkout"),
    path("fines/<int:pk>/verify/", extra_views.verify_payment, name="verify_payment"),
    path("", views.home, name="home"),

    # staff login / logout (Django's built-in views, our own template)
    path("login/", auth_views.LoginView.as_view(template_name="library/login.html"), name="login"),
    path("logout/", auth_views.LogoutView.as_view(), name="logout"),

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

    # publishers and announcements
    path("publishers/", views.PublisherListView.as_view(), name="publisher_list"),
    path("publishers/add/", views.PublisherCreateView.as_view(), name="publisher_create"),
    path("publishers/<int:pk>/edit/", views.PublisherUpdateView.as_view(), name="publisher_update"),
    path("publishers/<int:pk>/delete/", views.PublisherDeleteView.as_view(), name="publisher_delete"),
    path("announcements/", views.AnnouncementListView.as_view(), name="announcement_list"),
    path("announcements/add/", views.AnnouncementCreateView.as_view(), name="announcement_create"),
    path("announcements/<int:pk>/edit/", views.AnnouncementUpdateView.as_view(), name="announcement_update"),
    path("announcements/<int:pk>/delete/", views.AnnouncementDeleteView.as_view(), name="announcement_delete"),

    # members
    path("members/", views.MemberListView.as_view(), name="member_list"),
    path("members/add/", views.MemberCreateView.as_view(), name="member_create"),
    path("members/<int:pk>/", views.MemberDetailView.as_view(), name="member_detail"),
    path("members/<int:pk>/edit/", views.MemberUpdateView.as_view(), name="member_update"),
    path("members/<int:pk>/delete/", views.MemberDeleteView.as_view(), name="member_delete"),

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
    path("events/<int:pk>/edit/", views.EventUpdateView.as_view(), name="event_update"),
    path("events/<int:pk>/delete/", views.EventDeleteView.as_view(), name="event_delete"),
    path("requests/", views.BookRequestListView.as_view(), name="request_list"),
    path("requests/add/", views.BookRequestCreateView.as_view(), name="request_create"),
    path("requests/<int:pk>/edit/", views.BookRequestUpdateView.as_view(), name="request_update"),
    path("requests/<int:pk>/delete/", views.BookRequestDeleteView.as_view(), name="request_delete"),
]
