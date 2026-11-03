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
    QListView,
    QPushButton,
    QSizePolicy,
    QStyledItemDelegate,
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

        self._state = "idle"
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
        self.camera_selector.setCursor(Qt.CursorShape.PointingHandCursor)
        self.camera_selector.setAccessibleName("Chọn camera")
        camera_list = QListView(self.camera_selector)
        camera_list.setObjectName("cameraOptions")
        camera_list.setItemDelegate(QStyledItemDelegate(camera_list))
        camera_list.setUniformItemSizes(True)
        camera_list.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        camera_list.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.camera_selector.setView(camera_list)
        popup = camera_list.window()
        popup.setObjectName("cameraPopup")
        popup.setWindowFlag(Qt.WindowType.FramelessWindowHint, True)
        popup.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        # Popup là cửa sổ riêng: bỏ khung native ngay trên container,
        # chỉ QListView bên trong vẽ nền và viền bo góc.
        popup.setStyleSheet(
            "#cameraPopup { background: transparent; border: none; padding: 0px; }"
        )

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

    def clear_frame(self, message: str) -> None:
        """Xóa ảnh cũ để resize không vẽ lại frame đã hết hiệu lực."""
        self._latest_frame = None
        self.frame_view.clear()
        self.frame_view.setText(message)

    @Slot(QImage)
    def set_frame(self, frame: QImage) -> None:
        """Cập nhật frame hình ảnh từ camera và vẽ lại tỷ lệ."""
        if not self.accepts_updates or frame.isNull():
            return

        self._latest_frame = frame.copy()
        self._display_latest_frame()

    def _display_latest_frame(self) -> None:
        """Hiển thị khung hình camera với cơ chế KeepAspectRatio chống méo hình."""
        if self._latest_frame is None:
            return

        target_size = self.frame_view.contentsRect().size()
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
    @property
    def accepts_updates(self) -> bool:
        """Chỉ nhận dữ liệu khi backend đã xác nhận đang theo dõi."""
        return self._state == "monitoring"

    @property
    def tracking_state(self) -> str:
        return self._state

    def set_tracking_state(self, state: str) -> None:
        """Đổi hiển thị, không phát lệnh hay quản lý tài nguyên camera."""
        labels = {
            "idle": ("Bắt đầu theo dõi", "●  CHƯA BẮT ĐẦU", "start", "idle"),
            "starting": ("Đang kết nối…", "●  ĐANG KẾT NỐI", "start", "idle"),
            "monitoring": ("Tạm dừng", "●  ĐANG THEO DÕI", "pause", "active"),
            "pausing": ("Đang tạm dừng…", "●  ĐANG TẠM DỪNG", "pause", "paused"),
            "paused": ("Tiếp tục", "●  ĐÃ TẠM DỪNG", "resume", "paused"),
            "resuming": ("Đang tiếp tục…", "●  ĐANG TIẾP TỤC", "resume", "paused"),
            "stopping": ("Đang kết thúc…", "●  ĐANG KẾT THÚC", "pause", "paused"),
            "error": ("Chờ dừng theo dõi…", "●  CÓ LỖI", "start", "paused"),
        }
        action, badge, action_style, badge_style = labels[state]
        self._state = state
        self.action_button.setText(action)
        self.action_button.setEnabled(state in {"idle", "monitoring", "paused"})
        self._set_status_property(self.action_button, action_style)
        self.live_badge.setText(badge)
        self._set_status_property(self.live_badge, badge_style)
        self.stop_button.setEnabled(state not in {"idle", "stopping"})
        self.camera_selector.setEnabled(state == "idle")
        if state == "idle":
            self._latest_frame = None
            self.reset_placeholder()
        elif state == "starting":
            self.clear_frame("Đang kết nối camera…")
        elif self._latest_frame is None and state in {"monitoring", "paused", "resuming"}:
            self.frame_view.setText(
                "Đã tạm dừng theo dõi."
                if state == "paused"
                else "Đang chờ hình ảnh từ camera…"
            )

    def _handle_action_button(self) -> None:
        if self._state == "idle":
            self.start_tracking()
        elif self._state == "monitoring":
            self.pause_tracking()
        elif self._state == "paused":
            self.resume_tracking()

    def start_tracking(self) -> None:
        if self._state != "idle":
            return
        self.set_tracking_state("starting")
        self.start_requested.emit()

    def pause_tracking(self) -> None:
        if self._state != "monitoring":
            return
        self.set_tracking_state("pausing")
        self.pause_requested.emit()

    def resume_tracking(self) -> None:
        if self._state != "paused":
            return
        self.set_tracking_state("resuming")
        self.resume_requested.emit()

    def stop_tracking(self) -> None:
        if self._state in {"idle", "stopping"}:
            return
        self.set_tracking_state("stopping")
        self.clear_frame("Đang kết thúc theo dõi…")
        self.stop_requested.emit()

    @Slot(int)
    def _on_camera_selected(self, index: int) -> None:
        self.camera_changed.emit(index)

    def _set_status_property(self, widget: QWidget, status: str) -> None:
        widget.setProperty("status", status)
        widget.style().unpolish(widget)
        widget.style().polish(widget)
