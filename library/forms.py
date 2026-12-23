from django import forms
from .models import Book, Member, Borrow, Review, Reservation, LibraryEvent, BookRequest


class BookForm(forms.ModelForm):
    class Meta:
        model = Book
        fields = ["title", "author", "category", "publisher", "isbn", "price",
                  "published_year", "copies_available", "language", "description"]
        widgets = {"description": forms.Textarea(attrs={"rows": 4})}


class MemberForm(forms.ModelForm):
    class Meta:
        model = Member
        fields = ["name", "email", "phone"]


class BorrowForm(forms.ModelForm):
    class Meta:
        model = Borrow
        fields = ["book", "member", "due_date"]
        widgets = {"due_date": forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d")}

    def clean_book(self):
        book = self.cleaned_data["book"]
        if book.copies_available < 1:
            raise forms.ValidationError("No copies of this book are available right now. You can reserve it instead.")
        return book


class ReviewForm(forms.ModelForm):
    class Meta:
        model = Review
        fields = ["member", "rating", "comment"]
        widgets = {"comment": forms.Textarea(attrs={"rows": 3})}


class ReservationForm(forms.ModelForm):
    class Meta:
        model = Reservation
        fields = ["member"]


class EventForm(forms.ModelForm):
    event_date = forms.DateTimeField(
        widget=forms.DateTimeInput(attrs={"type": "datetime-local"}, format="%Y-%m-%dT%H:%M"),
        input_formats=["%Y-%m-%dT%H:%M"],
    )

    class Meta:
        model = LibraryEvent
        fields = ["title", "description", "event_date", "location"]
        widgets = {"description": forms.Textarea(attrs={"rows": 4})}


class BookRequestForm(forms.ModelForm):
    class Meta:
        model = BookRequest
        fields = ["member", "title", "author_name", "reason"]
        widgets = {"reason": forms.Textarea(attrs={"rows": 3})}
