"""Contact page and a FAKE (demo) payment gateway. No real money is taken."""
import uuid

from django import forms
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.mail import send_mail
from django.core.exceptions import PermissionDenied
from django.db.models import Count, Sum
from django.db.models import F
from django.db import transaction
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.http import require_POST

from .forms import BorrowForm
from .shiprocket import check_pincode
from .views import return_book
from .models import Borrow, Reservation, default_due_date
from .models import Book, BookOrder, BuyText, ContactMessage, Fine, Member


class ContactForm(forms.ModelForm):
    class Meta:
        model = ContactMessage
        fields = ["name", "email", "mobile", "message"]


def contact(request):
    form = ContactForm(request.POST or None)
    if form.is_valid():
        form.save()
        messages.success(request, "Thank you, your message has been sent.")
        return redirect("contact")
    return render(request, "library/contact.html", {"form": form})


def home_for_fines(request):
    return "fine_list" if request.user.is_staff else "my_account"


PAYMENT_METHODS = ("upi", "card", "netbanking")


def fake_payment_id(request):
    """A made-up payment id, or "" if no valid method was chosen."""
    method = request.POST.get("method")
    return f"fake_{method}_{uuid.uuid4().hex[:12]}" if method in PAYMENT_METHODS else ""


def get_own_fine(request, pk):
    fine = get_object_or_404(Fine, pk=pk, paid=False)
    if not (request.user.is_staff or fine.borrow.member.user_id == request.user.pk):
        raise PermissionDenied
    return fine


@login_required
def checkout(request, pk):
    fine = get_own_fine(request, pk)
    return render(request, "library/checkout.html", {
        "amount": fine.amount, "detail": f"Fine for {fine.borrow.book.title}",
        "verify_url": reverse("verify_payment", args=[fine.pk])})


@require_POST
@login_required
def verify_payment(request, pk):
    """Demo only: mark the fine paid once a payment method is chosen."""
    fine = get_own_fine(request, pk)
    payment_id = fake_payment_id(request)
    if not payment_id:
        messages.error(request, "Payment could not be verified.")
        return redirect("checkout", pk=fine.pk)
    fine.paid = True
    fine.razorpay_payment_id = payment_id      # old field name, reused for the fake id
    fine.save(update_fields=["paid", "razorpay_payment_id"])
    messages.success(request, "Payment received. Thank you.")
    return redirect(home_for_fines(request))


def delivery_check(request):
    return JsonResponse(check_pincode(request.GET.get("pin", "")))


class OrderForm(forms.ModelForm):
    class Meta:
        model = BookOrder
        fields = ["quantity", "name", "email", "phone", "address", "city", "state", "pincode"]


def buy_book(request, pk):
    book = get_object_or_404(Book, pk=pk)
    charges = BuyText.objects.first() or BuyText()
    order = BookOrder(book=book, book_price=book.price, delivery_charge=charges.delivery_charge)
    form = OrderForm(request.POST or None, instance=order)
    if form.is_valid():
        if form.cleaned_data["quantity"] > book.copies_available:
            form.add_error("quantity", f"Only {book.copies_available} in stock.")
        else:
            delivery = check_pincode(form.cleaned_data["pincode"], form.cleaned_data["quantity"])
            if delivery["ok"] is False:
                form.add_error("pincode", delivery["message"])
            else:
                return redirect("order", token=form.save().token)
    return render(request, "library/buy.html", {"form": form, "book": book})


def order_page(request, token):
    order = get_object_or_404(BookOrder, token=token)
    return render(request, "library/checkout.html", {
        "order": order, "paid": order.paid, "amount": order.amount,
        "detail": f"{order.book.title} x {order.quantity}, including Rs.{order.delivery_charge} delivery",
        "verify_url": reverse("verify_order", args=[order.token])})


@require_POST
def verify_order(request, token):
    order = get_object_or_404(BookOrder, token=token)
    payment_id = fake_payment_id(request)
    if not payment_id:
        messages.error(request, "Payment could not be verified.")
    elif not order.paid:
        with transaction.atomic():
            # both updates are conditional, so stock can't go below zero or be reduced twice
            in_stock = Book.objects.filter(pk=order.book_id, copies_available__gte=order.quantity).update(
                copies_available=F("copies_available") - order.quantity)
            placed = in_stock and BookOrder.objects.filter(pk=order.pk, paid=False).update(
                paid=True, razorpay_payment_id=payment_id)
            if not placed:
                transaction.set_rollback(True)
        if placed:
            send_mail(f"Order {order.pk} confirmed",
                      f"Hello {order.name}, we received your order for {order.book.title} x {order.quantity}. "
                      f"Total: Rs.{order.amount}. Track it here: "
                      f"{request.build_absolute_uri(reverse('order', args=[order.token]))}",
                      None, [order.email], fail_silently=True)
            messages.success(request, "Payment received. Your order is placed.")
        elif not in_stock:
            messages.error(request, "Sorry, this book just went out of stock. Your order was not placed.")
    return redirect("order", token=order.token)


@login_required
def my_account(request):
    member = Member.objects.filter(user=request.user).first()
    orders = BookOrder.objects.filter(email__iexact=member.email, paid=True) if member else []
    return render(request, "library/my_account.html", {"member": member, "orders": orders})


@login_required
def reports(request):
    if not request.user.is_staff:
        raise PermissionDenied
    sold = BookOrder.objects.filter(paid=True)
    return render(request, "library/reports.html", {
        "popular": Book.objects.annotate(times=Count("borrows")).filter(times__gt=0).order_by("-times")[:5],
        "copies_sold": sold.aggregate(n=Sum("quantity"))["n"] or 0,
        "sales": sum(order.amount for order in sold)})


@login_required
def scan(request):
    """A USB barcode scanner types the ISBN into the box, like a keyboard."""
    if not request.user.is_staff:
        raise PermissionDenied
    if request.method == "POST":
        isbn = request.POST.get("isbn", "").strip().replace("-", "")
        member = Member.objects.filter(pk=request.POST.get("member") or None).first()
        book = next((b for b in Book.objects.all() if b.isbn.replace("-", "") == isbn), None)
        if not (book and member):
            messages.error(request, "Book or member not found.")
        elif request.POST.get("action") == "return":
            borrow = Borrow.objects.filter(book=book, member=member, returned_date=None).first()
            if borrow:
                return return_book(request, borrow.pk)      # same rules and fines as usual
            messages.error(request, "This member does not have this book.")
        else:
            form = BorrowForm({"book": book.pk, "member": member.pk, "due_date": default_due_date()})
            if form.is_valid():
                form.save()
                Book.objects.filter(pk=book.pk).update(copies_available=F("copies_available") - 1)
                Reservation.objects.filter(book=book, member=member, status="active").update(status="fulfilled")
                messages.success(request, "Book issued.")
            else:
                messages.error(request, "No copies of this book are available.")
        return redirect("scan")
    return render(request, "library/scan.html", {"members": Member.objects.order_by("name")})
