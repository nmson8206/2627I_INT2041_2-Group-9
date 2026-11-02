
from PySide6.QtCore import QObject, Slot

from backend.monitor_worker import MonitorWorker

class AppController(QObject):
    def __init__(self, window):
        super().__init__(window)

        self.window = window

        self.worker = None

        self.stopping = False

        self.window.start_requested.connect(self.start_monitoring)
        self.window.stop_requested.connect(self.stop_monitoring)
        self.window.pause_requested.connect(self.pause_preview)
        self.window.resume_requested.connect(self.resume_preview)

    @Slot()
    def start_monitoring(self):

        if self.worker is not None:
            return

        self.stopping = False

        camera_index = self.window.camera_selector.currentIndex()

        self.worker = MonitorWorker(
            camera_index=camera_index,
            target_fps=15,
            parent=self,
        )

        self.worker.camera_opened.connect(self.on_camera_opened)
        self.worker.frame_ready.connect(self.window.set_video_frame)
        self.worker.error_occurred.connect(self.on_camera_error)
        self.worker.finished.connect(self.on_worker_finished)

        self.worker.start()

    @Slot()
    def on_camera_opened(self):

        if self.stopping:
            return

        self.window.set_monitoring(True)

    @Slot()
    def stop_monitoring(self):
        self.stopping = True

        if self.worker is not None:
            self.worker.stop()
        else:
            self.window.set_monitoring(False)

    @Slot(str)
    def on_camera_error(self, message):
        self.stopping = True
        self.window.show_error(message)

        if self.worker is not None:
            self.worker.stop()

    @Slot()
    def on_worker_finished(self):

        old_worker = self.worker
        self.worker = None

        self.window.set_monitoring(False)
        self.window.camera_selector.setEnabled(True)

        if old_worker is not None:
            old_worker.deleteLater()

    @Slot()
    def pause_preview(self):
        if self.worker is not None and not self.stopping:
            self.window.set_monitoring(True, True)

    @Slot()
    def resume_preview(self):
        if self.worker is not None and not self.stopping:
            self.window.set_monitoring(True, False)

    def shutdown(self):
        self.stop_monitoring()

        if self.worker is None:
            return True

        return self.worker.wait(3000)