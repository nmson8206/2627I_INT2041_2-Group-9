from computer_vision.camera_manager import CameraManager
from backend.alert_policy import AlertPolicy

from threading import Event

from PySide6.QtCore import QThread, Signal
from PySide6.QtGui import QImage

class MonitorWorker(QThread):
    camera_opened = Signal()
    frame_ready = Signal(QImage)
    error_occurred = Signal(str)

    alert_triggered = Signal(str)
    def __init__(self,
                 camera_index: int = 0,
                 target_fps: float = 30,
                 parent=None,
                 ) -> None:
        super().__init__(parent)

        if target_fps <= 0:
            raise ValueError("target_fps must be a positive integer")

        self.camera_index = camera_index
        self.frame_interval = 1.0/target_fps
        self.stop_event = Event()

        self.alert_policy = AlertPolicy(time = 5.0, cooldown = 30.0)

    def stop(self) -> None:
        self.stop_event.set()

    def run(self) -> None:
        camera = CameraManager(self.camera_index)

        try:
            if not camera.open():
                if not self.stop_event.is_set():
                    self.error_occurred.emit(f"Failed to open camera {self.camera_index}")

                return

            if self.stop_event.is_set():
                return

            self.camera_opened.emit()
            consecutive_failures = 0

            while not self.stop_event.is_set():
                success, frame = camera.read()

                if self.stop_event.is_set():
                    break

                if not success:
                    consecutive_failures += 1

                    if consecutive_failures >= 10:
                        self.error_occurred.emit("khong doc duoc hinh anh camera")
                        break

                else:
                    consecutive_failures = 0

                    is_bad_posture = False
                    if self.alert_policy.evaluate(is_bad_posture):
                        self.alert_triggered.emit("Ngồi thằng lên bro")

                    height, width = frame.shape[:2]
                    image = QImage(
                        frame.data,
                        width,
                        height,
                        frame.strides[0],
                        QImage.Format.Format_BGR888,
                    ).copy()

                    self.frame_ready.emit(image)

                if self.stop_event.wait(self.frame_interval):
                    break

        except Exception as error:
            if not self.stop_event.is_set():
                self.error_occurred.emit(str(error))

        finally:
            camera.release()
