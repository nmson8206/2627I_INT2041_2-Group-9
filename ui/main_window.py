"""Cửa sổ chính của ứng dụng theo dõi và nhắc nhở tư thế.

File này đóng vai trò điều phối (Orchestrator):
- Ráp nối thanh Sidebar, HeaderWidget, QStackedWidget các trang, và FooterWidget.
- Chuyển đổi mượt mà giữa 3 phân hệ:
  1. Theo dõi trực tiếp (Khung camera 16:9 & thẻ trạng thái)
  2. Lịch sử & Thống kê (Lọc, tổng hợp và xuất lịch sử phiên)
  3. Cài đặt giao diện và bố cục các tùy chọn hệ thống
- Cung cấp cổng nhận dữ liệu từ Backend/AI: set_video_frame() và update_posture_status().
- Nạp bảng mã kiểu dáng giao diện từ file style.qss.
"""

import sqlite3
from pathlib import Path

from PySide6.QtCore import QSettings, Qt, QTimer, Signal, Slot, QEvent
from PySide6.QtGui import QImage
from PySide6.QtWidgets import (
    QApplication,
    QDialog,
    QHBoxLayout,
    QMainWindow,
    QSizePolicy,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from backend.app_controller import AppController
from backend.contracts import PostureResult, SessionStatistics

from .analytics_page import AnalyticsPage, duration, format_percentage, good_percentage
from .appearance import build_stylesheet
from .confirmation_dialog import ConfirmationDialog
from .eye_break_dialog import EyeBreakDialog
from .footer import FooterWidget
from .header import HeaderWidget
from .settings_page import SettingsPage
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
    eye_break_started = Signal()
    eye_break_dismissed = Signal()

    def __init__(
        self,
        cv_pipeline=None,
        ai_engine=None,
        appearance_settings: QSettings | None = None,
        *,
        initial_settings=None,
        settings_load_failed=False,
    ) -> None:
        if isinstance(cv_pipeline, QSettings) and appearance_settings is None:
            appearance_settings = cv_pipeline
            cv_pipeline = None
        super().__init__()
        # Lưu tùy chọn giao diện/cửa sổ; không dùng kho này cho camera/AI/backend.
        self._appearance_settings = appearance_settings if appearance_settings is not None else QSettings("Group9", "PostureMonitor")
        self._theme = self._appearance_settings.value("appearance/theme", "light")
        self._font_size = self._appearance_settings.value("appearance/font_size", "standard")
        if self._theme not in {"light", "dark", "system"}:
            self._theme = "light"
        if self._font_size not in {"standard", "large"}:
            self._font_size = "standard"
        self._confirm_exit = self._appearance_settings.value("window/confirm_exit", True, type=bool)
        self.history_notice = ""
        self._last_error: str | None = None
        self._last_result_frame_id = -1
        self.eye_break_dialog = None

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

        # 1. Thanh điều hướng bên trái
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
        # Trang 1: Lịch sử & Thống kê
        self.page_analytics = self._build_analytics_page()
        # Trang 2: Chủ đề/cỡ chữ hoạt động độc lập với backend.
        self.page_settings = SettingsPage()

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

        self.page_settings.set_appearance(self._theme, self._font_size)
        self.page_settings.appearance_changed.connect(self._change_appearance)
        self.page_settings.set_confirm_exit(self._confirm_exit)
        self.page_settings.confirm_exit_changed.connect(self._change_confirm_exit)
        self.page_settings.restore_settings_requested.connect(self._restore_settings)
        QApplication.styleHints().colorSchemeChanged.connect(self._system_theme_changed)
        self._apply_styles()
        # Đủ chỗ cho video và thẻ trạng thái ngay cả khi mở rộng sidebar.
        expanded_minimum = (
            self.minimumSizeHint().width() + EXPANDED_WIDTH - COLLAPSED_WIDTH
        )
        self.setMinimumWidth(max(self.minimumWidth(), expanded_minimum))

        self.controller = AppController(
            self,
            cv_pipeline,
            ai_engine,
            initial_settings=initial_settings,
            settings_load_failed=settings_load_failed
        )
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
        QTimer.singleShot(0, self._fit_appearance_layout)

        if index == 0:
            self.header.page_title.setText("Theo dõi tư thế ngồi")
            self.header.page_subtitle.setText(
                "Giữ tư thế thoải mái trong lúc học tập và làm việc."
            )
            self.header.connection_badge.show()
        elif index == 1:
            self._load_history()
            self.header.page_title.setText("Thói quen ngồi của bạn")
            self.header.page_subtitle.setText(
                "Xem lại tư thế và các phiên theo dõi của bạn."
            )
            self.header.connection_badge.hide()
        elif index == 2:
            self.header.page_title.setText("Cài đặt hệ thống")
            self.header.page_subtitle.setText(
                "Tùy chỉnh giao diện, nhắc nhở và dữ liệu phiên."
            )
            self.header.connection_badge.hide()

    # ==========================================================================
    # ĐIỀU PHỐI TRẠNG THÁI CAMERA
    # ==========================================================================
    def _on_start(self) -> None:
        self._last_error = None
        self._last_result_frame_id = -1
        self.status_card.clear_warning()
        self.show_statistics(SessionStatistics())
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
        self._last_result_frame_id = -1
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
        QTimer.singleShot(0, self._fit_appearance_layout)

    @Slot(str)
    def show_session_save_error(self, message: str) -> None:
        from PySide6.QtWidgets import QMessageBox

        QMessageBox.warning(
            self,
            "Không lưu được phiên",
            message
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

    @Slot(str, str)
    def _change_appearance(self, theme: str, font_size: str) -> None:
        self._theme, self._font_size = theme, font_size
        self._apply_styles()
        self._appearance_settings.setValue("appearance/theme", theme)
        self._appearance_settings.setValue("appearance/font_size", font_size)
        self._appearance_settings.sync()
        QTimer.singleShot(0, self._fit_appearance_layout)

    @Slot()
    def show_eye_break(self) -> None:
        if self.eye_break_dialog is not None or not self.video_card.accepts_updates:
            return
        dialog = EyeBreakDialog(self)
        self.eye_break_dialog = dialog
        dialog.rest_started.connect(self.eye_break_started)
        dialog.rest_started.connect(self.status_card.clear_warning)
        dialog.finished.connect(self._eye_break_finished)
        dialog.show()
        dialog.raise_()
        QApplication.alert(self, 5000)

    @Slot(str)
    def show_eye_break_status(self, message: str) -> None:
        self.status_card.eye_break_summary.setText(message)

    def _eye_break_finished(self, _result) -> None:
        dialog = self.eye_break_dialog
        self.eye_break_dialog = None
        self.eye_break_dismissed.emit()
        if dialog is not None:
            dialog.deleteLater()

    def close_eye_break(self) -> None:
        if self.eye_break_dialog is not None:
            self.eye_break_dialog.reject()

    @Slot(bool)
    def _change_confirm_exit(self, enabled: bool) -> None:
        self._confirm_exit = enabled
        self._appearance_settings.setValue("window/confirm_exit", enabled)
        self._appearance_settings.sync()

    def _confirm_action(self, title: str, text: str, action: str) -> bool:
        dialog = ConfirmationDialog(title, text, action, self)
        try:
            return dialog.exec() == QDialog.DialogCode.Accepted
        finally:
            dialog.deleteLater()

    @Slot()
    def _restore_settings(self) -> None:
        if self._confirm_action(
            "Khôi phục cài đặt?",
            "Khôi phục giao diện, nhắc nhở và xác nhận thoát? Lịch sử phiên được giữ nguyên.",
            "Khôi phục",
        ):
            self.page_settings.set_appearance("light", "standard")
            self._change_appearance("light", "standard")
            self.page_settings.set_confirm_exit(True)
            self._change_confirm_exit(True)
            # Lấy cấu hình mặc định từ AppController
            defaults = self.controller.default_settings()

            # Lưu giá trị mặc định vào JSON
            self.controller.save_reminders(
                defaults.warning_after_seconds,
                defaults.warning_cooldown_seconds
            )
            # Cập nhật giao diện theo giá trị thực tế đã lưu
            self.page_settings.set_reminders(
                self.controller.settings.warning_after_seconds,
                self.controller.settings.warning_cooldown_seconds
            )
            self.controller.save_eye_break(
                defaults.eye_break_enabled, defaults.eye_break_interval_minutes
            )
            self.page_settings.set_eye_break(
                self.controller.settings.eye_break_enabled,
                self.controller.settings.eye_break_interval_minutes
            )

    def _system_theme_changed(self, _scheme) -> None:
        if self._theme == "system":
            self._apply_styles()

    def _apply_styles(self) -> None:
        dark = self._theme == "dark" or (
            self._theme == "system"
            and QApplication.styleHints().colorScheme() == Qt.ColorScheme.Dark
        )
        self.setStyleSheet(build_stylesheet(load_stylesheet(), dark, self._font_size == "large"))
        self.page_analytics.set_dark_mode(dark)
        self.sidebar.set_dark_mode(dark)
        self.setProperty("darkMode", dark)
        self.setProperty("largeText", self._font_size == "large")

    def _fit_appearance_layout(self) -> None:
        # Cho chữ lớn đủ chỗ; ảnh đang hiển thị cũng được căn lại sau khi layout đổi.
        margins = self.pages.parentWidget().layout().contentsMargins()
        tracking_width = (
            EXPANDED_WIDTH + margins.left() + margins.right()
            + self.video_card.minimumSizeHint().width()
            + self.page_tracking.layout().spacing() + self.status_card.width()
        )
        self.setMinimumWidth(max(
            1040, tracking_width,
            self.minimumSizeHint().width() + EXPANDED_WIDTH - self.sidebar.width()
        ))
        self.setMinimumHeight(max(680, self.minimumSizeHint().height()))

    def changeEvent(self, event):
        super().changeEvent(event)

        if event.type() == QEvent.Type.WindowStateChange:
            if hasattr(self, "controller"):
                self.controller.set_preview_enabled(
                    not self.isMinimized()
                )

    def closeEvent(self, event):
        if self._confirm_exit and self.video_card.tracking_state not in {"idle", "stopping"}:
            if not self._confirm_action(
                "Kết thúc phiên và thoát?",
                "Phiên theo dõi chưa kết thúc. Bạn có muốn dừng theo dõi và thoát ứng dụng?",
                "Dừng và thoát",
            ):
                event.ignore()
                return
        if self.controller.shutdown():
            event.accept()
        else:
            self.show_error("Camera đang dừng. Vui lòng chờ rồi đóng cửa sổ lại.")
            event.ignore()

    def _build_analytics_page(self):
        page = AnalyticsPage()
        page.reload_requested.connect(self._load_history)
        page.tracking_requested.connect(self.sidebar.btn_tracking.click)
        self.history_table = page.table
        return page

    def _load_history(self):
        try:
            self.page_analytics.set_sessions(
                self.controller.get_session_history(), notice=self.history_notice
            )
        except (OSError, ValueError, sqlite3.Error):
            self.page_analytics.show_error("Không thể mở lịch sử lúc này. Hãy thử tải lại.")

    def show_statistics(self, statistics: SessionStatistics) -> None:
        percentage = format_percentage(good_percentage(
            statistics.good_seconds, statistics.bad_seconds, statistics.total_seconds
        ))
        self.status_card.session_summary.setText(
            f"Thời gian theo dõi  {duration(statistics.total_seconds)}\n"
            f"Tỷ lệ phù hợp  {percentage}\n"
            f"Lần nhắc  {statistics.warning_count}"
            if statistics.total_seconds or statistics.warning_count
            else "Chưa có dữ liệu thống kê phiên."
        )



def run() -> int:
    """Khởi chạy cửa sổ chính của ứng dụng."""
    app = QApplication.instance() or QApplication([])
    app.setApplicationName("Hệ thống theo dõi tư thế ngồi")
    window = MainWindow()
    window.show()
    return app.exec()
