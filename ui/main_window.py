"""Cửa sổ chính của ứng dụng theo dõi và nhắc nhở tư thế.

File này đóng vai trò điều phối (Orchestrator):
- Ráp nối thanh Sidebar (Gemini Rail), HeaderWidget, QStackedWidget các trang, và FooterWidget.
- Chuyển đổi mượt mà giữa 3 phân hệ:
  1. Theo dõi trực tiếp (Khung camera 16:9 & thẻ trạng thái)
  2. Lịch sử & Thống kê (Dành sẵn trang trống để thành viên nhóm tự code)
  3. Cài đặt hệ thống (Dành sẵn trang trống để thành viên nhóm tự code)
- Cung cấp cổng nhận dữ liệu từ Backend/AI: set_video_frame() và update_posture_status().
- Nạp bảng mã kiểu dáng giao diện từ file style.qss.
"""

from pathlib import Path

from PySide6.QtCore import Signal, Slot
from PySide6.QtGui import QImage
from PySide6.QtWidgets import (
    QApplication,
    QHBoxLayout,
    QMainWindow,
    QSizePolicy,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
    QTableWidget, QTableWidgetItem,QHeaderView
)
from datetime import datetime

from backend.app_controller import AppController
from backend.contracts import PostureResult
from .footer import FooterWidget
from .header import HeaderWidget
from .sidebar import COLLAPSED_WIDTH, EXPANDED_WIDTH, SidebarWidget
from .status_card import StatusCardWidget
from .video_card import VideoCardWidget

STYLE_PATH = Path(__file__).parent / "style.qss"


def load_stylesheet() -> str:
    """Đọc file QSS riêng biệt để tách mã kiểu dáng khỏi logic Python."""
    if STYLE_PATH.exists():
        try:
            return STYLE_PATH.read_text(encoding="utf-8").replace(
                "{{ICONS_DIR}}", (STYLE_PATH.parent / "icons").as_posix()
            )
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

    def __init__(self, cv_pipeline, ai_engine) -> None:
        super().__init__()
        self._last_error: str | None = None
        self._last_result_frame_id = -1

        self.setWindowTitle("Hệ thống theo dõi tư thế ngồi")
        self.setMinimumSize(1040, 680)
        self.resize(1280, 820)

        central = QWidget()
        central.setObjectName("appRoot")
        self.setCentralWidget(central)

        # Bố cục ngang tổng thể: Sidebar bên trái + Vùng làm việc chính bên phải
        app_layout = QHBoxLayout(central)
        app_layout.setContentsMargins(0, 0, 0, 0)
        app_layout.setSpacing(0)

        # 1. Thanh điều hướng bên trái (Sidebar trượt phong cách Google Gemini)
        self.sidebar = SidebarWidget()
        app_layout.addWidget(self.sidebar)

        # 2. Vùng làm việc chính bên phải
        main_area = QWidget()
        main_area.setObjectName("mainArea")
        main_layout = QVBoxLayout(main_area)
        main_layout.setContentsMargins(28, 24, 28, 24)
        main_layout.setSpacing(20)

        self.header = HeaderWidget()
        main_layout.addWidget(self.header)

        # QStackedWidget quản lý 3 trang chức năng
        self.pages = QStackedWidget()

        # Trang 0: Giao diện chính / Theo dõi trực tiếp (Camera + Trạng thái)
        self.page_tracking = self._build_tracking_page()
        # Trang 1: Lịch sử & Thống kê (để trống để thành viên nhóm tự code tiếp)
        self.page_analytics = self._build_analytics_page()
        # Trang 2: Cài đặt hệ thống (để trống để thành viên nhóm tự code tiếp)
        self.page_settings = QWidget()

        self.pages.addWidget(self.page_tracking)   # Index 0
        self.pages.addWidget(self.page_analytics)  # Index 1
        self.pages.addWidget(self.page_settings)   # Index 2
        main_layout.addWidget(self.pages, 1)

        self.footer = FooterWidget()
        main_layout.addWidget(self.footer)

        app_layout.addWidget(main_area, 1)

        # Kết nối các tín hiệu
        self._connect_signals()

        # Thiết lập alias tương thích ngược cho backend
        self._setup_compatibility_aliases()

        self._apply_styles()
        # Đủ chỗ cho video và thẻ trạng thái ngay cả khi mở rộng sidebar.
        expanded_minimum = (
            self.minimumSizeHint().width() + EXPANDED_WIDTH - COLLAPSED_WIDTH
        )
        self.setMinimumWidth(max(self.minimumWidth(), expanded_minimum))

        self.controller = AppController(self,cv_pipeline, ai_engine)
        self._load_history()
    def showEvent(self, event) -> None:  # noqa: N802 - Qt override
        super().showEvent(event)
        # Qt hoàn tất kích thước chữ/widget theo QSS khi cửa sổ được hiển thị.
        self.setMinimumWidth(max(
            self.minimumWidth(),
            self.minimumSizeHint().width() + EXPANDED_WIDTH - self.sidebar.width(),
        ))

    def _build_tracking_page(self) -> QWidget:
        """Dựng trang theo dõi trực tiếp gồm khung video camera và bảng trạng thái."""
        page = QWidget()
        body = QHBoxLayout(page)
        body.setContentsMargins(0, 0, 0, 0)
        body.setSpacing(20)

        self.video_card = VideoCardWidget()
        self.video_card.setSizePolicy(
            QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding
        )
        self.status_card = StatusCardWidget()
        self.status_card.setFixedWidth(290)

        body.addWidget(self.video_card, 1)
        body.addWidget(self.status_card)
        return page

    def _connect_signals(self) -> None:
        """Kết nối tín hiệu giữa Sidebar, VideoCard, Header và phát ra ngoài."""
        # Chuyển trang từ Sidebar
        self.sidebar.page_changed.connect(self._on_page_changed)

        # Tín hiệu điều khiển camera
        self.video_card.start_requested.connect(self._on_start)
        self.video_card.pause_requested.connect(self._on_pause)
        self.video_card.resume_requested.connect(self._on_resume)
        self.video_card.stop_requested.connect(self._on_stop)
        self.video_card.camera_changed.connect(self.camera_changed)

    def _setup_compatibility_aliases(self) -> None:
        """Alias để backend hoặc test code truy cập dễ dàng."""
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
    # ĐIỀU PHỐI CHUYỂN TRANG
    # ==========================================================================
    def _on_page_changed(self, index: int) -> None:
        """Chuyển đổi giao diện khi người dùng bấm trên thanh Sidebar."""
        self.pages.setCurrentIndex(index)

        if index == 0:
            self.header.page_title.setText("Theo dõi tư thế ngồi")
            self.header.page_subtitle.setText(
                "Giữ tư thế thoải mái trong lúc học tập và làm việc."
            )
            self._load_history()
            self.header.connection_badge.show()
        elif index == 1:
            self.header.page_title.setText("Lịch sử & Thống kê")
            self.header.page_subtitle.setText(
                "Theo dõi lịch sử và các chỉ số thống kê phiên làm việc."
            )
            self.header.connection_badge.hide()
        elif index == 2:
            self.header.page_title.setText("Cài đặt hệ thống")
            self.header.page_subtitle.setText(
                "Cấu hình thiết bị camera và thông số ngưỡng cảnh báo."
            )
            self.header.connection_badge.hide()

    # ==========================================================================
    # ĐIỀU PHỐI TRẠNG THÁI CAMERA
    # ==========================================================================
    def _on_start(self) -> None:
        self._last_error = None
        self._last_result_frame_id = -1
        self.status_card.clear_warning()
        self.header.set_connection_status("Đang kết nối camera", "idle")
        self.status_card.set_posture_status(
            "idle", "Đang kết nối", "Đang chờ hệ thống bắt đầu theo dõi."
        )
        self.start_requested.emit()

    def _on_pause(self) -> None:
        self.status_card.clear_warning()
        self.header.set_connection_status("Đang tạm dừng", "paused")
        self.status_card.set_posture_status(
            "idle", "Đang tạm dừng", "Đang chờ hệ thống xác nhận."
        )
        self.pause_requested.emit()

    def _on_resume(self) -> None:
        self.status_card.clear_warning()
        self.header.set_connection_status("Đang tiếp tục", "paused")
        self.status_card.set_posture_status(
            "idle", "Đang tiếp tục", "Đang chờ hệ thống xác nhận."
        )
        self.resume_requested.emit()

    def _on_stop(self) -> None:
        self.status_card.clear_warning()
        self.header.set_connection_status("Đang kết thúc", "paused")
        self.status_card.set_posture_status(
            "idle", "Đang kết thúc", "Đang chờ hệ thống dừng theo dõi."
        )
        self.stop_requested.emit()

    @Slot(bool)
    @Slot(bool, bool)
    def set_monitoring(self, active: bool, paused: bool = False) -> None:
        """Backend gọi sau khi xác nhận start/resume/pause/stop (không phát lệnh).

        True: đang chạy; (True, True): đã tạm dừng; False: đã dừng và
        giải phóng tài nguyên. Khi lỗi, backend cần xác nhận đã dừng trước
        khi UI cho bắt đầu lại. Hàm này không mở/đóng camera.
        """
        state = "paused" if active and paused else "monitoring" if active else "idle"
        if state == self.video_card.tracking_state:
            return
        self.video_card.set_tracking_state(state)
        self.status_card.clear_warning()
        if not active and self._last_error is not None:
            self.show_error(self._last_error)
        elif not active:
            self.header.set_connection_status("Camera chưa kết nối", "idle")
            self.status_card.reset_status()
        elif paused:
            self.header.set_connection_status("Đã tạm dừng", "paused")
            self.status_card.set_posture_status(
                "idle", "Đã tạm dừng", "Nhấn tiếp tục để theo dõi trở lại."
            )
        else:
            self.header.set_connection_status("Đang chờ luồng video", "active")
            self.status_card.set_posture_status(
                "idle", "Đang chờ đánh giá", "Chưa có kết quả đánh giá tư thế."
            )

    @Slot(str)
    def show_error(self, message: str) -> None:
        """Hiện thông điệp cho người dùng do backend cung cấp, không tự retry.

        Nếu phiên chưa dừng, giữ khóa bắt đầu để tránh mở hai phiên.
        Backend gọi set_monitoring(False) sau khi dừng an toàn.
        """
        self._last_error = message
        self.status_card.clear_warning()
        if self.video_card.tracking_state != "idle":
            self.video_card.set_tracking_state("error")
        self.video_card.clear_frame(
            "Không có hình ảnh camera.\nKiểm tra kết nối và quyền truy cập camera."
        )
        self.header.set_connection_status("Không thể theo dõi", "alert")
        self.status_card.set_posture_status(
            "alert", "Không thể theo dõi", message
        )

    @Slot(QImage)
    def set_video_frame(self, frame: QImage) -> None:
        """Nhận QImage; backend/CV chịu trách nhiệm chuyển đổi ảnh đầu vào."""
        if not self.video_card.accepts_updates or frame.isNull():
            return
        self.video_card.set_frame(frame)
        self.header.set_connection_status("Đang nhận video", "active")

    @Slot(QImage)
    def show_frame(self, frame: QImage) -> None:
        """Tên hàm tương thích đặc tả backend, giữ set_video_frame hiện có."""
        self.set_video_frame(frame)

    @Slot(str, str, str)
    def update_posture_status(
        self, state_type: str, title: str, detail: str
    ) -> None:
        """Bỏ qua kết quả đến muộn sau khi pause/stop hoặc khi đang lỗi."""
        if self.video_card.accepts_updates:
            self.status_card.set_posture_status(state_type, title, detail)

    @Slot(object)
    def show_result(self, result: PostureResult) -> None:
        """Backend truyền PostureResult; bỏ kết quả cũ/đảo thứ tự trong phiên."""
        if not self.video_card.accepts_updates:
            return
        if result.frame_id <= self._last_result_frame_id:
            return
        self._last_result_frame_id = result.frame_id
        self.status_card.set_result(result)

    @Slot(str)
    def show_warning(self, message: str) -> None:
        """Backend sở hữu điều kiện cảnh báo/cooldown, UI chỉ hiển thị event."""
        if self.video_card.accepts_updates and message.strip():
            self.status_card.show_warning(message.strip())

    def _apply_styles(self) -> None:
        """Nạp kiểu dáng từ file style.qss."""
        stylesheet = load_stylesheet()
        if stylesheet:
            self.setStyleSheet(stylesheet)

    def closeEvent(self, event):
        if self.controller.shutdown():
            event.accept()
        else:
            self.show_error("Camera đang dừng. Vui lòng chờ rồi đóng cửa sổ lại.")
            event.ignore()

    def run() -> int:
        """Khởi chạy cửa sổ chính của ứng dụng."""
        app = QApplication.instance() or QApplication([])
        app.setApplicationName("Hệ thống theo dõi tư thế ngồi")
        window = MainWindow()
        window.show()
        return app.exec()
    def _build_analytics_page(self):
        page = QWidget()
        layout = QVBoxLayout(page)

        self.history_table = QTableWidget()
        self.history_table.setColumnCount(6)
        self.history_table.setHorizontalHeaderLabels([
            "Thời điểm", "Tổng (s)", "GOOD (s)",
            "BAD (s)", "GOOD (%)", "Cảnh báo"
        ])

        self.history_table.horizontalHeader().setSectionResizeMode(
            QHeaderView.ResizeMode.Stretch
        )

        layout.addWidget(self.history_table)
        return page


    def _load_history(self):
        sessions = self.controller.get_session_history()
        print("DEBUG HISTORY:", sessions)
        sessions = self.controller.get_session_history()
        self.history_table.setRowCount(len(sessions))

        for row, session in enumerate(sessions):
            created_at = datetime.fromisoformat(
                session["created_at"]
            ).astimezone().strftime("%d/%m/%Y %H:%M")

            values = [
                created_at,
                f'{session["total_time"]:.1f}',
                f'{session["good_time"]:.1f}',
                f'{session["bad_time"]:.1f}',
                f'{session["good_percentage"]:.1f}%',
                str(session["alert_count"])
            ]

            for col, value in enumerate(values):
                self.history_table.setItem(
                    row, col, QTableWidgetItem(value)
                )
