"""Cửa sổ chính của ứng dụng theo dõi và nhắc nhở tư thế.

File này đóng vai trò điều phối (Orchestrator):
- Ráp nối các thành phần: HeaderWidget, VideoCardWidget, StatusCardWidget, FooterWidget.
- Kết nối các luồng tín hiệu (Signals/Slots) giữa các thẻ giao diện.
- Cung cấp các cổng nhận dữ liệu từ Backend/AI: set_video_frame() và update_posture_status().
- Nạp bảng mã kiểu dáng giao diện từ file style.qss.
"""

from pathlib import Path

from PySide6.QtCore import Signal, Slot
from PySide6.QtGui import QImage
from PySide6.QtWidgets import (
    QApplication,
    QHBoxLayout,
    QMainWindow,
    QVBoxLayout,
    QWidget,
)

from .footer import FooterWidget
from .header import HeaderWidget
from .status_card import StatusCardWidget
from .video_card import VideoCardWidget

STYLE_PATH = Path(__file__).parent / "style.qss"


def load_stylesheet() -> str:
    """Đọc file QSS riêng biệt để tách mã kiểu dáng khỏi logic Python."""
    if STYLE_PATH.exists():
        try:
            return STYLE_PATH.read_text(encoding="utf-8")
        except OSError as e:
            print(f"[!] Không thể đọc file style.qss: {e}")
    return ""


class MainWindow(QMainWindow):
    """Màn hình chính theo dõi và đánh giá tư thế ngồi."""

    start_requested = Signal()
    pause_requested = Signal()
    resume_requested = Signal()
    stop_requested = Signal()
    camera_changed = Signal(int)

    def __init__(self) -> None:
        super().__init__()

        self.setWindowTitle("Tư thế AI | Hệ thống theo dõi tư thế ngồi")
        self.setMinimumSize(960, 640)
        self.resize(1200, 780)

        central = QWidget()
        central.setObjectName("appRoot")
        self.setCentralWidget(central)

        main_layout = QVBoxLayout(central)
        main_layout.setContentsMargins(32, 28, 32, 26)
        main_layout.setSpacing(22)

        # 1. Thanh tiêu đề ứng dụng
        self.header = HeaderWidget()
        main_layout.addWidget(self.header)

        # 2. Vùng làm việc chính: Khung camera bên trái + Bảng trạng thái bên phải
        body = QHBoxLayout()
        body.setSpacing(22)

        self.video_card = VideoCardWidget()
        self.status_card = StatusCardWidget()
        self.status_card.setFixedWidth(310)

        body.addWidget(self.video_card, 1)
        body.addWidget(self.status_card)
        main_layout.addLayout(body, 1)

        # 3. Chân trang ứng dụng
        self.footer = FooterWidget()
        main_layout.addWidget(self.footer)

        # Kết nối tín hiệu giữa các thành phần
        self._connect_signals()

        # Tạo alias thuộc tính tương thích ngược cho backend
        self._setup_compatibility_aliases()

        self._apply_styles()

    def _connect_signals(self) -> None:
        """Kết nối tín hiệu từ thẻ Video đến Header, StatusCard và phát tín hiệu ra ngoài."""
        self.video_card.start_requested.connect(self._on_start)
        self.video_card.pause_requested.connect(self._on_pause)
        self.video_card.resume_requested.connect(self._on_resume)
        self.video_card.stop_requested.connect(self._on_stop)
        self.video_card.camera_changed.connect(self.camera_changed)

    def _setup_compatibility_aliases(self) -> None:
        """Cung cấp alias để code kiểm thử hoặc backend truy cập các widget con dễ dàng."""
        self.action_button = self.video_card.action_button
        self.start_button = self.video_card.start_button
        self.pause_button = self.video_card.pause_button
        self.stop_button = self.video_card.stop_button
        self.camera_selector = self.video_card.camera_selector
        self.preview = self.video_card.preview
        self.frame_view = self.video_card.frame_view
        self.live_badge = self.video_card.live_badge

        self.connection_badge = self.header.connection_badge
        self.eyebrow = self.header.eyebrow
        self.page_title = self.header.page_title
        self.page_subtitle = self.header.page_subtitle

        self.state_panel = self.status_card.state_panel
        self.state_label = self.status_card.state_label
        self.state_detail = self.status_card.state_detail

    # ==========================================================================
    # ĐIỀU PHỐI TRẠNG THÁI GIAO DIỆN
    # ==========================================================================
    def _on_start(self) -> None:
        self.header.set_connection_status("Đang chờ luồng video", "active")
        self.status_card.set_posture_status(
            "good", "Đang theo dõi", "Đang chờ dữ liệu đánh giá tư thế."
        )
        self.start_requested.emit()

    def _on_pause(self) -> None:
        self.header.set_connection_status("Đã tạm dừng", "paused")
        self.status_card.set_posture_status(
            "warning", "Đã tạm dừng", "Nhấn tiếp tục để theo dõi trở lại."
        )
        self.pause_requested.emit()

    def _on_resume(self) -> None:
        self.header.set_connection_status("Đang theo dõi", "active")
        self.status_card.set_posture_status(
            "good", "Đang theo dõi", "Đang chờ dữ liệu đánh giá tư thế."
        )
        self.resume_requested.emit()

    def _on_stop(self) -> None:
        self.header.set_connection_status("Camera chưa kết nối", "idle")
        self.status_card.reset_status()
        self.stop_requested.emit()

    # ==========================================================================
    # CÁC HÀM CÔNG KHAI DÀNH CHO BACKEND & AI MODULE TÍCH HỢP
    # ==========================================================================
    @Slot(QImage)
    def set_video_frame(self, frame: QImage) -> None:
        """Nhận frame từ mô-đun Computer Vision để hiển thị lên khung hình."""
        self.video_card.set_frame(frame)
        if not frame.isNull():
            self.header.set_connection_status("Đang nhận video", "active")

    @Slot(str, str, str)
    def update_posture_status(
        self, state_type: str, title: str, detail: str
    ) -> None:
        """Cập nhật trạng thái và màu sắc phản hồi tư thế từ AI/CV."""
        self.status_card.set_posture_status(state_type, title, detail)

    def _apply_styles(self) -> None:
        """Nạp kiểu dáng từ file style.qss."""
        stylesheet = load_stylesheet()
        if stylesheet:
            self.setStyleSheet(stylesheet)


def run() -> int:
    """Khởi chạy cửa sổ chính của ứng dụng."""
    app = QApplication.instance() or QApplication([])
    app.setApplicationName("Tư thế AI")
    window = MainWindow()
    window.show()
    return app.exec()
