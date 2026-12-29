"""words.<template name> is that template's text model, filled in from the admin panel."""
from . import models

TEXT_MODELS = {
    "scan": models.ScanText,
    "announcement_list": models.AnnouncementListText,
    "author_detail": models.AuthorDetailText,
    "author_list": models.AuthorListText,
    "base": models.BaseText,
    "footer": models.FooterText,
    "book_card": models.BookCardText,
    "book_confirm_delete": models.BookConfirmDeleteText,
    "book_detail": models.BookDetailText,
    "book_form": models.BookFormText,
    "book_list": models.BookListText,
    "bookrequest_form": models.BookrequestFormText,
    "bookrequest_list": models.BookrequestListText,
    "borrow_form": models.BorrowFormText,
    "borrow_list": models.BorrowListText,
    "buy": models.BuyText,
    "category_list": models.CategoryListText,
    "checkout": models.CheckoutText,
    "confirm_delete": models.ConfirmDeleteText,
    "contact": models.ContactText,
    "event_form": models.EventFormText,
    "event_list": models.EventListText,
    "fine_list": models.FineListText,
    "home": models.HomeText,
    "login": models.LoginText,
    "member_detail": models.MemberDetailText,
    "member_form": models.MemberFormText,
    "member_list": models.MemberListText,
    "my_account": models.MyAccountText,
    "pagination": models.PaginationText,
    "publisher_list": models.PublisherListText,
    "reports": models.ReportsText,
    "reservation_list": models.ReservationListText,
    "simple_form": models.SimpleFormText,
}


class Words(dict):
    def __missing__(self, template):                 # load each row only when a template asks
        model = TEXT_MODELS[template]
        self[template] = model.objects.first() or model()
        return self[template]


def page_text(request):
    return {"words": Words()}
