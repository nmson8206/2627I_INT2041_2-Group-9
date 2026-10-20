"""Thẻ hiển thị trạng thái và phản hồi tư thế người dùng.

File này quản lý:
- Khung đánh giá tư thế với màu sắc cảnh báo linh hoạt (Tốt, Cảnh báo, Xấu).
- Cập nhật tiêu đề và nội dung nhắc nhở qua hàm set_posture_status().
- Danh sách lưu ý thói quen ngồi và cam kết xử lý hình ảnh cục bộ.
"""

from PySide6.QtWidgets import QFrame, QLabel, QVBoxLayout, QWidget


class StatusCardWidget(QFrame):
    """Thẻ bảng điều khiển bên phải hiển thị trạng thái đánh giá tư thế từ AI."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("card")

        layout = QVBoxLayout(self)
        layout.setContentsMargins(22, 20, 22, 22)
        layout.setSpacing(14)

        status_title = QLabel("Trạng thái tư thế")
        status_title.setObjectName("sectionTitle")
        layout.addWidget(status_title)

        # Khối hiển thị đánh giá tư thế nổi bật
        self.state_panel = QFrame()
        self.state_panel.setObjectName("statePanel")
        self._set_status_property(self.state_panel, "idle")

        panel_layout = QVBoxLayout(self.state_panel)
        panel_layout.setContentsMargins(16, 14, 16, 14)
        panel_layout.setSpacing(6)

        self.state_label = QLabel("Chưa có dữ liệu")
        self.state_label.setObjectName("stateTitle")

        self.state_detail = QLabel(
            "Bật theo dõi để xem phản hồi về tư thế của bạn."
        )
        self.state_detail.setObjectName("stateDetail")
        self.state_detail.setWordWrap(True)

        panel_layout.addWidget(self.state_label)
        panel_layout.addWidget(self.state_detail)
        layout.addWidget(self.state_panel)

        line = QFrame()
        line.setFrameShape(QFrame.Shape.HLine)
        line.setStyleSheet("color: #e2e8f0; margin: 4px 0;")
        layout.addWidget(line)

        info_title = QLabel("Trong phiên theo dõi")
        info_title.setObjectName("infoHeading")
        layout.addWidget(info_title)

        info = QLabel(
            "•  Trạng thái được hiển thị tại đây\n"
            "•  Nhắc nhở sẽ xuất hiện khi cần\n"
            "•  Bạn có thể tạm dừng bất cứ lúc nào"
        )
        info.setObjectName("infoText")
        info.setWordWrap(True)
        layout.addWidget(info)
        layout.addStretch(1)

        privacy = QLabel("Định hướng: xử lý hình ảnh cục bộ trên thiết bị.")
        privacy.setObjectName("privacyNote")
        privacy.setWordWrap(True)
        layout.addWidget(privacy)

    def set_posture_status(
        self, state_type: str, title: str, detail: str
    ) -> None:
        """Cập nhật trạng thái và màu sắc phản hồi tư thế từ AI/CV."""
        self.state_label.setText(title)
        self.state_detail.setText(detail)
        self._set_status_property(self.state_panel, state_type)

    def reset_status(self) -> None:
        """Đặt lại trạng thái ban đầu khi chưa có phiên theo dõi."""
        self.set_posture_status(
            "idle",
            "Chưa có dữ liệu",
            "Bật theo dõi để xem phản hồi về tư thế của bạn.",
        )

    def _set_status_property(self, widget: QWidget, status: str) -> None:
        """Cập nhật dynamic property trong Qt để áp dụng lại kiểu QSS tương ứng."""
        widget.setProperty("status", status)
        widget.style().unpolish(widget)
        widget.style().polish(widget)
