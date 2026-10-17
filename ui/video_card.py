"""Thẻ hiển thị camera và điều khiển phiên theo dõi tư thế.

File này quản lý:
- Khung chiếu webcam chuẩn 16:9 chống méo hình (nhận ảnh qua hàm set_frame).
- Bộ chọn cổng camera (Camera 0 / Camera 1) và huy hiệu trạng thái live.
- Nút bấm công thái học: Bắt đầu -> Tạm dừng -> Tiếp tục và Kết thúc.
- Phát các tín hiệu (Signals) bắt đầu/dừng ra ngoài cho MainWindow xử lý.
"""

from PySide6.QtCore import Qt, Signal, Slot
from PySide6.QtGui import QImage, QPixmap
from PySide6.QtWidgets import (
    QComboBox,
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)


class VideoCardWidget(QFrame):
    """Thẻ khung hiển thị camera chuẩn 16:9 kèm bộ nút điều khiển công thái học."""

    start_requested = Signal()
    pause_requested = Signal()
    resume_requested = Signal()
    stop_requested = Signal()
    camera_changed = Signal(int)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("card")

        self._tracking_active = False
        self._tracking_paused = False
        self._latest_frame: QImage | None = None

        layout = QVBoxLayout(self)
        layout.setContentsMargins(22, 20, 22, 22)
        layout.setSpacing(16)

        # Hàng tiêu đề thẻ + Bộ chọn camera + Huy hiệu trạng thái
        heading = QHBoxLayout()
        heading.setSpacing(12)
        section_title = QLabel("Hình ảnh camera")
        section_title.setObjectName("sectionTitle")
        heading.addWidget(section_title)
        heading.addStretch(1)

        self.camera_selector = QComboBox()
        self.camera_selector.setObjectName("cameraSelector")
        self.camera_selector.addItems(["Camera 0 (Mặc định)", "Camera 1 (USB ngoài)"])
        self.camera_selector.setToolTip("Chọn cổng camera thu hình")
        self.camera_selector.currentIndexChanged.connect(self._on_camera_selected)
        heading.addWidget(self.camera_selector)

        self.live_badge = QLabel("●  CHƯA BẮT ĐẦU")
        self.live_badge.setObjectName("idleBadge")
        heading.addWidget(self.live_badge)
        layout.addLayout(heading)

        # Khung hiển thị luồng video (tỷ lệ 16:9 chuẩn)
        self.preview = QFrame()
        self.preview.setObjectName("preview")
        self.preview.setMinimumSize(480, 270)
        self.preview.setSizePolicy(
            QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding
        )

        preview_layout = QVBoxLayout(self.preview)
        preview_layout.setContentsMargins(0, 0, 0, 0)
        self.frame_view = QLabel()
        self.frame_view.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.frame_view.setObjectName("frameView")
        self.frame_view.setSizePolicy(
            QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Ignored
        )
        self.reset_placeholder()
        preview_layout.addWidget(self.frame_view)
        layout.addWidget(self.preview, 1)

        # Cụm nút điều khiển công thái học
        controls = QHBoxLayout()
        controls.setSpacing(12)

        self.action_button = QPushButton("Bắt đầu theo dõi")
        self.action_button.setObjectName("actionButton")
        self._set_status_property(self.action_button, "start")
        self.action_button.clicked.connect(self._handle_action_button)
        self.start_button = self.action_button
        self.pause_button = self.action_button

        self.stop_button = QPushButton("Kết thúc")
        self.stop_button.setObjectName("stopButton")
        self.stop_button.setEnabled(False)
        self.stop_button.clicked.connect(self.stop_tracking)

        controls.addWidget(self.action_button, 1)
        controls.addWidget(self.stop_button, 1)
        layout.addLayout(controls)

    # ======================================================================
    # QUẢN LÝ KHUNG HÌNH VÀ TỶ LỆ HIỂN THỊ
    # ======================================================================
    def reset_placeholder(self) -> None:
        """Đặt lại placeholder gợi ý trang nhã khi camera chưa hoạt động."""
        self.frame_view.clear()
        self.frame_view.setText(
            "<div style='text-align: center;'>"
            "<div style='font-size: 38px; color: #94a3b8; margin-bottom: 8px;'>📷</div>"
            "<div style='font-size: 15px; font-weight: 700; color: #475569; margin-bottom: 5px;'>"
            "Camera đang ở trạng thái chờ</div>"
            "<div style='font-size: 12px; color: #94a3b8;'>"
            "Nhấn nút <b>'Bắt đầu theo dõi'</b> bên dưới để kích hoạt webcam</div>"
            "</div>"
        )

    @Slot(QImage)
    def set_frame(self, frame: QImage) -> None:
        """Cập nhật frame hình ảnh từ camera và vẽ lại tỷ lệ."""
        if not self._tracking_active or self._tracking_paused or frame.isNull():
            return

        self._latest_frame = frame.copy()
        self._display_latest_frame()

    def _display_latest_frame(self) -> None:
        """Hiển thị khung hình camera với cơ chế KeepAspectRatio chống méo hình."""
        if self._latest_frame is None:
            return

        target_size = self.preview.contentsRect().size()
        if target_size.width() <= 0 or target_size.height() <= 0:
            target_size = self.frame_view.size()

        if target_size.width() <= 0 or target_size.height() <= 0:
            return

        pixmap = QPixmap.fromImage(self._latest_frame).scaled(
            target_size,
            Qt.AspectRatioMode.KeepAspectRatio,
            Qt.TransformationMode.SmoothTransformation,
        )
        self.frame_view.setPixmap(pixmap)

    def resizeEvent(self, event) -> None:  # noqa: N802 - Qt override
        super().resizeEvent(event)
        self._display_latest_frame()

    # ======================================================================
    # ĐIỀU KHIỂN PHIÊN THEO DÕI
    # ======================================================================
    def _handle_action_button(self) -> None:
        if not self._tracking_active:
            self.start_tracking()
        elif not self._tracking_paused:
            self.pause_tracking()
        else:
            self.resume_tracking()

    def start_tracking(self) -> None:
        if self._tracking_active:
            return

        self._tracking_active = True
        self._tracking_paused = False

        self.action_button.setText("Tạm dừng")
        self._set_status_property(self.action_button, "pause")
        self.stop_button.setEnabled(True)

        self.live_badge.setText("●  ĐANG THEO DÕI")
        self._set_status_property(self.live_badge, "active")
        self.start_requested.emit()

    def pause_tracking(self) -> None:
        self._tracking_paused = True

        self.action_button.setText("Tiếp tục")
        self._set_status_property(self.action_button, "resume")

        self.live_badge.setText("●  ĐÃ TẠM DỪNG")
        self._set_status_property(self.live_badge, "paused")
        self.pause_requested.emit()

    def resume_tracking(self) -> None:
        self._tracking_paused = False

        self.action_button.setText("Tạm dừng")
        self._set_status_property(self.action_button, "pause")

        self.live_badge.setText("●  ĐANG THEO DÕI")
        self._set_status_property(self.live_badge, "active")
        self._display_latest_frame()
        self.resume_requested.emit()

    def stop_tracking(self) -> None:
        if not self._tracking_active:
            return

        self._tracking_active = False
        self._tracking_paused = False
        self._latest_frame = None

        self.reset_placeholder()

        self.action_button.setText("Bắt đầu theo dõi")
        self._set_status_property(self.action_button, "start")
        self.stop_button.setEnabled(False)

        self.live_badge.setText("●  CHƯA BẮT ĐẦU")
        self._set_status_property(self.live_badge, "idle")
        self.stop_requested.emit()

    @Slot(int)
    def _on_camera_selected(self, index: int) -> None:
        self.camera_changed.emit(index)

    def _set_status_property(self, widget: QWidget, status: str) -> None:
        widget.setProperty("status", status)
        widget.style().unpolish(widget)
        widget.style().polish(widget)
