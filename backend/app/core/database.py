"""MongoDB Atlas M0 connection manager and FastAPI dependency provider."""

import logging
from typing import Optional

from pymongo import ASCENDING, DESCENDING, MongoClient
from pymongo.database import Database
from pymongo.errors import PyMongoError

from app.core.config import Settings
from app.core.exceptions import AervanaException

logger = logging.getLogger(__name__)


class DatabaseManager:
    """Manages a single shared PyMongo client lifecycle for FastAPI."""

    def __init__(self) -> None:
        self._client: Optional[MongoClient] = None
        self._db: Optional[Database] = None
        self._configured: bool = False
        self._last_error: Optional[str] = None

    def connect(self, settings: Settings) -> None:
        """Initialize MongoClient if MONGODB_URI is provided."""
        uri = settings.mongodb_uri.strip()
        if not uri:
            self._configured = False
            self._last_error = None
            logger.info("MONGODB_URI not set; running without active MongoDB connection.")
            return

        self._configured = True
        try:
            self._client = MongoClient(
                uri,
                serverSelectionTimeoutMS=5000,
                maxPoolSize=20,
                tz_aware=True,
            )
            self._client.admin.command("ping")
            self._db = self._client[settings.mongodb_db_name]
            self.ensure_indexes(self._db)
            self._last_error = None
            logger.info("Connected to MongoDB database '%s'.", settings.mongodb_db_name)
        except PyMongoError as exc:
            self._last_error = exc.__class__.__name__
            logger.warning("MongoDB ping failed during startup (%s).", exc.__class__.__name__)

    def ensure_indexes(self, db: Database) -> None:
        """Create idempotent indexes aligned with MongoDB Atlas M0 guidelines."""
        db["users"].create_index([("email", ASCENDING)], unique=True)
        db["family_profiles"].create_index([("user_id", ASCENDING)], unique=True)
        db["preferences"].create_index([("user_id", ASCENDING)], unique=True)
        db["revoked_tokens"].create_index([("jti", ASCENDING)], unique=True)
        db["revoked_tokens"].create_index([("expires_at", ASCENDING)], expireAfterSeconds=0)
        db["environmental_snapshots"].create_index(
            [("location_key", ASCENDING), ("fetched_at", DESCENDING)]
        )
        snap_col = db["environmental_snapshots"]
        if hasattr(snap_col, "index_information"):
            try:
                if "expires_at_1" in snap_col.index_information():
                    snap_col.drop_index("expires_at_1")
            except PyMongoError as exc:
                logger.warning("Could not drop legacy snapshot TTL index (%s).", exc.__class__.__name__)
        snap_col.create_index([("retain_until", ASCENDING)], expireAfterSeconds=0)
        db["action_plans"].create_index([("id", ASCENDING)])
        db["action_plans"].create_index(
            [("user_id", ASCENDING), ("plan_date", DESCENDING), ("location_key", ASCENDING)],
            unique=True,
        )
        db["impact_simulations"].create_index([("id", ASCENDING)])
        db["impact_simulations"].create_index([("user_id", ASCENDING), ("created_at", DESCENDING)])
        db["sustainability_logs"].create_index([("user_id", ASCENDING), ("date", DESCENDING)])
        db["sustainability_logs"].create_index([("user_id", ASCENDING), ("created_at", DESCENDING)])
        db["user_goals"].create_index([("id", ASCENDING)])
        db["user_goals"].create_index([("user_id", ASCENDING), ("created_at", DESCENDING)])
        db["ai_conversations"].create_index([("id", ASCENDING)])
        db["ai_conversations"].create_index([("user_id", ASCENDING), ("updated_at", DESCENDING)])
        db["community_challenges"].create_index([("slug", ASCENDING)], unique=True)
        db["challenge_participations"].create_index([("challenge_id", ASCENDING)])
        db["challenge_participations"].create_index(
            [("user_id", ASCENDING), ("challenge_id", ASCENDING)], unique=True
        )
        db["notifications"].create_index([("user_id", ASCENDING), ("created_at", DESCENDING)])
        db["notifications"].create_index([("expires_at", ASCENDING)], expireAfterSeconds=0)

    def health_status(self) -> dict:
        """Return safe non-secret database status for /api/v1/health."""
        if not self._configured:
            return {"configured": False, "status": "not_configured"}
        if self._client is None:
            return {"configured": True, "status": "disconnected"}
        try:
            self._client.admin.command("ping")
            return {"configured": True, "status": "connected"}
        except PyMongoError:
            return {"configured": True, "status": "unavailable"}

    def get_database(self) -> Optional[Database]:
        """Return active PyMongo Database instance when connected."""
        return self._db

    def set_test_database(self, db: Database) -> None:
        """Inject an isolated test database during automated tests."""
        self._configured = True
        self._db = db
        self.ensure_indexes(db)

    def close(self) -> None:
        """Close PyMongo client cleanly on application shutdown."""
        if self._client is not None:
            self._client.close()
            self._client = None
            self._db = None


db_manager = DatabaseManager()


def get_db() -> Database:
    """FastAPI dependency returning an active MongoDB database or raising 503."""
    db = db_manager.get_database()
    if db is None:
        raise AervanaException(
            code="DATABASE_UNAVAILABLE",
            message="Database service is currently unavailable. Configure MONGODB_URI and retry.",
            status_code=503,
        )
    return db
