
import json
import os
import tempfile

from pathlib import Path
from dataclasses import asdict, fields

from backend.contracts import AppSettings
from backend.paths import user_data_dir

PROJECT_ROOT = Path(__file__).resolve().parent.parent

class SettingsRepository:
    def __init__(self, file_path=None):
        path = (
            user_data_dir() / "settings.json"
            if file_path is None
            else Path(file_path)
        )
        # Nếu là đường dẫn tương đối, chuyển thành đường dẫn từ gốc project
        if not path.is_absolute():
            path = PROJECT_ROOT / path
        # Lưu đường dẫn file cấu hình
        self.file_path = path

    def load(self, defaults: AppSettings) -> AppSettings:
        # 1. Không có file JSON -> dùng mặc định
        if not self.file_path.exists():
            return defaults

        # 2. Đọc nội dung JSON
        content = self.file_path.read_text(encoding="utf-8").strip()

        # 3. File rỗng -> dùng mặc định
        if not content:
            return defaults

        data = json.loads(content)

        if not isinstance(data, dict):
            raise ValueError("Invalid settings file")

        # 4. Lấy danh sách các trường AppSettings hỗ trợ
        allowed_keys = {
            field.name for field in fields(AppSettings)
        }

        # 5. Loại bỏ những trường JSON không còn được hỗ trợ
        valid_data = {
            key: value
            for key, value in data.items()
            if key in allowed_keys
        }

        # 6. Giá trị JSON hợp lệ ghi đè cấu hình mặc định
        merged = {
            **asdict(defaults),
            **valid_data
        }

        # Tương thích với đường dẫn model mặc định phiên bản cũ
        if merged["model_path"] == "models/posture_model.joblib":
            merged["model_path"] = defaults.model_path

        # 7. AppSettings kiểm tra giá trị và kiểu dữ liệu
        return AppSettings(**merged)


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
 