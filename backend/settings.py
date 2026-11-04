
import json
import os
import tempfile

from pathlib import Path
from dataclasses import asdict

from backend.contracts import AppSettings

PROJECT_ROOT = Path(__file__).resolve().parent.parent

class SettingsRepository:
    def __init__(self, file_path = "data/settings.json"):
        self.file_path = Path(file_path)
        if not path.is_absolute():
            path = PROJECT_ROOT / path

        self.file_path = path

    def load(self) -> AppSettings:
        #Nếu chưa có file thì dùng cài đặt mặc định
        if not self.file_path.exists():
            return AppSettings()

        #đọc file json
        with self.file_path.open("r", encoding="utf-8") as file:
            data = json.load(file)

        if not isinstance(data, dict):
            raise ValueError("Invalid settings file")

        return AppSettings(**data)

    def save(self, settings: AppSettings) -> None:
        if not isinstance(settings, AppSettings):
            raise TypeError(
                "settings must be an AppSettings instance"
            )
        
        #chuyển appsettings thành dictionary
        data = asdict(settings)

        #tạo thư mục nếu chưa có
        self.file_path.parent.mkdir(
            parents= True,
            exist_ok = True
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

                json.dump(data, file, indent=4)
                file.flush()
                os.fsync(file.fileno())

            # Thay file cu
            os.replace(temp_path, self.file_path)

        finally:
            # Don file tam neu con
            if temp_path and os.path.exists(temp_path):
                os.unlink(temp_path)

            


from dataclasses import dataclass


@dataclass(frozen=True)
class Settings:
    # Camera
    camera_index: int = 0
    target_fps: float = 30.0

    # AlertPolicy
    bad_duration: float = 5.0
    alert_cooldown: float = 30.0
    
    # Camera error handling1
    max_camera_failures: int = 10

    def __post_init__(self):
        if self.camera_index < 0:
            raise ValueError("camera_index must be >= 0")

        if self.target_fps <= 0:
            raise ValueError("target_fps must be positive")

        if self.bad_duration < 0:
            raise ValueError("bad_duration cannot be negative")

        if self.alert_cooldown < 0:
            raise ValueError("alert_cooldown cannot be negative")

        if self.max_camera_failures <= 0:
            raise ValueError("max_camera_failures must be positive")


DEFAULT_SETTINGS = Settings()

