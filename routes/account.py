import re

from flask import Blueprint, flash, g, redirect, render_template, request, url_for
from werkzeug.security import check_password_hash, generate_password_hash

from db import db
from helpers import login_required
from routes.orders import ADDRESS_FIELDS

bp = Blueprint("account", __name__, url_prefix="/profile")


@bp.route("/")
@login_required
def profile():
    order_count = db.orders.count_documents({"user_id": g.user["_id"]})
    spent = next(db.orders.aggregate([
        {"$match": {"user_id": g.user["_id"], "status": {"$ne": "Cancelled"}}},
        {"$group": {"_id": None, "total": {"$sum": "$total"}}},
    ]), {"total": 0})["total"]
    recent = list(db.orders.find({"user_id": g.user["_id"]}).sort("created_at", -1).limit(3))
    return render_template("profile.html", order_count=order_count, spent=spent, recent=recent)


@bp.route("/update", methods=["POST"])
@login_required
def update():
    name = request.form.get("name", "").strip()
    phone = request.form.get("phone", "").strip()
    address = {f: request.form.get(f, "").strip()[:120] for f in ADDRESS_FIELDS
               if f not in ("full_name", "phone")}
    address["full_name"] = name
    address["phone"] = phone

    if len(name) < 2 or len(name) > 80:
        flash("Please enter your full name.", "error")
    elif phone and not re.fullmatch(r"[6-9]\d{9}", phone):
        flash("Enter a valid 10-digit mobile number.", "error")
    elif address["pincode"] and not re.fullmatch(r"[1-9]\d{5}", address["pincode"]):
        flash("Enter a valid 6-digit PIN code.", "error")
    else:
        db.users.update_one({"_id": g.user["_id"]},
                            {"$set": {"name": name, "phone": phone, "address": address}})
        flash("Profile updated.", "success")
    return redirect(url_for("account.profile"))


@bp.route("/password", methods=["POST"])
@login_required
def password():
    current = request.form.get("current", "")
    new = request.form.get("new", "")
    confirm = request.form.get("confirm", "")
    if not check_password_hash(g.user["password_hash"], current):
        flash("Your current password is incorrect.", "error")
    elif len(new) < 8:
        flash("New password must be at least 8 characters.", "error")
    elif new != confirm:
        flash("The two new passwords don't match.", "error")
    else:
        db.users.update_one({"_id": g.user["_id"]},
                            {"$set": {"password_hash": generate_password_hash(new)}})
        flash("Password changed.", "success")
    return redirect(url_for("account.profile"))
