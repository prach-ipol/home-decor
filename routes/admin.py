from datetime import timedelta

from flask import Blueprint, abort, flash, g, redirect, render_template, request, url_for
from werkzeug.security import check_password_hash

from db import db
from helpers import ARTS, ORDER_STATUSES, TONES, admin_required, now, oid, restore_stock, start_session

bp = Blueprint("admin", __name__, url_prefix="/admin")

LOW_STOCK = 5


@bp.route("/login", methods=["GET", "POST"])
def login():
    if g.user and g.user.get("role") == "admin":
        return redirect(url_for("admin.dashboard"))
    email = ""
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        user = db.users.find_one({"email": email, "role": "admin"})
        if user and check_password_hash(user["password_hash"], request.form.get("password", "")):
            start_session(user)
            return redirect(url_for("admin.dashboard"))
        flash("Incorrect admin email or password.", "error")
    return render_template("admin/login.html", email=email)


@bp.route("/")
@admin_required
def dashboard():
    live = {"status": {"$ne": "Cancelled"}}
    revenue = next(db.orders.aggregate([
        {"$match": live}, {"$group": {"_id": None, "total": {"$sum": "$total"}}},
    ]), {"total": 0})["total"]

    week_ago = now() - timedelta(days=7)
    week = next(db.orders.aggregate([
        {"$match": {**live, "created_at": {"$gte": week_ago}}},
        {"$group": {"_id": None, "total": {"$sum": "$total"}, "count": {"$sum": 1}}},
    ]), {"total": 0, "count": 0})

    by_status = {row["_id"]: row["count"] for row in db.orders.aggregate([
        {"$group": {"_id": "$status", "count": {"$sum": 1}}},
    ])}
    top_products = list(db.orders.aggregate([
        {"$match": live}, {"$unwind": "$items"},
        {"$group": {"_id": "$items.name", "units": {"$sum": "$items.qty"},
                    "sales": {"$sum": {"$multiply": ["$items.qty", "$items.price"]}}}},
        {"$sort": {"units": -1}}, {"$limit": 5},
    ]))

    stats = {
        "revenue": revenue,
        "orders": db.orders.count_documents({}),
        "customers": db.users.count_documents({"role": "customer"}),
        "products": db.products.count_documents({}),
        "week_revenue": week["total"],
        "week_orders": week["count"],
        "open_orders": by_status.get("Placed", 0) + by_status.get("Processing", 0),
    }
    return render_template(
        "admin/dashboard.html", stats=stats, by_status=by_status, statuses=ORDER_STATUSES,
        top_products=top_products,
        recent=list(db.orders.find().sort("created_at", -1).limit(6)),
        low_stock=list(db.products.find({"stock": {"$lte": LOW_STOCK}}).sort("stock", 1).limit(8)),
    )


# ---------- products ----------

@bp.route("/products")
@admin_required
def products():
    return render_template("admin/products.html",
                           products=list(db.products.find().sort("created_at", -1)),
                           low_stock=LOW_STOCK)


def _read_product(form):
    def number(field, required=True):
        raw = form.get(field, "").strip()
        if not raw and not required:
            return None
        value = int(raw)
        if value < 0:
            raise ValueError
        return value

    data = {
        "name": form.get("name", "").strip()[:120],
        "category": form.get("category", "").strip()[:60],
        "description": form.get("description", "").strip()[:2000],
        "art": form.get("art") if form.get("art") in ARTS else ARTS[0],
        "tone": form.get("tone") if form.get("tone") in TONES else TONES[0],
        "image_url": form.get("image_url", "").strip()[:500],
        "featured": bool(form.get("featured")),
    }
    error = None
    try:
        data["price"] = number("price")
        data["mrp"] = number("mrp", required=False)
        data["stock"] = number("stock")
    except ValueError:
        error = "Price, MRP and stock must be whole numbers, zero or more."
    if not error and (not data["name"] or not data["category"]):
        error = "Name and category are required."
    if not error and data["image_url"] and not data["image_url"].startswith(("http://", "https://")):
        error = "Image URL must start with http:// or https://"
    return data, error


@bp.route("/products/new", methods=["GET", "POST"])
@bp.route("/products/<product_id>/edit", methods=["GET", "POST"])
@admin_required
def product_form(product_id=None):
    product = {}
    if product_id:
        product = db.products.find_one({"_id": oid(product_id)})
        if product is None:
            abort(404)

    if request.method == "POST":
        data, error = _read_product(request.form)
        if error:
            flash(error, "error")
            product = {**product, **request.form.to_dict(), "featured": data["featured"]}
        elif product_id:
            db.products.update_one({"_id": product["_id"]}, {"$set": data})
            flash(f"Saved {data['name']}.", "success")
            return redirect(url_for("admin.products"))
        else:
            db.products.insert_one({**data, "created_at": now()})
            flash(f"Added {data['name']}.", "success")
            return redirect(url_for("admin.products"))

    return render_template("admin/product_form.html", product=product, editing=bool(product_id),
                           arts=ARTS, tones=TONES,
                           categories=sorted(db.products.distinct("category")))


@bp.route("/products/<product_id>/delete", methods=["POST"])
@admin_required
def product_delete(product_id):
    product = db.products.find_one_and_delete({"_id": oid(product_id)})
    if product:
        flash(f"Deleted {product['name']}.", "info")
    return redirect(url_for("admin.products"))


# ---------- orders ----------

@bp.route("/orders")
@admin_required
def orders():
    status = request.args.get("status", "")
    query = {"status": status} if status in ORDER_STATUSES else {}
    return render_template("admin/orders.html", status=status, statuses=ORDER_STATUSES,
                           orders=list(db.orders.find(query).sort("created_at", -1).limit(200)))


@bp.route("/orders/<order_id>/status", methods=["POST"])
@admin_required
def order_status(order_id):
    new_status = request.form.get("status")
    if new_status not in ORDER_STATUSES:
        abort(400)
    order = db.orders.find_one({"_id": oid(order_id)})
    if order is None:
        abort(404)

    if order["status"] == new_status:
        pass
    elif order["status"] == "Cancelled":
        flash("A cancelled order can't be reopened — its stock was already returned.", "error")
    else:
        # Match on the status we read, so a concurrent change (e.g. customer cancel) wins cleanly.
        result = db.orders.update_one({"_id": order["_id"], "status": order["status"]},
                                      {"$set": {"status": new_status, "updated_at": now()}})
        if result.modified_count == 0:
            flash("That order was just changed by someone else. Please check it again.", "error")
        else:
            if new_status == "Cancelled":
                restore_stock(order)
            flash(f"Order {order['order_no']} marked {new_status}.", "success")
    return redirect(request.form.get("back") if request.form.get("back") in
                    (url_for("admin.dashboard"),) else url_for("admin.orders"))


# ---------- customers ----------

@bp.route("/customers")
@admin_required
def customers():
    totals = {row["_id"]: row for row in db.orders.aggregate([
        {"$match": {"status": {"$ne": "Cancelled"}}},
        {"$group": {"_id": "$user_id", "orders": {"$sum": 1}, "spent": {"$sum": "$total"}}},
    ])}
    users = list(db.users.find({}, {"password_hash": 0}).sort("created_at", -1).limit(500))
    return render_template("admin/customers.html", users=users, totals=totals)
