import re
import secrets

from flask import Blueprint, abort, flash, g, redirect, render_template, request, session, url_for

from db import db
from helpers import cart_summary, login_required, now, oid, restore_stock

bp = Blueprint("orders", __name__)

PAYMENT_METHODS = {
    "cod": "Cash on delivery",
    "online": "UPI / Card (demo — no real charge)",
}
ADDRESS_FIELDS = ["full_name", "phone", "line1", "line2", "city", "state", "pincode"]


def _read_address(form):
    address = {f: form.get(f, "").strip()[:120] for f in ADDRESS_FIELDS}
    if any(not address[f] for f in ADDRESS_FIELDS if f != "line2"):
        return address, "Please fill in all the delivery address fields."
    if not re.fullmatch(r"[6-9]\d{9}", address["phone"]):
        return address, "Enter a valid 10-digit mobile number."
    if not re.fullmatch(r"[1-9]\d{5}", address["pincode"]):
        return address, "Enter a valid 6-digit PIN code."
    return address, None


@bp.route("/checkout", methods=["GET", "POST"])
@login_required
def checkout():
    cart = cart_summary()
    if not cart["lines"]:
        flash("Your cart is empty.", "info")
        return redirect(url_for("cart.view"))

    saved = g.user.get("address") or {}
    address = {f: saved.get(f, "") for f in ADDRESS_FIELDS}
    address["full_name"] = address["full_name"] or g.user["name"]
    address["phone"] = address["phone"] or g.user.get("phone", "")
    payment = "cod"

    if request.method == "POST":
        address, error = _read_address(request.form)
        payment = request.form.get("payment", "cod")
        if payment not in PAYMENT_METHODS:
            error = error or "Choose a payment method."

        if error is None:
            # Reserve stock atomically, line by line; undo if any line can't be filled.
            reserved = []
            for line in cart["lines"]:
                result = db.products.update_one(
                    {"_id": line["product"]["_id"], "stock": {"$gte": line["qty"]}},
                    {"$inc": {"stock": -line["qty"]}},
                )
                if result.modified_count == 0:
                    for done in reserved:
                        db.products.update_one({"_id": done["product"]["_id"]},
                                               {"$inc": {"stock": done["qty"]}})
                    error = (f"Sorry, {line['product']['name']} no longer has enough stock. "
                             "Please update your cart.")
                    break
                reserved.append(line)

        if error is None:
            order = {
                "order_no": f"HD{now():%y%m%d}-{secrets.token_hex(3).upper()}",
                "user_id": g.user["_id"],
                "customer": {"name": g.user["name"], "email": g.user["email"]},
                "items": [{
                    "product_id": l["product"]["_id"],
                    "name": l["product"]["name"],
                    "price": l["product"]["price"],
                    "qty": l["qty"],
                    "art": l["product"].get("art"),
                    "tone": l["product"].get("tone"),
                    "image_url": l["product"].get("image_url", ""),
                } for l in cart["lines"]],
                "subtotal": cart["subtotal"],
                "shipping": cart["shipping"],
                "total": cart["total"],
                "address": address,
                "payment_method": payment,
                "payment_status": "Paid" if payment == "online" else "Pay on delivery",
                "status": "Placed",
                "created_at": now(),
            }
            result = db.orders.insert_one(order)
            if request.form.get("save_address"):
                db.users.update_one({"_id": g.user["_id"]}, {"$set": {"address": address}})
            session["cart"] = {}
            flash("Thank you! Your order has been placed.", "success")
            return redirect(url_for("orders.detail", order_id=result.inserted_id))

        flash(error, "error")
        if "stock" in error:
            return redirect(url_for("cart.view"))

    return render_template("checkout.html", cart=cart, address=address, payment=payment,
                           payment_methods=PAYMENT_METHODS)


@bp.route("/orders")
@login_required
def list_orders():
    orders = list(db.orders.find({"user_id": g.user["_id"]}).sort("created_at", -1))
    return render_template("orders.html", orders=orders)


def _own_order(order_id):
    order = db.orders.find_one({"_id": oid(order_id), "user_id": g.user["_id"]})
    if order is None:
        abort(404)
    return order


@bp.route("/orders/<order_id>")
@login_required
def detail(order_id):
    return render_template("order_detail.html", order=_own_order(order_id),
                           payment_methods=PAYMENT_METHODS)


@bp.route("/orders/<order_id>/cancel", methods=["POST"])
@login_required
def cancel(order_id):
    order = _own_order(order_id)
    # Conditional update so a concurrent status change can't be overwritten.
    result = db.orders.update_one(
        {"_id": order["_id"], "status": {"$in": ["Placed", "Processing"]}},
        {"$set": {"status": "Cancelled", "cancelled_at": now()}},
    )
    if result.modified_count:
        restore_stock(order)
        flash("Your order has been cancelled.", "info")
    else:
        flash("This order can no longer be cancelled.", "error")
    return redirect(url_for("orders.detail", order_id=order["_id"]))
