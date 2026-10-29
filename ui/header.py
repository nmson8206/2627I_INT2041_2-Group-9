"""Thanh tiêu đề trên cùng của ứng dụng.

File này quản lý:
- Định danh thương hiệu nhóm: "TƯ THẾ AI" và mô tả ngắn.
- Huy hiệu hiển thị trạng thái kết nối của camera (Chưa kết nối, Đang nhận video...).
- Cập nhật trạng thái linh hoạt qua hàm set_connection_status().
"""

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QHBoxLayout, QLabel, QVBoxLayout, QWidget


class HeaderWidget(QWidget):
    """Thanh tiêu đề hiển thị tên ứng dụng, mô tả và huy hiệu trạng thái camera."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)

        row = QHBoxLayout(self)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(14)

        # Cụm tiêu đề ứng dụng bên trái
        title_group = QVBoxLayout()
        title_group.setSpacing(4)

        self.eyebrow = QLabel("TƯ THẾ AI  /  WORKSPACE")
        self.eyebrow.setObjectName("eyebrow")

        self.page_title = QLabel("Theo dõi tư thế ngồi")
        self.page_title.setObjectName("pageTitle")

        self.page_subtitle = QLabel(
            "Giữ tư thế thoải mái trong lúc học tập và làm việc."
        )
        self.page_subtitle.setObjectName("subtitle")

        title_group.addWidget(self.eyebrow)
        title_group.addWidget(self.page_title)
        title_group.addWidget(self.page_subtitle)
        row.addLayout(title_group)
        row.addStretch(1)

        # Huy hiệu kết nối camera bên phải
        right_group = QHBoxLayout()
        right_group.setSpacing(10)
        right_group.setAlignment(Qt.AlignmentFlag.AlignTop)

        self.connection_badge = QLabel("Camera chưa kết nối")
        self.connection_badge.setObjectName("connectionBadge")
        self.connection_badge.setAlignment(Qt.AlignmentFlag.AlignCenter)
        right_group.addWidget(self.connection_badge)

        row.addLayout(right_group)

    def set_connection_status(self, text: str, status: str = "idle") -> None:
        """Cập nhật nội dung và màu sắc huy hiệu kết nối camera."""
        if (
            self.connection_badge.text() == text
            and self.connection_badge.property("status") == status
        ):
            return
        self.connection_badge.setText(text)
        self.connection_badge.setProperty("status", status)
        self.connection_badge.style().unpolish(self.connection_badge)
        self.connection_badge.style().polish(self.connection_badge)
