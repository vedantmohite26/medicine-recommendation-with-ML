"""
MongoDB Atlas connection helper.
Manages the database connection and provides access to collections.
"""

import os
from pymongo import MongoClient
from dotenv import load_dotenv

load_dotenv(override=True)

_client = None
_db = None


def get_client():
    """Get or create the MongoDB client (singleton)."""
    global _client
    if _client is None:
        uri = os.getenv("MONGO_URI")
        if not uri:
            raise RuntimeError(
                "MONGO_URI not set. Add your MongoDB Atlas connection string to backend/.env"
            )
        _client = MongoClient(uri)
    return _client


def get_db():
    """Get the medicine_db database instance."""
    global _db
    if _db is None:
        _db = get_client()["medicine_db"]
    return _db


def get_medicines_collection():
    """Get the medicines collection."""
    return get_db()["medicines"]


def get_users_collection():
    """Get the users collection."""
    return get_db()["users"]


def get_history_collection():
    """Get the symptom check history collection."""
    return get_db()["history"]


def ping():
    """Test the database connection."""
    try:
        get_client().admin.command("ping")
        return True
    except Exception as e:
        print(f"MongoDB connection failed: {e}")
        return False
