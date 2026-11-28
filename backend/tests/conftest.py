"""Shared pytest fixtures including an isolated PyMongo-compatible in-memory store."""

import copy
from types import SimpleNamespace

import pytest
from bson import ObjectId
from fastapi.testclient import TestClient
from pymongo.errors import DuplicateKeyError

from app.core.config import Settings
from app.core.database import db_manager
from app.core.rate_limit import rate_limiter
from app.main import create_app


class InMemoryCollection:
    """Lightweight PyMongo collection double enforcing unique indexes."""

    def __init__(self) -> None:
        self._docs: list[dict] = []
        self._unique_fields: list[tuple[str, ...]] = []

    def create_index(self, keys, unique: bool = False, **_kwargs) -> None:
        if unique:
            field_tuple = tuple(field for field, _ in keys)
            if field_tuple not in self._unique_fields:
                self._unique_fields.append(field_tuple)

    def _matches(self, doc: dict, query: dict) -> bool:
        for key, value in query.items():
            if doc.get(key) != value:
                return False
        return True

    def find_one(self, query: dict, projection: dict | None = None) -> dict | None:
        for doc in self._docs:
            if self._matches(doc, query):
                result = copy.deepcopy(doc)
                if projection:
                    result = {k: v for k, v in result.items() if projection.get(k, 0) or k == "_id"}
                return result
        return None

    def insert_one(self, document: dict):
        doc = copy.deepcopy(document)
        doc.setdefault("_id", ObjectId())

        for unique_key in self._unique_fields:
            if all(
                all(existing.get(field) == doc.get(field) for field in unique_key)
                for existing in []
            ):
                pass
            for existing in self._docs:
                if all(existing.get(field) == doc.get(field) for field in unique_key):
                    raise DuplicateKeyError(f"Duplicate key on {unique_key}")

        self._docs.append(doc)
        return SimpleNamespace(inserted_id=doc["_id"])

    def update_one(self, query: dict, update: dict) -> SimpleNamespace:
        matched = 0
        modified = 0
        for doc in self._docs:
            if self._matches(doc, query):
                matched = 1
                if "$set" in update:
                    for k, v in update["$set"].items():
                        doc[k] = copy.deepcopy(v)
                    modified = 1
                break
        return SimpleNamespace(matched_count=matched, modified_count=modified)


class InMemoryDatabase:
    """Minimal PyMongo Database double for isolated integration tests."""

    def __init__(self) -> None:
        self._collections: dict[str, InMemoryCollection] = {}

    def __getitem__(self, name: str) -> InMemoryCollection:
        if name not in self._collections:
            self._collections[name] = InMemoryCollection()
        return self._collections[name]


@pytest.fixture
def test_db() -> InMemoryDatabase:
    return InMemoryDatabase()


@pytest.fixture
def test_settings() -> Settings:
    return Settings(
        environment="test",
        mongodb_uri="",
        jwt_secret_key="test-secret-key-at-least-32-bytes-long-1234",
        jwt_expire_minutes=30,
        cors_origins="http://localhost:5173",
    )


@pytest.fixture
def client(test_db: InMemoryDatabase, test_settings: Settings):
    rate_limiter.reset()
    db_manager.set_test_database(test_db)
    app = create_app(settings_override=test_settings)
    with TestClient(app) as c:
        yield c
    db_manager.close()
    db_manager._configured = False
    db_manager._db = None
