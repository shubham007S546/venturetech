"""
DocuTrust – MongoDB async connection using Motor.
"""
from motor.motor_asyncio import AsyncIOMotorClient
from pymongo import IndexModel, ASCENDING, TEXT
from config import settings
import logging

logger = logging.getLogger(__name__)

client: AsyncIOMotorClient = None
db = None

# Collections
documents_col = None
sessions_col = None
users_col = None


async def connect_db():
    global client, db, documents_col, sessions_col, users_col
    try:
        client = AsyncIOMotorClient(settings.mongodb_uri, serverSelectionTimeoutMS=5000)
        await client.admin.command("ping")
        db = client[settings.mongodb_db]
        documents_col = db["documents"]
        sessions_col = db["sessions"]
        users_col = db["users"]

        # Create indexes
        await documents_col.create_indexes([
            IndexModel([("filename", ASCENDING)]),
            IndexModel([("created_at", ASCENDING)]),
            IndexModel([("content", TEXT)]),
        ])
        await sessions_col.create_indexes([
            IndexModel([("document_id", ASCENDING)]),
            IndexModel([("created_at", ASCENDING)]),
        ])
        logger.info("✅ MongoDB connected: %s / %s", settings.mongodb_uri, settings.mongodb_db)
    except Exception as e:
        logger.warning("⚠️  MongoDB unavailable (%s) — running in memory-only mode", e)


async def close_db():
    global client
    if client:
        client.close()
        logger.info("MongoDB connection closed")
