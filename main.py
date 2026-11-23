#  .\.venv\Scripts\python.exe main.py
import sys

from PySide6.QtWidgets import (
    QApplication,
    QMenu,
    QStyle,
    QSystemTrayIcon
)

from ui.main_window import MainWindow
from computer_vision.cv_pipeline import CVPipeline
from AI_ML.posture6_service import Posture6Classifier


def main():
    app = QApplication(sys.argv)

    cv_pipeline = None   #chưa khởi tạo tìa nguyên nào , dùng None để kiểm tra khi giải phóng TN
    ai_engine = None
    try:
        cv_pipeline = CVPipeline()
        ai_engine = Posture6Classifier()
        window = MainWindow (cv_pipeline, ai_engine)

        if QSystemTrayIcon.isSystemTrayAvailable():
            app.setQuitOnLastWindowClosed(True)
            window._tray_enabled = True

            tray = QSystemTrayIcon(
                app.style().standardIcon(QStyle.StandardPixmap.SP_ComputerIcon),
                window
            )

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

            tray.show()
        window.show()
        return app.exec()
    finally:
        try :
            if ai_engine is not None:
                close_ai = getattr(ai_engine, "close", None,)
                if callable(close_ai):
                    close_ai
        finally:
            if cv_pipeline is not None:
                cv_pipeline.close()

if __name__ == "__main__":
    sys.exit(main())


