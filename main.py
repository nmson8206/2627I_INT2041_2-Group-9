import sys

from PySide6.QtWidgets import QApplication
from PySide6.QtWidgets import QMenu, QStyle, QSystemTrayIcon

from ui.main_window import MainWindow
from computer_vision.cv_pipeline import CVPipeline
from AI_ML.model_service import RuleBasedPostureClassifier


def main():
    app = QApplication(sys.argv)

    cv_pipeline = CVPipeline()
    ai_engine = RuleBasedPostureClassifier()

    window = MainWindow(cv_pipeline, ai_engine)
    if QSystemTrayIcon.isSystemTrayAvailable():
        app.setQuitOnLastWindowClosed(False)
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

    try:
        return app.exec()
    finally:
        cv_pipeline.close()
        if hasattr(ai_engine, "close"):
            ai_engine.close()


if __name__ == "__main__":
    sys.exit(main())