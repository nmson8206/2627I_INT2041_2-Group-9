"""Lời nhắc không chặn ứng dụng; chỉ đếm nghỉ sau khi người dùng bắt đầu."""

import math
import time

from PySide6.QtCore import QEvent, Qt, QTimer, Signal
from PySide6.QtWidgets import QLabel

from backend.eye_break_policy import EyeBreakPolicy

from .confirmation_dialog import ConfirmationDialog


class EyeBreakDialog(ConfirmationDialog):
    rest_started = Signal()

    def __init__(self, parent):
        super().__init__(
            "Đến lúc nghỉ mắt",
            "Hãy rời mắt khỏi màn hình và nhìn một vật ở xa khoảng 6 mét "
            "trong ít nhất 20 giây. Chớp mắt tự nhiên và thư giãn vai.\n\n"
            "Theo khuyến nghị 20–20–20 của AOA. Bạn không cần nhìn vào bộ đếm khi nghỉ.",
            "Bắt đầu nghỉ 20 giây", parent,
        )
        self.setModal(False)
        self.setWindowFlag(Qt.WindowType.WindowStaysOnTopHint, True)
        self.setAccessibleName("Nhắc nghỉ mắt")
        self.cancel_button.setText("Bỏ qua lần này")
        self.confirm_button.clicked.disconnect()
        self.confirm_button.clicked.connect(self._start_rest)
        self.countdown = QLabel("Chọn bắt đầu khi bạn sẵn sàng nghỉ.")
        self.countdown.setObjectName("confirmationDescription")
        self.countdown.setWordWrap(True)
        panel_layout = self.layout().itemAt(0).widget().layout()
        panel_layout.insertWidget(2, self.countdown)
        self._deadline = None
        self.timer = QTimer(self)
        self.timer.setInterval(200)
        self.timer.timeout.connect(self._update_countdown)
        self.finished.connect(self.timer.stop)

    def _fit_content(self):
        # QLabel có word-wrap cần tính chiều cao theo độ rộng thực tế của hộp.
        self.layout().activate()
        height = max(self.sizeHint().height(), self.layout().totalHeightForWidth(self.width()))
        self.setMinimumHeight(height)
        self.resize(self.width(), height)

    def showEvent(self, event):
        super().showEvent(event)
        self._fit_content()

    def changeEvent(self, event):
        super().changeEvent(event)
        if self.isVisible() and event.type() in (QEvent.Type.FontChange, QEvent.Type.StyleChange):
            QTimer.singleShot(0, self._fit_content)

    def _start_rest(self):
        if self._deadline is not None:
            return
        self._deadline = time.monotonic() + EyeBreakPolicy.REST_SECONDS
        self.confirm_button.setEnabled(False)
        self.confirm_button.setText("Đang nghỉ mắt…")
        self.rest_started.emit()
        self._update_countdown()
        self.timer.start()

    def _update_countdown(self):
        remaining = max(0, math.ceil(self._deadline - time.monotonic()))
        if not remaining:
            self.accept()
            return
        self.countdown.setText(f"Còn {remaining} giây — hãy nhìn ra xa màn hình.")
