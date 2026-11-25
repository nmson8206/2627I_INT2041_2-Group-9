#session_respository.py lưu các dữ liệu được tính toán từ tracker
import sqlite3
from pathlib import Path
from datetime import datetime, timezone
from contextlib import contextmanager

from backend.paths import user_data_dir

class SessionRepository:
    def __init__(self, db_path=None):
        self.db_path = (
            user_data_dir() / "sessions.db"
            if db_path is None
            else Path(db_path)
        )

        # Tạo thư mục chứa database nếu chưa tồn tại
        self.db_path.parent.mkdir(
            parents=True,
            exist_ok=True
        )

        self._create_table()

    @contextmanager
    def _connect(self):
        conn = sqlite3.connect(self.db_path)
        try:
            with conn:
                yield conn
        finally:
            conn.close()

    def _create_table(self):
        with self._connect() as conn:
            conn.execute("""
                CREATE TABLE IF NOT EXISTS sessions (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    created_at TEXT NOT NULL,
                    total_time REAL NOT NULL,
                    good_time REAL NOT NULL,
                    bad_time REAL NOT NULL,
                    unknown_time REAL NOT NULL,
                    good_percentage REAL NOT NULL,
                    alert_count INTEGER NOT NULL
                )
            """)

    def save_session(self, summary: dict) -> int:
        created_at = datetime.now(timezone.utc).isoformat()

        with self._connect() as conn:
            cursor = conn.execute(
                """
                INSERT INTO sessions (
                    created_at,
                    total_time,
                    good_time,
                    bad_time,
                    unknown_time,
                    good_percentage,
                    alert_count
                )
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    created_at,
                    summary["total_time"],
                    summary["good_time"],
                    summary["bad_time"],
                    summary["unknown_time"],
                    summary["good_percentage"],
                    summary["alert_count"],
                )
            )

            return cursor.lastrowid

    def get_all_sessions(self) -> list[dict]:
        with self._connect() as conn:
            conn.row_factory = sqlite3.Row

            cursor = conn.execute(
                """
                SELECT *
                FROM sessions
                ORDER BY created_at DESC, id DESC
                """
            )

            return [
                dict(row)
                for row in cursor.fetchall()
            ]

    def get_session(self, session_id: int) -> dict | None:
        with self._connect() as conn:
            conn.row_factory = sqlite3.Row

            cursor = conn.execute(
                """
                SELECT *
                FROM sessions
                WHERE id = ?
                """,
                (session_id,)
            )

            row = cursor.fetchone()

            return dict(row) if row else None

    def delete_session(self, session_id: int) -> bool:
        with self._connect() as conn:
            cursor = conn.execute(
                "DELETE FROM sessions WHERE id = ?",
                (session_id,)
            )

            return cursor.rowcount > 0
