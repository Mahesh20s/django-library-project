"""Gives every template the editable text for the current page, as page_text."""
from . import models

PAGES = {
    "buy_book": models.BuyPage,
    "contact": models.ContactPage,
    "home": models.DashboardPage,
    "book_list": models.BookPage,
    "author_list": models.AuthorPage,
    "category_list": models.CategoryPage,
    "publisher_list": models.PublisherPage,
    "announcement_list": models.AnnouncementPage,
    "member_list": models.MemberPage,
    "borrow_list": models.BorrowPage,
    "borrow_create": models.IssueBookPage,
    "reservation_list": models.ReservationPage,
    "fine_list": models.FinePage,
    "event_list": models.EventPage,
    "request_list": models.BookRequestPage,
    "login": models.LoginPage,
}


def page_text(request):
    match = request.resolver_match
    model = PAGES.get(match.url_name) if match else None
    if model is None:
        return {}
    # use the saved row; if there is none, the model's default wording
    return {"page_text": model.objects.first() or model()}
