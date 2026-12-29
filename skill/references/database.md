# IsoBase Database Module (`isobase.database`)

Framework-neutral database services holding SQLAlchemy (SQLite/PostgreSQL) and PyMongo clients. Not re-exported at package top level.

## SQL

```python
from sqlalchemy import Column, Integer, String
from sqlalchemy.orm import DeclarativeBase
from isobase.database import SqlDbModelMixin, configure_sql_db, sql_db

configure_sql_db(uri="sqlite:///app.db", engine_kwargs=None, time_zone=timezone.utc)  # configures global sql_db

class Base(DeclarativeBase):
    pass

class User(Base, SqlDbModelMixin):
    __tablename__ = "users"
    id = Column(Integer, primary_key=True, autoincrement=True)
    name = Column(String(50), nullable=False)

sql_db.create_all(Base)
user = User(name="Alice")
user.insert()
loaded = User.find_by_id(user.id)
```

- `SqlDbService(uri=None, engine_kwargs=None, time_zone=timezone.utc)`: `.configure(uri, ...)`, `.close()`, `.engine` property, `.session_factory` property, `.create_session()`, `.create_all(base_class)`.
- `SqlDbService.sqlite(filepath="database.db", overwrite=False)`: convenience classmethod returning a SQLite-backed service; removes an existing file when `overwrite=True`.
- `configure_sql_db(uri, engine_kwargs=None, time_zone=timezone.utc) -> SqlDbService` configures the module-global `sql_db`.
- Per-model service override: `User.use_sql_service(service)`.

`SqlDbModelMixin` operations:

- `create_table(checkfirst=True)` / `drop_table(checkfirst=True)` (instance/class helpers)
- `to_dict()`
- `find_by_id(id_value, session=None) -> Optional[T]`
- `find_one(*expressions, session=None, **filter_by)`
- `find_many(*expressions, session=None, **filter_by) -> Sequence[T]`
- `count(*expressions, session=None, **filter_by) -> int`
- `insert(session=None)` / `update(session=None)` / `delete(session=None)`
- `delete_many(*expressions, session=None, **filter_by) -> int` — raises `ValueError` with no criteria (mass-delete guard)
- `execute_transaction(callback, **kwargs) -> Any` — calls `callback(session=session, **kwargs)`, commits on success, rolls back and re-raises on exception

Query styles: exact-match kwargs or SQLAlchemy expressions, e.g. `User.find_many(User.id > 10, name="Alice")`, `User.count(User.name.like("A%"))`.

## MongoDB

```python
from isobase.database import MongoDbModel, configure_mongo_db

service = configure_mongo_db(
    uri="mongodb://localhost:27017",
    database_name="isobase",
    client=None,
    time_zone=timezone.utc,
    transactions_enabled=None,
)

class KnowledgeDocument(MongoDbModel):
    collection_name = "knowledge_documents"

document = KnowledgeDocument(title="IsoBase notes")
document.insert()
loaded = KnowledgeDocument.find_by_id(document.id)
```

- `MongoDbService(uri=None, database_name=None, client=None, time_zone=timezone.utc, transactions_enabled=None)`: `.configure(...)`, `.close()`, `.client`, `.db`, `.create_session`-style access via `.client`.
- `configure_mongo_db(...) -> MongoDbService` configures module-global `mongo_db`.
- Per-model override: `KnowledgeDocument.use_mongo_service(service)`.
- `collection_name` ClassVar; `datetime_fields` ClassVar (default `("created_time", "updated_time")`) lists fields parsed from ISO strings by `from_dict`; subclasses can extend it; `id` property maps to BSON `_id`.

`MongoDbModel` operations (instance methods use `self`; classmethods use `cls`):

- Collection: `create_collection(capped=False, size=..., max=..., ...)`, `drop_collection()`, `create_index(keys, **kwargs)`, `list_indexes()`, `drop_index(index_name)`
- `to_dict(to_database=False)`, `from_dict(data)` — `from_dict()` parses ISO-8601 strings only for fields declared in `datetime_fields`.
- `find_by_id(id)`, `find_one(filter)`, `find_many(filter=None, sort=None, skip=0, limit=0)`, `count(filter=None)`, `aggregate(pipeline)`
- `insert(session=None)` — fills `created_time` / `updated_time` only when missing and preserves provided timestamps; preserves custom `_id` values and syncs `self._id` to the inserted id.
- `update(session=None)`, `delete(session=None)`, `delete_many(filter, session=None)`
- `update_attributes(mapper, editable_attrs=None, update_timestamp=True, timestamp_field="updated_time", skip_none_or_empty=False, empty_as_none=False, add_nonexistent_attrs=False, session=None)` — returns `(updated, blocked, nonexistent, summary)`. Empty values are written as-is by default; `skip_none_or_empty=True` skips them; `empty_as_none=True` normalizes them to `None` (the two flags cannot be combined).
- `unset_attributes(...)`, `unset_attribute(...)`, `inc_attributes(mapper, session=None)`
- `execute_transaction(callback, **kwargs)` — uses session transaction when supported; falls back to `callback(session=None, **kwargs)` if transactions unavailable (e.g. standalone MongoDB).
- `init_transaction_support()`, `synchronize_from(...)`

Queries use MongoDB filter dicts (`{"view_count": {"$gt": 10}}`).

## Transactions & Timestamps

```python
def create_records(session):
    user = User(name="Bob")
    user.insert(session=session)
    return user

created = User.execute_transaction(create_records)
```

- Both backends manage `created_time` / `updated_time` using the service's `time_zone` (UTC default).

## Notes for Contributors

- Keep database code framework-neutral (no Flask/Django app contexts).
- Prefer explicit configuration/dependency injection over hidden globals.
- Backend-specific details stay in `database/sql.py` or `database/mongo.py`.
- Tests live under `test/database/` (`test_sql.py`, `test_mongo.py`, integration tests for Mongo/Postgres).
