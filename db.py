from pymongo import ASCENDING, DESCENDING, MongoClient

from config import Config

client = MongoClient(Config.MONGO_URI, serverSelectionTimeoutMS=3000)
db = client[Config.MONGO_DB]


def ensure_indexes():
    db.users.create_index([("email", ASCENDING)], unique=True)
    db.products.create_index([("category", ASCENDING)])
    db.products.create_index([("created_at", DESCENDING)])
    db.orders.create_index([("user_id", ASCENDING), ("created_at", DESCENDING)])
    db.orders.create_index([("order_no", ASCENDING)], unique=True)
