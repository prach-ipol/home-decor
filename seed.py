"""Load sample products and create the admin account.

    python seed.py

Safe to run again: products are matched by name, and an existing admin is left untouched.
Set ADMIN_EMAIL / ADMIN_PASSWORD in the environment to choose the admin credentials.
"""
import os
from datetime import timedelta

from werkzeug.security import generate_password_hash

from db import db, ensure_indexes
from helpers import now

# name, category, price, mrp, stock, art, tone, featured, description
PRODUCTS = [
    ("Arc Brass Table Lamp", "Lighting", 3499, 4299, 14, "lamp", "sand", True,
     "A hand-spun brass base with a natural linen shade. Casts a warm, low glow that suits bedside tables and reading corners."),
    ("Linen Drum Floor Lamp", "Lighting", 6999, 8499, 6, "lamp", "sage", False,
     "A slim powder-coated stem and an oversized linen drum shade. Foot switch on the cord; takes a standard E27 bulb."),
    ("Rattan Pendant Shade", "Lighting", 2799, None, 9, "lamp", "clay", False,
     "Woven by hand from natural rattan, it throws soft patterned light across the ceiling. Cord set not included."),
    ("Speckled Stoneware Vase", "Vases & Planters", 1499, 1899, 22, "vase", "mist", True,
     "Wheel-thrown stoneware in a matte speckled glaze. Watertight, 24 cm tall — sized for a generous bunch of stems."),
    ("Terracotta Bud Vase Set", "Vases & Planters", 899, None, 30, "vase", "clay", False,
     "Three small unglazed terracotta vases in graduated heights, made for single stems and dried grasses."),
    ("Fluted Ceramic Planter", "Vases & Planters", 1299, 1599, 4, "plant", "sage", False,
     "A ribbed ceramic planter with a drainage hole and matching saucer. Fits a 15 cm nursery pot."),
    ("Hanging Jute Planter", "Vases & Planters", 749, None, 18, "plant", "sand", False,
     "Braided jute hanger with a lined cotton basket. Holds pots up to 14 cm; hook not included."),
    ("Washed Linen Cushion", "Cushions & Throws", 1199, 1499, 40, "cushion", "blush", True,
     "Stone-washed pure linen with a hidden zip, 45 × 45 cm. Comes with a feather-fibre insert."),
    ("Block Print Cushion Pair", "Cushions & Throws", 1799, None, 16, "cushion", "clay", False,
     "Two cotton covers hand block-printed in Jaipur. Slight variations in the print are part of the craft."),
    ("Chunky Knit Throw", "Cushions & Throws", 2999, 3799, 8, "rug", "mist", False,
     "A heavyweight cotton knit throw, 130 × 170 cm. Machine washable on a gentle cycle."),
    ("Botanical Line Print", "Wall Art", 1999, None, 12, "frame", "sage", False,
     "A fine-line botanical study, printed on 250 gsm textured paper and framed in solid oak. 40 × 50 cm."),
    ("Abstract Canvas Duo", "Wall Art", 4499, 5499, 5, "frame", "ink", True,
     "Two stretched canvases in earthy abstract forms, designed to hang as a pair. Each 50 × 70 cm, ready to hang."),
    ("Handwoven Jute Rug", "Rugs", 5499, 6999, 7, "rug", "sand", False,
     "Flat-woven natural jute with a bound cotton edge, 120 × 180 cm. Hard-wearing enough for hallways."),
    ("Cotton Dhurrie Runner", "Rugs", 2299, None, 11, "rug", "clay", False,
     "A reversible cotton dhurrie in a muted stripe, 60 × 200 cm. Ideal beside a bed or along a corridor."),
    ("Soy Wax Candle — Fig & Cedar", "Candles & Fragrance", 799, 999, 50, "candle", "blush", False,
     "Hand-poured soy wax in a reusable amber glass. Burns for about 40 hours with notes of green fig and cedarwood."),
    ("Ribbed Pillar Candle Trio", "Candles & Fragrance", 649, None, 3, "candle", "sand", False,
     "Three unscented ribbed pillar candles in ivory, in three heights. Burn on a heatproof plate."),
    ("Oak Wall Clock", "Clocks & Mirrors", 2499, 2999, 10, "clock", "mist", False,
     "A solid oak face with brass hands and a silent sweep movement. 30 cm across; takes one AA battery."),
    ("Arched Brass Mirror", "Clocks & Mirrors", 7499, 8999, 4, "mirror", "ink", False,
     "A full arch in a slim brushed-brass frame, 60 × 90 cm. Hangs portrait from two concealed fixings."),
]


def seed_products():
    added = 0
    for i, (name, category, price, mrp, stock, art, tone, featured, description) in enumerate(PRODUCTS):
        result = db.products.update_one(
            {"name": name},
            {"$setOnInsert": {
                "name": name, "category": category, "price": price, "mrp": mrp, "stock": stock,
                "art": art, "tone": tone, "featured": featured, "description": description,
                "image_url": "", "created_at": now() - timedelta(minutes=i),
            }},
            upsert=True,
        )
        added += bool(result.upserted_id)
    print(f"Products: {added} added, {len(PRODUCTS) - added} already present.")


def seed_admin():
    email = os.environ.get("ADMIN_EMAIL", "admin@homedeckor.com").lower()
    password = os.environ.get("ADMIN_PASSWORD", "Admin@12345")
    if db.users.find_one({"email": email}):
        print(f"Admin: {email} already exists, left unchanged.")
        return
    db.users.insert_one({
        "name": "Store Admin", "email": email,
        "password_hash": generate_password_hash(password),
        "role": "admin", "phone": "", "address": {}, "created_at": now(),
    })
    print(f"Admin: created {email} with password {password}")
    if "ADMIN_PASSWORD" not in os.environ:
        print("       This is the default password — change it before putting the site online.")


if __name__ == "__main__":
    ensure_indexes()
    seed_products()
    seed_admin()
