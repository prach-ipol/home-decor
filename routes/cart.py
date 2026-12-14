from flask import Blueprint, abort, flash, redirect, render_template, request, session, url_for

from db import db
from helpers import MAX_QTY, cart_summary, oid, safe_next

bp = Blueprint("cart", __name__, url_prefix="/cart")


def _qty(default=1):
    try:
        return int(request.form.get("qty", default))
    except ValueError:
        return default


@bp.route("/")
def view():
    return render_template("cart.html", cart=cart_summary())


@bp.route("/add/<product_id>", methods=["POST"])
def add(product_id):
    product = db.products.find_one({"_id": oid(product_id)})
    if product is None:
        abort(404)
    cart = session.setdefault("cart", {})
    key = str(product["_id"])
    limit = min(MAX_QTY, product["stock"])
    wanted = cart.get(key, 0) + max(1, _qty())

    if limit <= 0:
        flash(f"Sorry, {product['name']} is out of stock.", "error")
    else:
        cart[key] = min(wanted, limit)
        session.modified = True
        if wanted > limit:
            flash(f"Only {limit} of {product['name']} can be added — your cart has {limit}.", "info")
        else:
            flash(f"{product['name']} added to your cart.", "success")

    if request.form.get("buy_now"):
        return redirect(url_for("cart.view"))
    return redirect(safe_next(request.form.get("next"), url_for("cart.view")))


@bp.route("/update/<product_id>", methods=["POST"])
def update(product_id):
    cart = session.setdefault("cart", {})
    product = db.products.find_one({"_id": oid(product_id)})
    qty = _qty()
    if product is None or qty <= 0:
        cart.pop(product_id, None)
    elif product_id in cart:
        limit = min(MAX_QTY, product["stock"])
        if limit <= 0:
            cart.pop(product_id, None)
            flash(f"{product['name']} is out of stock and was removed.", "info")
        else:
            if qty > limit:
                flash(f"Only {limit} of {product['name']} available.", "info")
            cart[product_id] = min(qty, limit)
    session.modified = True
    return redirect(url_for("cart.view"))


@bp.route("/remove/<product_id>", methods=["POST"])
def remove(product_id):
    session.setdefault("cart", {}).pop(product_id, None)
    session.modified = True
    return redirect(url_for("cart.view"))
