"""DatabaseManager: owns the SQLite connection and the schema, nothing else.

Schema (third normal form):
    members(member_number PK)
    items(item_id PK, name UNIQUE)
    baskets(basket_id PK, member_number FK, purchase_date)   UNIQUE(member, date)
    basket_items(basket_id FK, item_id FK, quantity)         PK(basket_id, item_id)

Indexes cover the searches the system performs: by member, by date range and by
item (basket_items.item_id; items.name is indexed through its UNIQUE constraint).
"""

import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
import re

import pandas as pd

SCHEMA = """
CREATE TABLE IF NOT EXISTS members (
    member_number INTEGER PRIMARY KEY
);
CREATE TABLE IF NOT EXISTS items (
    item_id INTEGER PRIMARY KEY AUTOINCREMENT,
    name    TEXT NOT NULL UNIQUE
);
CREATE TABLE IF NOT EXISTS baskets (
    basket_id     TEXT PRIMARY KEY,
    member_number INTEGER NOT NULL REFERENCES members(member_number) ON DELETE CASCADE,
    purchase_date TEXT NOT NULL CHECK (purchase_date GLOB '[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]'),
    UNIQUE (member_number, purchase_date)
);
CREATE TABLE IF NOT EXISTS basket_items (
    basket_id TEXT    NOT NULL REFERENCES baskets(basket_id) ON DELETE CASCADE,
    item_id   INTEGER NOT NULL REFERENCES items(item_id),
    quantity  INTEGER NOT NULL CHECK (quantity > 0),
    PRIMARY KEY (basket_id, item_id)
);
CREATE INDEX IF NOT EXISTS idx_baskets_member ON baskets(member_number);
CREATE INDEX IF NOT EXISTS idx_baskets_date   ON baskets(purchase_date);
CREATE INDEX IF NOT EXISTS idx_basket_items_item ON basket_items(item_id);
"""

_READONLY_START_KEYWORDS = ("select", "with", "explain")
_FORBIDDEN_SQL_KEYWORDS = (
    "insert",
    "update",
    "delete",
    "drop",
    "alter",
    "create",
    "replace",
    "vacuum",
    "attach",
    "detach",
    "reindex",
    "analyze",
    "pragma",
    "begin",
    "commit",
    "rollback",
    "savepoint",
    "release",
)


def _validate_readonly_query(sql: str) -> str:
    query = sql.strip()
    if not query:
        raise sqlite3.ProgrammingError("Query cannot be empty")

    while query.endswith(";"):
        query = query[:-1].rstrip()

    if ";" in query:
        raise sqlite3.ProgrammingError(
            "Only a single read-only SQL statement is allowed"
        )

    lowered = query.lower()
    if not lowered.startswith(_READONLY_START_KEYWORDS):
        raise sqlite3.ProgrammingError("Only SELECT/WITH/EXPLAIN queries are allowed")

    if lowered.startswith("explain") and "select" not in lowered:
        raise sqlite3.ProgrammingError("Only EXPLAIN of SELECT queries is allowed")

    forbidden_pattern = r"\b(" + "|".join(_FORBIDDEN_SQL_KEYWORDS) + r")\b"
    if re.search(forbidden_pattern, lowered):
        raise sqlite3.ProgrammingError("Only read-only SQL statements are allowed")

    return query


class DatabaseManager:
    def __init__(self, path: Path | str = ":memory:") -> None:
        if str(path) != ":memory:":
            Path(path).parent.mkdir(parents=True, exist_ok=True)
        self._path = str(path)
        # Streamlit runs scripts on different threads; access is serialised by its script runner
        self._conn = sqlite3.connect(self._path, check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        self._conn.execute("PRAGMA foreign_keys = ON")
        self._conn.executescript(SCHEMA)

    @contextmanager
    def transaction(self) -> Iterator[sqlite3.Connection]:
        """Commit if the block succeeds, roll everything back if it raises."""
        try:
            yield self._conn
            self._conn.commit()
        except BaseException:
            self._conn.rollback()
            raise

    def query(self, sql: str, params: tuple = ()) -> list[sqlite3.Row]:
        return self._conn.execute(sql, params).fetchall()

    def query_df(self, sql: str, params: tuple = ()) -> pd.DataFrame:
        return pd.read_sql_query(sql, self._conn, params=params)

    def query_readonly_df(self, sql: str, params: tuple = ()) -> pd.DataFrame:
        """Run user-supplied SQL on a read-only connection, so it can never change data."""
        query = _validate_readonly_query(sql)
        if self._path == ":memory:":
            raise sqlite3.OperationalError(
                "Read-only SQL query mode requires a file-backed database"
            )
        conn = sqlite3.connect(f"file:{self._path}?mode=ro", uri=True)
        try:
            return pd.read_sql_query(query, conn, params=params)
        finally:
            conn.close()

    def close(self) -> None:
        self._conn.close()
