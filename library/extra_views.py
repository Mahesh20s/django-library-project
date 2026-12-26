"""Contact page and Razorpay payment for fines."""
import base64
import hashlib
import hmac
import json
from urllib.request import Request, urlopen

from django import forms
from django.conf import settings
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.db.models import Count, Sum
from django.db.models import F
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.http import require_POST

from .models import Book, BookOrder, BuyPage, ContactMessage, Fine, Member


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


def create_order(amount, receipt):
    """Ask Razorpay for an order. The amount is in paise and comes from our database."""
    keys = f"{settings.RAZORPAY_KEY_ID}:{settings.RAZORPAY_KEY_SECRET}".encode()
    body = {"amount": int(amount * 100), "currency": "INR", "receipt": receipt}
    req = Request("https://api.razorpay.com/v1/orders", data=json.dumps(body).encode(), headers={
        "Authorization": "Basic " + base64.b64encode(keys).decode(), "Content-Type": "application/json"})
    with urlopen(req, timeout=15) as response:
        return json.load(response)["id"]


@login_required
def checkout(request, pk):
    fine = get_object_or_404(Fine, pk=pk, paid=False)
    if not (request.user.is_staff or fine.borrow.member.user_id == request.user.pk):
        raise PermissionDenied
    if not (settings.RAZORPAY_KEY_ID and settings.RAZORPAY_KEY_SECRET):
        messages.error(request, "Online payment is not set up yet.")
        return redirect(home_for_fines(request))
    if not fine.razorpay_order_id:
        try:
            fine.razorpay_order_id = create_order(fine.amount, f"fine-{fine.pk}")
        except OSError:
            messages.error(request, "Could not reach the payment service. Please try again.")
            return redirect(home_for_fines(request))
        fine.save(update_fields=["razorpay_order_id"])
    return render(request, "library/checkout.html", {
        "key_id": settings.RAZORPAY_KEY_ID, "order_id": fine.razorpay_order_id, "amount": fine.amount,
        "detail": f"Fine for {fine.borrow.book.title}", "verify_url": reverse("verify_payment", args=[fine.pk])})


def genuine(request, order_id):
    """True only if Razorpay signed this payment for this order."""
    secret = settings.RAZORPAY_KEY_SECRET
    text = f"{order_id}|{request.POST.get('razorpay_payment_id', '')}"
    expected = hmac.new(secret.encode(), text.encode(), hashlib.sha256).hexdigest()
    signature = request.POST.get("razorpay_signature", "")
    return bool(secret and order_id) and hmac.compare_digest(expected.encode(), signature.encode())


@require_POST
def verify_payment(request, pk):
    """Mark the fine paid only if Razorpay's signature is genuine."""
    fine = get_object_or_404(Fine, pk=pk, paid=False)
    payment_id = request.POST.get("razorpay_payment_id", "")
    if genuine(request, fine.razorpay_order_id):
        fine.paid = True
        fine.razorpay_payment_id = payment_id
        fine.save(update_fields=["paid", "razorpay_payment_id"])
        messages.success(request, "Payment received. Thank you.")
    else:
        messages.error(request, "Payment could not be verified.")
    return redirect(home_for_fines(request))


class OrderForm(forms.ModelForm):
    class Meta:
        model = BookOrder
        fields = ["quantity", "name", "email", "phone", "address", "city", "state", "pincode"]


def buy_book(request, pk):
    book = get_object_or_404(Book, pk=pk)
    charges = BuyPage.objects.first() or BuyPage()
    order = BookOrder(book=book, book_price=book.price, delivery_charge=charges.delivery_charge)
    form = OrderForm(request.POST or None, instance=order)
    if form.is_valid():
        if form.cleaned_data["quantity"] > book.copies_available:
            form.add_error("quantity", f"Only {book.copies_available} in stock.")
        else:
            return redirect("order", token=form.save().token)
    return render(request, "library/buy.html", {"form": form, "book": book})


def order_page(request, token):
    order = get_object_or_404(BookOrder, token=token)
    ready = bool(settings.RAZORPAY_KEY_ID and settings.RAZORPAY_KEY_SECRET)
    if not order.paid and ready and not order.razorpay_order_id:
        try:
            order.razorpay_order_id = create_order(order.amount, f"book-{order.pk}")
            order.save(update_fields=["razorpay_order_id"])
        except OSError:
            messages.error(request, "Could not reach the payment service. Refresh to try again.")
    return render(request, "library/checkout.html", {
        "order": order, "paid": order.paid, "amount": order.amount,
        "detail": f"{order.book.title} x {order.quantity}, including Rs.{order.delivery_charge} delivery",
        "key_id": settings.RAZORPAY_KEY_ID, "order_id": order.razorpay_order_id if ready else "",
        "verify_url": reverse("verify_order", args=[order.token])})


@require_POST
def verify_order(request, token):
    order = get_object_or_404(BookOrder, token=token)
    if not genuine(request, order.razorpay_order_id):
        messages.error(request, "Payment could not be verified.")
    # update() on unpaid rows only, so stock is reduced once even if sent twice
    elif BookOrder.objects.filter(pk=order.pk, paid=False).update(
            paid=True, razorpay_payment_id=request.POST["razorpay_payment_id"]):
        Book.objects.filter(pk=order.book_id, copies_available__gte=order.quantity).update(copies_available=F("copies_available") - order.quantity)
        messages.success(request, "Payment received. Your order is placed.")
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
