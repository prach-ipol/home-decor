import hmac
import os

from bson import ObjectId
from flask import Flask, abort, g, render_template, request, session
from pymongo.errors import PyMongoError

import helpers
from config import Config
from db import db, ensure_indexes
from routes.account import bp as account_bp
from routes.admin import bp as admin_bp
from routes.auth import bp as auth_bp
from routes.cart import bp as cart_bp
from routes.orders import bp as orders_bp
from routes.shop import bp as shop_bp


def create_app():
    app = Flask(__name__)
    app.config.from_object(Config)

    app.jinja_env.filters["inr"] = helpers.inr
    app.jinja_env.filters["nice_date"] = helpers.nice_date

    for bp in (shop_bp, auth_bp, cart_bp, orders_bp, account_bp, admin_bp):
        app.register_blueprint(bp)

    @app.before_request
    def load_user_and_check_csrf():
        g.user = None
        if request.endpoint == "static":
            return
        user_id = session.get("user_id")
        if user_id and ObjectId.is_valid(user_id):
            g.user = db.users.find_one({"_id": ObjectId(user_id)})
            if g.user is None:
                session.pop("user_id", None)
        if request.method == "POST":
            token = session.get("_csrf", "")
            sent = request.form.get("_csrf", "")
            if not token or not hmac.compare_digest(token, sent):
                abort(400, "Your session expired. Please go back, refresh the page and try again.")

    @app.context_processor
    def inject_globals():
        return {
            "current_user": g.get("user"),
            "csrf_token": helpers.csrf_token,
            "cart_count": helpers.cart_count(),
            "nav_categories": sorted(db.products.distinct("category")),
            "FREE_SHIPPING_ABOVE": helpers.FREE_SHIPPING_ABOVE,
        }

    @app.errorhandler(400)
    @app.errorhandler(404)
    def http_error(err):
        titles = {400: "That request didn't go through", 404: "We couldn't find that page"}
        return render_template("error.html", code=err.code, title=titles[err.code],
                               detail=err.description if err.code == 400 else None), err.code

    @app.errorhandler(PyMongoError)
    def db_error(err):
        app.logger.exception("Database error")
        return ("<h1>Database unavailable</h1><p>Could not reach MongoDB. "
                "Check that it is running and that MONGO_URI is correct.</p>"), 503

    try:
        ensure_indexes()
    except PyMongoError:
        app.logger.warning("MongoDB not reachable at startup; indexes not created.")

    return app


app = create_app()

if __name__ == "__main__":
    app.run(host="127.0.0.1", port=int(os.environ.get("PORT", 5000)),
            debug=os.environ.get("FLASK_DEBUG") == "1")
