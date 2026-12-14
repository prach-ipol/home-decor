from flask import Blueprint, flash, g, redirect, render_template, request, session, url_for
from pymongo.errors import DuplicateKeyError
from werkzeug.security import check_password_hash, generate_password_hash

from db import db
from helpers import EMAIL_RE, now, safe_next, start_session

bp = Blueprint("auth", __name__)


@bp.route("/register", methods=["GET", "POST"])
def register():
    if g.user:
        return redirect(url_for("shop.home"))
    form = {"name": "", "email": ""}
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        confirm = request.form.get("confirm", "")
        form = {"name": name, "email": email}

        error = None
        if len(name) < 2 or len(name) > 80:
            error = "Please enter your full name."
        elif not EMAIL_RE.match(email) or len(email) > 254:
            error = "Please enter a valid email address."
        elif len(password) < 8:
            error = "Password must be at least 8 characters."
        elif password != confirm:
            error = "The two passwords don't match."

        if error is None:
            try:
                result = db.users.insert_one({
                    "name": name,
                    "email": email,
                    "password_hash": generate_password_hash(password),
                    "role": "customer",
                    "phone": "",
                    "address": {},
                    "created_at": now(),
                })
            except DuplicateKeyError:
                error = "An account with that email already exists. Try signing in."
            else:
                start_session({"_id": result.inserted_id})
                flash(f"Welcome to Home Deckor, {name.split()[0]}!", "success")
                return redirect(safe_next(request.args.get("next"), url_for("shop.home")))
        flash(error, "error")
    return render_template("auth/register.html", form=form)


@bp.route("/login", methods=["GET", "POST"])
def login():
    if g.user:
        return redirect(url_for("shop.home"))
    email = ""
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        user = db.users.find_one({"email": email})
        if user and check_password_hash(user["password_hash"], password):
            start_session(user)
            flash(f"Welcome back, {user['name'].split()[0]}.", "success")
            return redirect(safe_next(request.args.get("next"), url_for("shop.home")))
        flash("Incorrect email or password.", "error")
    return render_template("auth/login.html", email=email)


@bp.route("/logout", methods=["POST"])
def logout():
    was_admin = g.user and g.user.get("role") == "admin" and request.form.get("from") == "admin"
    session.clear()
    flash("You've been signed out.", "info")
    return redirect(url_for("admin.login" if was_admin else "shop.home"))
