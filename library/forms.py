from django import forms
from .models import Book, Member, Borrow, Review


class BookForm(forms.ModelForm):
    class Meta:
        model = Book
        fields = ["title", "author", "category", "publisher", "isbn",
                  "price", "published_year", "copies_available", "description"]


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
            raise forms.ValidationError("No copies of this book are available right now.")
        return book


class ReviewForm(forms.ModelForm):
    class Meta:
        model = Review
        fields = ["member", "rating", "comment"]
