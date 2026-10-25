"""Thanh chân trang (Footer) của ứng dụng.

File này hiển thị:
- Khuyến cáo y tế: Ứng dụng hỗ trợ hình thành thói quen, không thay thế bác sĩ.
- Nhãn thông tin số hiệu phiên bản hiện tại của phần mềm (v1.0.0).
"""

from PySide6.QtWidgets import QHBoxLayout, QLabel, QWidget


class FooterWidget(QWidget):
    """Chân trang ứng dụng hiển thị khuyến cáo và số hiệu phiên bản."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)

        row = QHBoxLayout(self)
        row.setContentsMargins(0, 0, 0, 0)

        self.note = QLabel(
            "Ứng dụng hỗ trợ hình thành thói quen; không thay thế tư vấn y tế."
        )
        self.note.setObjectName("footerNote")
        row.addWidget(self.note)
        row.addStretch(1)

        self.version = QLabel("v1.0.0")
        self.version.setObjectName("footerTag")
        row.addWidget(self.version)
