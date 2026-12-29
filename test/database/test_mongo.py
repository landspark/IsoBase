#! python3
# -*- encoding: utf-8 -*-
"""Unit tests for MongoDB model helpers.

@File   :   test_mongo.py
@Created:   2026/12/29
@Author :   SwordJack
@Contact:   https://github.com/SwordJack/
"""

from datetime import datetime, timezone

import pytest

from isobase.database.mongo import MongoDbModel, MongoDbService


class _FakeResult:
    """Mimics the PyMongo result objects used by model methods."""

    def __init__(self, inserted_id=None, modified_count=0):
        self.inserted_id = inserted_id
        self.modified_count = modified_count


class _FakeCollection:
    """In-memory replacement for a PyMongo collection."""

    def __init__(self):
        self.inserted = []
        self.updates = []
        self._next_id = 1

    def insert_one(self, document, session=None):
        doc = dict(document)
        if "_id" not in doc:
            doc["_id"] = f"generated-{self._next_id}"
            self._next_id += 1
        self.inserted.append(doc)
        return _FakeResult(inserted_id=doc["_id"])

    def update_one(self, filter_, update, session=None):
        self.updates.append(update)
        return _FakeResult(modified_count=1)


class _TestDoc(MongoDbModel):
    """Concrete model used by the unit tests."""

    collection_name = "unit_test_docs"


@pytest.fixture
def fake_collection(monkeypatch):
    """Provides a fake collection and timezone-aware service for _TestDoc."""
    collection = _FakeCollection()
    service = MongoDbService(time_zone=timezone.utc)
    monkeypatch.setattr(_TestDoc, "mongo_service", service)
    monkeypatch.setattr(_TestDoc, "get_collection", classmethod(lambda cls: collection))
    return collection


def test_insert_sets_timestamps_when_missing(fake_collection):
    """insert() populates both timestamps when they are not provided."""
    doc = _TestDoc(title="x")
    doc.insert()

    assert doc.created_time is not None
    assert doc.updated_time == doc.created_time
    assert fake_collection.inserted[-1]["created_time"] == doc.created_time


def test_insert_preserves_provided_timestamps(fake_collection):
    """insert() keeps timestamps provided at construction time."""
    created = datetime(2020, 1, 1, tzinfo=timezone.utc)
    updated = datetime(2021, 1, 1, tzinfo=timezone.utc)
    doc = _TestDoc(title="x", created_time=created, updated_time=updated)
    doc.insert()

    assert doc.created_time == created
    assert doc.updated_time == updated
    assert fake_collection.inserted[-1]["created_time"] == created
    assert fake_collection.inserted[-1]["updated_time"] == updated


def test_insert_preserves_custom_id(fake_collection):
    """insert() keeps a custom _id and syncs it with the insert result."""
    doc = _TestDoc(_id="custom-id", title="x")
    inserted_id = doc.insert()

    assert inserted_id == "custom-id"
    assert doc._id == "custom-id"
    assert fake_collection.inserted[-1]["_id"] == "custom-id"


def test_from_dict_only_converts_timestamp_fields(fake_collection):
    """from_dict() parses ISO strings only for timestamp fields."""
    doc = _TestDoc.from_dict(
        {
            "title": "2024-01-01",
            "content": "2024-01-01T10:00:00+00:00",
            "created_time": "2024-01-01T10:00:00+00:00",
            "updated_time": "2024-01-02T10:00:00+00:00",
        }
    )

    assert doc.title == "2024-01-01"
    assert isinstance(doc.title, str)
    assert doc.content == "2024-01-01T10:00:00+00:00"
    assert isinstance(doc.content, str)
    assert doc.created_time == datetime(2024, 1, 1, 10, tzinfo=timezone.utc)
    assert doc.updated_time == datetime(2024, 1, 2, 10, tzinfo=timezone.utc)


def test_from_dict_supports_custom_datetime_fields(fake_collection):
    """Subclasses can extend MongoDbModel.datetime_fields."""
    class CustomDoc(_TestDoc):
        datetime_fields = _TestDoc.datetime_fields + ("processed_at",)

    doc = CustomDoc.from_dict(
        {"processed_at": "2024-03-01T00:00:00+00:00"}
    )

    assert doc.processed_at == datetime(2024, 3, 1, tzinfo=timezone.utc)


def test_update_attributes_skip_none_or_empty_keeps_falsy_values(fake_collection):
    """skip_none_or_empty skips None/empty containers but keeps 0 and False."""
    doc = _TestDoc(
        _id="doc-1",
        value=100,
        flag=True,
        text="old",
        items=[1],
        note="keep",
    )
    updated, blocked, nonexistent, _ = doc.update_attributes(
        {
            "value": 0,
            "flag": False,
            "text": None,
            "items": [],
            "note": "",
            "missing": None,
        },
        skip_none_or_empty=True,
        update_timestamp=False,
    )

    assert updated == ["value", "flag"]
    assert doc.value == 0
    assert doc.flag is False
    assert doc.text == "old"
    assert doc.items == [1]
    assert doc.note == "keep"
    assert fake_collection.updates[-1]["$set"] == {"value": 0, "flag": False}


def test_update_attributes_allows_empty_values_by_default(fake_collection):
    """Empty values are written as-is when no empty-handling option is set."""
    doc = _TestDoc(_id="doc-1", text="old", items=[1])
    updated, _, _, _ = doc.update_attributes(
        {"text": "", "items": []},
        update_timestamp=False,
    )

    assert updated == ["text", "items"]
    assert doc.text == ""
    assert doc.items == []
    assert fake_collection.updates[-1]["$set"] == {"text": "", "items": []}


def test_update_attributes_normalizes_empty_to_none(fake_collection):
    """empty_as_none normalizes empty values to None while keeping falsy values."""
    doc = _TestDoc(
        _id="doc-1",
        value=100,
        flag=True,
        text="old",
        items=[1],
    )
    updated, _, _, _ = doc.update_attributes(
        {"text": "", "items": [], "value": 0, "flag": False},
        empty_as_none=True,
        update_timestamp=False,
    )

    assert updated == ["text", "items", "value", "flag"]
    assert doc.text is None
    assert doc.items is None
    assert doc.value == 0
    assert doc.flag is False
    assert fake_collection.updates[-1]["$set"] == {
        "text": None,
        "items": None,
        "value": 0,
        "flag": False,
    }


def test_update_attributes_rejects_conflicting_empty_options(fake_collection):
    """skip_none_or_empty and empty_as_none cannot be combined."""
    doc = _TestDoc(_id="doc-1", text="old")
    with pytest.raises(ValueError):
        doc.update_attributes(
            {"text": ""},
            skip_none_or_empty=True,
            empty_as_none=True,
        )
