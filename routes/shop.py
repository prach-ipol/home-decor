import re

from flask import Blueprint, render_template, request

from db import db
from helpers import oid
from flask import abort

bp = Blueprint("shop", __name__)

PER_PAGE = 12
SORTS = {
    "new": ("Newest", [("created_at", -1)]),
    "price_asc": ("Price: low to high", [("price", 1)]),
    "price_desc": ("Price: high to low", [("price", -1)]),
}


@bp.route("/")
def home():
    featured = list(db.products.find({"featured": True}).sort("created_at", -1).limit(4))
    latest = list(db.products.find().sort("created_at", -1).limit(8))
    categories = []
    for name in sorted(db.products.distinct("category")):
        sample = db.products.find_one({"category": name})
        categories.append({"name": name, "sample": sample,
                           "count": db.products.count_documents({"category": name})})
    return render_template("home.html", featured=featured, latest=latest, categories=categories)


@bp.route("/products")
def products():
    category = request.args.get("category", "").strip()
    q = request.args.get("q", "").strip()[:60]
    sort = request.args.get("sort", "new")
    if sort not in SORTS:
        sort = "new"
    try:
        page = max(1, int(request.args.get("page", 1)))
    except ValueError:
        page = 1

    query = {}
    if category:
        query["category"] = category
    if q:
        pattern = {"$regex": re.escape(q), "$options": "i"}
        query["$or"] = [{"name": pattern}, {"description": pattern}, {"category": pattern}]

    total = db.products.count_documents(query)
    pages = max(1, -(-total // PER_PAGE))
    page = min(page, pages)
    items = list(db.products.find(query).sort(SORTS[sort][1])
                 .skip((page - 1) * PER_PAGE).limit(PER_PAGE))
    return render_template("products.html", items=items, total=total, page=page, pages=pages,
                           category=category, q=q, sort=sort, sorts=SORTS)


@bp.route("/product/<product_id>")
def product_detail(product_id):
    product = db.products.find_one({"_id": oid(product_id)})
    if product is None:
        abort(404)
    related = list(db.products.find({"category": product["category"],
                                     "_id": {"$ne": product["_id"]}}).limit(4))
    return render_template("product_detail.html", product=product, related=related)
