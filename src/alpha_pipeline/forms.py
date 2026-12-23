import sqlite3
from pathlib import Path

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
