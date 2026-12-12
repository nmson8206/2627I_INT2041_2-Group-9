#  .\.venv\Scripts\python.exe main.py
import sys

from pathlib import Path
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import (
    QApplication,
    QMenu,
    QStyle,
    QSystemTrayIcon
)

from ui.main_window import MainWindow
from computer_vision.cv_pipeline import CVPipeline
from AI_ML.posture6_service import Posture6Classifier
from backend.paths import resource_path
from backend.app_controller import AppController
from backend.settings import SettingsRepository

def main():
    app = QApplication(sys.argv)

    icon_path = resource_path("assets/app.ico")
    app_icon = QIcon(str(icon_path))
    app.setApplicationName("PostureAI")
    app.setWindowIcon(app_icon)

    cv_pipeline = None   #chưa khởi tạo tìa nguyên nào , dùng None để kiểm tra khi giải phóng TN
    ai_engine = None
    try:
        defaults = AppController.default_settings()
        settings_repo = SettingsRepository()
        settings_load_failed = False

        try:
            settings = settings_repo.load(defaults)
        except (OSError, ValueError, TypeError):
            settings = defaults
            settings_load_failed = True

        cv_pipeline = CVPipeline()

        ai_engine = Posture6Classifier(
            model_path=resource_path(settings.model_path)
        )

        window = MainWindow(
            cv_pipeline,
            ai_engine,
            initial_settings=settings,
            settings_load_failed=settings_load_failed
        )

        if QSystemTrayIcon.isSystemTrayAvailable():
            app.setQuitOnLastWindowClosed(True)
            window._tray_enabled = True

            tray = QSystemTrayIcon(app_icon, window)

            tray.setToolTip("PostureAI - Theo dõi tư thế")

            menu = QMenu()

            def show_window():
                window.showNormal()
                window.raise_()
                window.activateWindow()

            def quit_app():
                if window.controller.shutdown():
                    tray.hide()
                    app.quit()
                else:
                    show_window()
                    window.show_error("Camera đang dừng, vui lòng thử lại.")

            menu.addAction("Mở PostureAI", show_window)
            menu.addAction("Thoát hoàn toàn", quit_app)

            tray.setContextMenu(menu)

            window.controller.warning_triggered.connect(
                lambda message: tray.showMessage(
                    "PostureAI - Cảnh báo tư thế",
                    message,
                    QSystemTrayIcon.MessageIcon.Warning,
                    5000
                )
            )
            window.controller.eye_break_triggered.connect(
                lambda: tray.showMessage(
                    "PostureAI - Đến lúc nghỉ mắt",
                    "Hãy nhìn ra xa khoảng 6 mét ít nhất 20 giây. "
                    "Mở PostureAI để bắt đầu nghỉ.",
                    QSystemTrayIcon.MessageIcon.Information,
                    10000
                )
            )

            tray.show()
        window.show()
        return app.exec()
    finally:
        try :
            if ai_engine is not None:
                close_ai = getattr(ai_engine, "close", None,)
                if callable(close_ai):
                    close_ai()
        finally:
            if cv_pipeline is not None:
                cv_pipeline.close()

if __name__ == "__main__":
    sys.exit(main())


