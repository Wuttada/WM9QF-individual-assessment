import sqlite3

import pytest

from infrastructure.persistence.database import DatabaseManager


def _seed_member(db: DatabaseManager, member_number: int = 1) -> None:
    with db.transaction() as conn:
        conn.execute(
            "INSERT OR IGNORE INTO members(member_number) VALUES (?)", (member_number,)
        )


def test_query_readonly_df_allows_select_on_file_database(tmp_path):
    db_path = tmp_path / "app.db"
    db = DatabaseManager(db_path)
    try:
        _seed_member(db)
        result = db.query_readonly_df(
            "SELECT member_number FROM members ORDER BY member_number"
        )
    finally:
        db.close()

    assert result.to_dict("records") == [{"member_number": 1}]


def test_query_readonly_df_rejects_non_readonly_statement(tmp_path):
    db_path = tmp_path / "app.db"
    db = DatabaseManager(db_path)
    try:
        with pytest.raises(sqlite3.ProgrammingError, match="Only SELECT/WITH/EXPLAIN"):
            db.query_readonly_df("DELETE FROM members")
    finally:
        db.close()


def test_query_readonly_df_rejects_forbidden_keyword_inside_cte(tmp_path):
    db_path = tmp_path / "app.db"
    db = DatabaseManager(db_path)
    try:
        with pytest.raises(
            sqlite3.ProgrammingError, match="single read-only SQL statement"
        ):
            db.query_readonly_df(
                "WITH x AS (SELECT 1) SELECT * FROM x; DROP TABLE members"
            )
    finally:
        db.close()


def test_query_readonly_df_rejects_multiple_statements(tmp_path):
    db_path = tmp_path / "app.db"
    db = DatabaseManager(db_path)
    try:
        with pytest.raises(
            sqlite3.ProgrammingError, match="single read-only SQL statement"
        ):
            db.query_readonly_df("SELECT 1; SELECT 2")
    finally:
        db.close()


def test_query_readonly_df_rejects_memory_mode():
    db = DatabaseManager()
    try:
        with pytest.raises(sqlite3.OperationalError, match="file-backed database"):
            db.query_readonly_df("SELECT 1")
    finally:
        db.close()
