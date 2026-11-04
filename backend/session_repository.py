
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
