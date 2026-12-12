"""Thẻ hiển thị trạng thái và phản hồi tư thế người dùng.

File này quản lý:
- Khung đánh giá tư thế với màu sắc cảnh báo linh hoạt (Tốt, Cảnh báo, Xấu).
- Cập nhật tiêu đề và nội dung nhắc nhở qua hàm set_posture_status().
- Hiển thị kết quả theo contract chung và nhắc nhở do backend gửi.
"""

import math

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QFrame, QLabel, QVBoxLayout, QWidget

from backend.contracts import PostureLabel, PostureResult

# Tiêu đề khi mô hình tư thế báo tư thế xấu cụ thể
POSTURE_TITLES = {
    "FORWARD_HEAD": "Cúi / gù người về trước",  # gồm cả gù lưng (SLOUCH được gộp vào)
    "HEAD_TILT": "Đầu nghiêng",
    "SHOULDER_LEAN": "Vai lệch",
    "LEAN_SIDE": "Lệch người",  # gồm cả lệch vai (SHOULDER_LEAN được gộp vào)
    "LEAN_BACK": "Ngả người ra sau",
    "SLOUCH": "Gù lưng",
}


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
        self.state_label.setWordWrap(True)
        self.state_label.setTextFormat(Qt.TextFormat.PlainText)

        self.state_detail = QLabel(
            "Bật theo dõi để xem phản hồi về tư thế của bạn."
        )
        self.state_detail.setObjectName("stateDetail")
        self.state_detail.setTextFormat(Qt.TextFormat.PlainText)
        self.state_detail.setWordWrap(True)

        panel_layout.addWidget(self.state_label)
        panel_layout.addWidget(self.state_detail)
        self.result_meta = QLabel()
        self.result_meta.setObjectName("resultMeta")
        self.result_meta.setWordWrap(True)
        self.result_meta.hide()
        panel_layout.addWidget(self.result_meta)
        layout.addWidget(self.state_panel)

        self.warning_panel = QFrame()
        self.warning_panel.setObjectName("reminderPanel")
        reminder_layout = QVBoxLayout(self.warning_panel)
        reminder_layout.setContentsMargins(14, 14, 14, 14)
        reminder_layout.setSpacing(6)
        self.warning_title = QLabel("Nhắc nhở")
        self.warning_title.setObjectName("reminderTitle")
        self.warning_detail = QLabel()
        self.warning_detail.setObjectName("reminderDetail")
        self.warning_detail.setWordWrap(True)
        self.warning_detail.setTextFormat(Qt.TextFormat.PlainText)
        reminder_layout.addWidget(self.warning_title)
        reminder_layout.addWidget(self.warning_detail)
        layout.addWidget(self.warning_panel)
        self.clear_warning()
        self.session_summary = QLabel("Chưa có dữ liệu thống kê phiên.")
        self.session_summary.setObjectName("sessionSummary")
        self.session_summary.setWordWrap(True)
        session_title = QLabel("Phiên theo dõi")
        session_title.setObjectName("sectionTitle")
        layout.addWidget(session_title)
        layout.addWidget(self.session_summary)
        self.eye_break_summary = QLabel("Nghỉ mắt: bắt đầu theo dõi để tính thời gian hiện diện.")
        self.eye_break_summary.setObjectName("sessionSummary")
        self.eye_break_summary.setWordWrap(True)
        self.eye_break_summary.setTextFormat(Qt.TextFormat.PlainText)
        layout.addWidget(self.eye_break_summary)
        layout.addStretch(1)

        privacy = QLabel("Camera chỉ hoạt động khi theo dõi. Ứng dụng không lưu video.")
        privacy.setObjectName("privacyNote")
        privacy.setWordWrap(True)
        layout.addWidget(privacy)

    def set_posture_status(
        self, state_type: str, title: str, detail: str, metadata: str = ""
    ) -> None:
        """Cập nhật trạng thái và màu sắc phản hồi tư thế từ AI/CV."""
        self.result_meta.setText(metadata)
        self.result_meta.setVisible(bool(metadata))
        self.state_label.setText(title)
        self.state_detail.setText(detail)
        self._set_status_property(self.state_panel, state_type)

    def set_result(self, result: PostureResult) -> None:
        """Chỉ trình bày nhãn AI đã cung cấp, không tự phân loại/ngưỡng hóa."""
        presentation = {
            PostureLabel.GOOD: (
                "good", "Tư thế phù hợp", "Tiếp tục duy trì tư thế thoải mái."
            ),
            PostureLabel.BAD: (
                "warning", "Cần điều chỉnh", "Hãy kiểm tra lại tư thế đầu và vai."
            ),
            PostureLabel.UNKNOWN: (
                "idle", "Chưa đủ dữ liệu", "Hãy giữ đầu và vai trong khung hình để hệ thống đánh giá."
            ),
        }
        state, title, detail = presentation.get(result.label, presentation[PostureLabel.UNKNOWN])
        if result.label == PostureLabel.BAD and result.posture_type in POSTURE_TITLES:
            title = POSTURE_TITLES[result.posture_type]
        if result.message:
            detail = result.message
        metadata = ""
        if result.label in (PostureLabel.GOOD, PostureLabel.BAD):
            if math.isfinite(result.confidence) and 0 <= result.confidence <= 1:
                metadata = f"Độ tin cậy mô hình: {result.confidence:.0%}"
        self.set_posture_status(state, title, detail, metadata)
        if result.label != PostureLabel.BAD:
            self.clear_warning()

    def show_warning(self, message: str) -> None:
        """Hiện sự kiện backend gửi, không popup/âm thanh/timer hay cooldown riêng."""
        self.warning_title.setText("Đến lúc chỉnh tư thế")
        self.warning_detail.setText(message)
        self._set_status_property(self.warning_panel, "warning")
        self.warning_panel.show()

    def clear_warning(self) -> None:
        self.warning_title.setText("Nhắc nhở")
        self.warning_detail.setText("Không có nhắc nhở cần hiển thị.")
        self._set_status_property(self.warning_panel, "idle")
        self.warning_panel.hide()

    def reset_status(self) -> None:
        """Đặt lại trạng thái ban đầu khi chưa có phiên theo dõi."""
        self.clear_warning()
        self.set_posture_status(
            "idle",
            "Chưa có dữ liệu",
            "Bật theo dõi để xem phản hồi về tư thế của bạn.",
        )

    def _set_status_property(self, widget: QWidget, status: str) -> None:
        """Cập nhật dynamic property trong Qt để áp dụng lại kiểu QSS tương ứng."""
        if widget.property("status") == status:
            return
        widget.setProperty("status", status)
        widget.style().unpolish(widget)
        widget.style().polish(widget)
