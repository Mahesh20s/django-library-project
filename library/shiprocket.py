"""Send a paid order to Shiprocket. Shiprocket has no test mode: these are real orders."""
import json
import os
from urllib.request import Request, urlopen

BASE = "https://apiv2.shiprocket.in/v1/external/"


def post(path, data, token=None):
    headers = {"Content-Type": "application/json"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    with urlopen(Request(BASE + path, data=json.dumps(data).encode(), headers=headers), timeout=20) as r:
        return json.load(r)


def send_order(order):
    """Returns Shiprocket's order id."""
    token = post("auth/login", {"email": os.environ["SHIPROCKET_EMAIL"],
                                "password": os.environ["SHIPROCKET_PASSWORD"]})["token"]
    first, _, last = order.name.partition(" ")
    result = post("orders/create/adhoc", {
        "order_id": f"LIB-{order.pk}", "order_date": order.created_at.strftime("%Y-%m-%d %H:%M"),
        "pickup_location": os.environ.get("SHIPROCKET_PICKUP", "Primary"),
        "billing_customer_name": first, "billing_last_name": last, "billing_address": order.address,
        "billing_city": order.city, "billing_state": order.state, "billing_pincode": order.pincode,
        "billing_country": "India", "billing_email": order.email, "billing_phone": order.phone,
        "shipping_is_billing": True, "payment_method": "Prepaid",
        "order_items": [{"name": order.book.title, "sku": f"BOOK-{order.book_id}",
                         "units": order.quantity, "selling_price": float(order.book_price)}],
        "shipping_charges": float(order.delivery_charge),
        "sub_total": float(order.book_price * order.quantity),
        # parcel size in cm and weight in kg: change to match your books
        "length": 22, "breadth": 16, "height": 3 * order.quantity, "weight": 0.5 * order.quantity,
    }, token)
    return str(result["order_id"])
