import sqlite3
from pathlib import Path

from .domain import RunProgress


class SQLiteProgressStore:
    """Persist per-run row cursors atomically and reject stale cursor updates."""

    def __init__(self, database_path: str | Path) -> None:
        self._path = Path(database_path)
        self._path.parent.mkdir(parents=True, exist_ok=True)
        with sqlite3.connect(self._path, timeout=30) as connection:
            connection.execute("PRAGMA journal_mode = WAL")
            connection.execute(
                "CREATE TABLE IF NOT EXISTS pipeline_progress ("
                "run_key TEXT PRIMARY KEY, cursor INTEGER NOT NULL CHECK(cursor >= 0))"
            )

    def load(self, run_key: str) -> RunProgress:
        with sqlite3.connect(self._path, timeout=30) as connection:
            row = connection.execute(
                "SELECT cursor FROM pipeline_progress WHERE run_key = ?", (run_key,)
            ).fetchone()
        return RunProgress(cursor=0 if row is None else int(row[0]))

    def save(self, run_key: str, progress: RunProgress) -> None:
        with sqlite3.connect(self._path, timeout=30) as connection:
            result = connection.execute(
                "INSERT INTO pipeline_progress(run_key, cursor) VALUES (?, ?) "
                "ON CONFLICT(run_key) DO UPDATE SET cursor = excluded.cursor "
                "WHERE excluded.cursor >= pipeline_progress.cursor",
                (run_key, progress.cursor),
            )
            if result.rowcount == 0:
                raise ValueError(f"refusing to move progress backwards for {run_key}")
