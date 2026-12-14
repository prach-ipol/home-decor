import re
import secrets
from datetime import datetime, timezone
from functools import wraps

from bson import ObjectId
from bson.errors import InvalidId
from flask import abort, flash, g, redirect, request, session, url_for

from db import db

FREE_SHIPPING_ABOVE = 1999
SHIPPING_FEE = 99
MAX_QTY = 10

ORDER_STATUSES = ["Placed", "Processing", "Shipped", "Delivered", "Cancelled"]
ARTS = ["lamp", "vase", "cushion", "frame", "plant", "rug", "candle", "clock", "mirror"]
TONES = ["sand", "sage", "clay", "mist", "blush", "ink"]

EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def now():
    return datetime.now(timezone.utc)


def oid(value):
    """Parse an ObjectId from a URL/form value, or 404."""
    try:
        return ObjectId(value)
    except (InvalidId, TypeError):
        abort(404)


def safe_next(target, fallback):
    """Only follow same-site relative redirects."""
    if target and target.startswith("/") and not target.startswith("//") and "\\" not in target:
        return target
    return fallback


def login_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if g.user is None:
            flash("Please sign in to continue.", "info")
            return redirect(url_for("auth.login", next=request.full_path.rstrip("?")))
        return view(*args, **kwargs)

    return wrapped


def admin_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if g.user is None or g.user.get("role") != "admin":
            return redirect(url_for("admin.login"))
        return view(*args, **kwargs)

    return wrapped


def csrf_token():
    if "_csrf" not in session:
        session["_csrf"] = secrets.token_hex(16)
    return session["_csrf"]


def start_session(user):
    """Log a user in: fresh session (keeps the cart) to avoid session fixation."""
    cart = session.get("cart", {})
    session.clear()
    session["user_id"] = str(user["_id"])
    session["cart"] = cart


# ---------- cart (stored in the signed session cookie) ----------

def cart_count():
    return sum(session.get("cart", {}).values())


def cart_summary():
    cart = session.get("cart", {})
    ids = [ObjectId(k) for k in cart if ObjectId.is_valid(k)]
    products = {str(p["_id"]): p for p in db.products.find({"_id": {"$in": ids}})}

    lines = []
    for pid, qty in list(cart.items()):
        product = products.get(pid)
        if product is None:  # product was deleted
            cart.pop(pid)
            session.modified = True
            continue
        lines.append({"product": product, "qty": qty, "total": product["price"] * qty})

    subtotal = sum(line["total"] for line in lines)
    shipping = 0 if (subtotal == 0 or subtotal >= FREE_SHIPPING_ABOVE) else SHIPPING_FEE
    return {
        "lines": lines,
        "subtotal": subtotal,
        "shipping": shipping,
        "total": subtotal + shipping,
        "free_shipping_gap": max(0, FREE_SHIPPING_ABOVE - subtotal),
    }


def restore_stock(order):
    for item in order["items"]:
        db.products.update_one({"_id": item["product_id"]}, {"$inc": {"stock": item["qty"]}})


# ---------- template filters ----------

def inr(value):
    """Format as rupees with Indian digit grouping: 123456 -> ₹1,23,456."""
    n = int(round(value or 0))
    s = str(abs(n))
    if len(s) > 3:
        head = re.sub(r"(\d)(?=(\d\d)+$)", r"\1,", s[:-3])
        s = f"{head},{s[-3:]}"
    return ("-" if n < 0 else "") + "₹" + s


def nice_date(value, fmt="%d %b %Y"):
    return value.strftime(fmt) if value else ""
