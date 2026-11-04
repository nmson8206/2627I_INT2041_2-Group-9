

import json
import os
import tempfile

from dataclasses import asdict
from pathlib import Path

from backend.contracts import SessionStatistics


PROJECT_ROOT = Path(__file__).resolve().parent.parent


class SessionRepository:
    def __init__(self, file_path="data/sessions.json"):
        path = Path(file_path)

        if not path.is_absolute():
            path = PROJECT_ROOT / path

        self.file_path = path

    def list_sessions(self) -> list[dict]:
        # Chưa có file thì trả về danh sách rỗng
        if not self.file_path.exists():
            return []

        with self.file_path.open("r", encoding="utf-8") as file:
            data = json.load(file)

        if not isinstance(data, list):
            raise ValueError("Invalid sessions file")

        return data

    def save(self, session: SessionStatistics) -> None:
        if not isinstance(session, SessionStatistics):
            raise TypeError(
                "session must be a SessionStatistics instance"
            )

        # Đọc các phiên đã lưu
        sessions = self.list_sessions()

        # Chuyển dataclass thành dictionary
        sessions.append(asdict(session))

        # Tạo thư mục nếu chưa có
        self.file_path.parent.mkdir(
            parents=True,
            exist_ok=True
        )

        temp_path = None

        try:
            # Ghi vào file tạm
            with tempfile.NamedTemporaryFile(
                mode="w",
                encoding="utf-8",
                dir=self.file_path.parent,
                suffix=".tmp",
                delete=False
            ) as file:

                temp_path = file.name

                json.dump(
                    sessions,
                    file,
                    indent=4,
                    ensure_ascii=False
                )

                file.flush()
                os.fsync(file.fileno())

            # Thay file cũ bằng file mới
            os.replace(temp_path, self.file_path)

        finally:
            # Xóa file tạm nếu còn
            if temp_path and os.path.exists(temp_path):
                os.unlink(temp_path)

import sqlite3
from pathlib import Path
from datetime import datetime, timezone


class SessionRepository:
    def __init__(self, db_path="data/sessions.db"):
        self.db_path = Path(db_path)

        # Tạo thư mục chứa database nếu chưa tồn tại
        self.db_path.parent.mkdir(
            parents=True,
            exist_ok=True
        )

        self._create_table()

    def _connect(self):
        return sqlite3.connect(self.db_path)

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
