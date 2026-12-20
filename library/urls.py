from django.urls import path
from . import views

urlpatterns = [
    path("", views.home, name="home"),

    path("books/", views.book_list, name="book_list"),
    path("books/add/", views.BookCreateView.as_view(), name="book_create"),
    path("books/<int:pk>/", views.book_detail, name="book_detail"),
    path("books/<int:pk>/edit/", views.BookUpdateView.as_view(), name="book_update"),
    path("books/<int:pk>/delete/", views.BookDeleteView.as_view(), name="book_delete"),

    path("authors/", views.AuthorListView.as_view(), name="author_list"),
    path("authors/<int:pk>/", views.AuthorDetailView.as_view(), name="author_detail"),

    path("categories/", views.CategoryListView.as_view(), name="category_list"),

    path("members/", views.MemberListView.as_view(), name="member_list"),
    path("members/add/", views.MemberCreateView.as_view(), name="member_create"),

    path("borrows/", views.BorrowListView.as_view(), name="borrow_list"),
    path("borrows/add/", views.borrow_create, name="borrow_create"),
    path("borrows/<int:pk>/return/", views.return_book, name="return_book"),
]
