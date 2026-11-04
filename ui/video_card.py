"""Thẻ hiển thị camera và điều khiển phiên theo dõi tư thế.

File này quản lý:
- Khung chiếu webcam giữ tỷ lệ gốc, không cắt hoặc làm méo hình (nhận ảnh qua hàm set_frame).
- Bộ chọn cổng camera (Camera 0 / Camera 1) và huy hiệu trạng thái live.
- Nút bấm công thái học: Bắt đầu -> Tạm dừng -> Tiếp tục và Kết thúc.
- Phát các tín hiệu (Signals) bắt đầu/dừng ra ngoài cho MainWindow xử lý.
"""

from PySide6.QtCore import QEvent, QRect, Qt, Signal, Slot
from PySide6.QtGui import QImage, QPainter, QPainterPath, QPixmap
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


class VideoFrameLabel(QLabel):
    """Bo góc ảnh khi vẽ; pixmap gốc vẫn đầy đủ và giữ nguyên tỷ lệ."""

    def paintEvent(self, event) -> None:  # noqa: N802 - Qt override
        pixmap = self.pixmap()
        if pixmap is None or pixmap.isNull():
            super().paintEvent(event)
            return
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        path = QPainterPath()
        path.addRoundedRect(self.rect().toRectF(), 14, 14)
        painter.setClipPath(path)
        painter.drawPixmap(0, 0, pixmap)


class VideoCardWidget(QFrame):
    """Thẻ video tự căn theo tỷ lệ frame, kèm bộ nút điều khiển."""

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

        # Vùng chứa ổn định; ảnh bên trong tự căn giữa theo tỷ lệ frame.
        self.preview = QFrame()
        self.preview.setObjectName("preview")
        self.preview.setMinimumSize(480, 270)
        self.preview.setSizePolicy(
            QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding
        )

        self.frame_view = VideoFrameLabel(self.preview)
        self.frame_view.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.frame_view.setObjectName("frameView")
        self.frame_view.setSizePolicy(
            QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Ignored
        )
        self.reset_placeholder()
        self.preview.installEventFilter(self)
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
        self._latest_frame = None
        self._set_video_visible(False)
        self.frame_view.clear()
        self.frame_view.setGeometry(self.preview.contentsRect())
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
        self._set_video_visible(False)
        self.frame_view.clear()
        self.frame_view.setGeometry(self.preview.contentsRect())
        self.frame_view.setText(message)

    @Slot(QImage)
    def set_frame(self, frame: QImage) -> None:
        """Cập nhật frame hình ảnh từ camera và vẽ lại tỷ lệ."""
        if not self.accepts_updates or frame.isNull():
            return

        # Lật gương theo chiều ngang để người dùng thấy mình như đang soi gương
        self._latest_frame = frame.mirrored(True, False)
        self._set_video_visible(True)
        self._display_latest_frame()

    def _set_video_visible(self, visible: bool) -> None:
        if self.preview.property("hasVideo") == visible:
            return
        self.preview.setProperty("hasVideo", visible)
        self.preview.style().unpolish(self.preview)
        self.preview.style().polish(self.preview)
        self.preview.update()

    def _display_latest_frame(self) -> None:
        """Khung ảnh ôm đúng frame, căn giữa vùng trống, không crop/stretch."""
        available = self.preview.contentsRect()
        if self._latest_frame is None:
            self.frame_view.setGeometry(available)
            return
        if available.width() <= 0 or available.height() <= 0:
            return
        pixmap = QPixmap.fromImage(self._latest_frame).scaled(
            available.size(),
            Qt.AspectRatioMode.KeepAspectRatio,
            Qt.TransformationMode.SmoothTransformation,
        )
        image_rect = QRect(0, 0, pixmap.width(), pixmap.height())
        image_rect.moveCenter(available.center())
        self.frame_view.setGeometry(image_rect)
        self.frame_view.setPixmap(pixmap)

    def eventFilter(self, watched, event) -> bool:  # noqa: N802 - Qt override
        if watched is self.preview and event.type() == QEvent.Type.Resize:
            self._display_latest_frame()
        return super().eventFilter(watched, event)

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
