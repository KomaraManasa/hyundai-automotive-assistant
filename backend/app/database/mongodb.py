import certifi
from pymongo import MongoClient, ASCENDING, DESCENDING
from pymongo.database import Database
from pymongo.collection import Collection

from app.config import settings

_client: MongoClient | None = None


def get_client() -> MongoClient:
    """Return a singleton MongoClient connected to MongoDB Atlas."""
    global _client
    if _client is None:
        if not settings.MONGODB_URI:
            raise RuntimeError("MONGODB_URI is not configured in backend/.env")
        _client = MongoClient(
            settings.MONGODB_URI,
            tlsCAFile=certifi.where(),
            serverSelectionTimeoutMS=10000,
        )
    return _client


def get_db() -> Database:
    """Return the configured MongoDB database instance."""
    return get_client()[settings.MONGODB_DB_NAME]


def users_collection() -> Collection:
    return get_db()["users"]


def documents_collection() -> Collection:
    return get_db()["documents"]


def chat_sessions_collection() -> Collection:
    return get_db()["chat_sessions"]


def chat_messages_collection() -> Collection:
    return get_db()["chat_messages"]


def init_db() -> None:
    """Verify MongoDB connection and create required indexes."""
    client = get_client()
    client.admin.command("ping")

    users_collection().create_index([("email", ASCENDING)], unique=True)
    documents_collection().create_index([("user_id", ASCENDING), ("uploaded_at", DESCENDING)])
    chat_sessions_collection().create_index([("user_id", ASCENDING), ("updated_at", DESCENDING)])
    chat_messages_collection().create_index([("session_id", ASCENDING), ("created_at", ASCENDING)])


def close_db() -> None:
    """Close MongoDB client cleanly on shutdown."""
    global _client
    if _client is not None:
        _client.close()
        _client = None
