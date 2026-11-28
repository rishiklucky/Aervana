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


class InMemoryCursor:
    """Minimal PyMongo-compatible cursor supporting sort, limit, and iteration."""

    def __init__(self, docs: list[dict]) -> None:
        self._docs = docs

    def sort(self, key: str, direction: int = 1) -> "InMemoryCursor":
        reverse = direction < 0
        self._docs.sort(key=lambda d: str(d.get(key, "")), reverse=reverse)
        return self

    def limit(self, count: int) -> "InMemoryCursor":
        self._docs = self._docs[: max(0, count)]
        return self

    def __iter__(self):
        return iter(self._docs)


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

    @staticmethod
    def _apply_projection(doc: dict, projection: dict | None) -> dict:
        result = copy.deepcopy(doc)
        if not projection:
            return result
        has_exclusions = any(val == 0 for val in projection.values())
        if has_exclusions:
            for key, flag in projection.items():
                if flag != 0:
                    continue
                if "." in key:
                    parent_key, child_key = key.split(".", 1)
                    parent_val = result.get(parent_key)
                    if isinstance(parent_val, list):
                        for item in parent_val:
                            if isinstance(item, dict):
                                item.pop(child_key, None)
                    elif isinstance(parent_val, dict):
                        parent_val.pop(child_key, None)
                else:
                    result.pop(key, None)
            return result
        return {k: v for k, v in result.items() if projection.get(k, 0) or k == "_id"}

    def find_one(self, query: dict, projection: dict | None = None) -> dict | None:
        for doc in self._docs:
            if self._matches(doc, query):
                return self._apply_projection(doc, projection)
        return None

    def find(self, query: dict | None = None, projection: dict | None = None) -> InMemoryCursor:
        q = query or {}
        matched = [self._apply_projection(doc, projection) for doc in self._docs if self._matches(doc, q)]
        return InMemoryCursor(matched)

    def aggregate(self, pipeline: list[dict]) -> list[dict]:
        rows = [copy.deepcopy(d) for d in self._docs]
        for stage in pipeline:
            if "$match" in stage:
                rows = [d for d in rows if self._matches(d, stage["$match"])]
            elif "$group" in stage:
                spec = stage["$group"]
                group_expr = str(spec.get("_id", ""))
                field = group_expr[1:] if group_expr.startswith("$") else group_expr
                counts: dict = {}
                for d in rows:
                    key_val = d.get(field)
                    counts[key_val] = counts.get(key_val, 0) + 1
                rows = [{"_id": k, "count": v} for k, v in counts.items()]
        return rows

    def insert_one(self, document: dict):
        doc = copy.deepcopy(document)
        doc.setdefault("_id", ObjectId())

        for unique_key in self._unique_fields:
            for existing in self._docs:
                if all(existing.get(field) == doc.get(field) for field in unique_key):
                    raise DuplicateKeyError(f"Duplicate key on {unique_key}")

        self._docs.append(doc)
        return SimpleNamespace(inserted_id=doc["_id"])

    def update_one(self, query: dict, update: dict, upsert: bool = False) -> SimpleNamespace:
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
        if matched == 0 and upsert and "$set" in update:
            new_doc = copy.deepcopy(query)
            new_doc.update(copy.deepcopy(update["$set"]))
            self.insert_one(new_doc)
            modified = 1
        return SimpleNamespace(matched_count=matched, modified_count=modified)

    def delete_one(self, query: dict) -> SimpleNamespace:
        for idx, doc in enumerate(self._docs):
            if self._matches(doc, query):
                del self._docs[idx]
                return SimpleNamespace(deleted_count=1)
        return SimpleNamespace(deleted_count=0)

    def count_documents(self, query: dict | None = None) -> int:
        q = query or {}
        return sum(1 for doc in self._docs if self._matches(doc, q))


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
        openaq_api_key="",
        gemini_api_key="",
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
