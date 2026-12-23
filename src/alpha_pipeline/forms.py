import sqlite3
from pathlib import Path
from collections.abc import Iterable

from .domain import FormRecord


class SQLiteFormRepository:
    """Read legacy mytable(id, object_data) form databases using a keyset cursor."""

    def __init__(self, database_path: str | Path, table: str = "mytable") -> None:
        self._path = Path(database_path)
        if table != "mytable":
            raise ValueError("Only the known legacy table 'mytable' is supported")
        self._table = table

    def get_batch(self, cursor: int, limit: int) -> list[FormRecord]:
        if cursor < 0:
            raise ValueError("cursor must be non-negative")
        if limit < 1:
            raise ValueError("limit must be positive")
        if not self._path.is_file():
            raise FileNotFoundError(self._path)

        connection = sqlite3.connect(self._path, timeout=30)
        try:
            rows = connection.execute(
                f"SELECT id, object_data FROM {self._table} "
                "WHERE id > ? ORDER BY id LIMIT ?",
                (cursor, limit),
            ).fetchall()
        finally:
            connection.close()

        return [FormRecord(int(row_id), expression) for row_id, expression in rows]


class SQLiteFormWriter:
    """Insert generated expressions in one transaction, skipping existing duplicates."""

    def __init__(self, database_path: str | Path) -> None:
        self._path = Path(database_path)
        self._path.parent.mkdir(parents=True, exist_ok=True)

    def insert_many(self, expressions: Iterable[str]) -> int:
        values = list(dict.fromkeys(expression.strip() for expression in expressions if expression.strip()))
        if not values:
            return 0

        with sqlite3.connect(self._path, timeout=30) as connection:
            connection.execute(
                "CREATE TABLE IF NOT EXISTS mytable ("
                "id INTEGER PRIMARY KEY AUTOINCREMENT, object_data TEXT)"
            )
            connection.execute(
                "CREATE INDEX IF NOT EXISTS idx_mytable_object_data ON mytable(object_data)"
            )
            connection.execute(
                "CREATE TEMP TABLE pending_forms (object_data TEXT PRIMARY KEY)"
            )
            connection.executemany(
                "INSERT OR IGNORE INTO pending_forms(object_data) VALUES (?)",
                ((expression,) for expression in values),
            )
            connection.execute(
                "INSERT INTO mytable(object_data) "
                "SELECT pending_forms.object_data FROM pending_forms "
                "WHERE NOT EXISTS (SELECT 1 FROM mytable "
                "WHERE mytable.object_data = pending_forms.object_data)"
            )
            inserted = connection.execute("SELECT changes()").fetchone()[0]
            connection.execute("DROP TABLE pending_forms")
        return int(inserted)
