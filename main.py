
import sys

from PySide6.QtWidgets import QApplication

from backend.app_controller import AppController

# TODO: Thay bang import thuc te trong repo
# from ui.main_window import MainWindow
# from computer_vision.cv_pipeline import CVPipeline
# from AI_ML.ai_engine import AIEngine


def create_cv_pipeline():

    #Khoi tao CV Pipeline.
    #Can thay bang class va constructor thuc te.
    raise NotImplementedError(
        "Chua ket noi CVPipeline thuc te"
    )


def create_ai_engine():

    #Khoi tao AI Engine.
    #Can thay bang class va constructor thuc te.
    raise NotImplementedError(
        "Chua ket noi AI Engine thuc te"
    )


def main():
    app = QApplication(sys.argv)

    # 1. Khoi tao giao dien
    # Thay MainWindow bang class UI thuc te
    window = MainWindow()

    # 2. Khoi tao CV va AI
    cv_pipeline = create_cv_pipeline()
    ai_engine = create_ai_engine()

    # 3. Khoi tao Backend Controller
    controller = AppController(
        window=window,
        cv_pipeline=cv_pipeline,
        ai_engine=ai_engine,
    )

    # Giu tham chieu Controller
    window.controller = controller

    # 4. Hien thi giao dien
    window.show()

    # 5. Chay ung dung
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
