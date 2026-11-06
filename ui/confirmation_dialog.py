"""Hộp xác nhận dùng chung, đồng bộ chủ đề và cỡ chữ của cửa sổ cha."""

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
)


class ConfirmationDialog(QDialog):
    def __init__(self, title: str, message: str, action: str,
                 parent: QWidget) -> None:
        super().__init__(parent)
        self.setObjectName("confirmationDialog")
        self.setWindowTitle(title)
        self.setWindowFlags(Qt.WindowType.Dialog | Qt.WindowType.FramelessWindowHint)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setModal(True)
        # Tăng độ rộng theo cỡ chữ đang dùng để nội dung không bị ép dòng.
        self.setFixedWidth(520 if parent.property("largeText") else 460)

        outer = QVBoxLayout(self)
        outer.setContentsMargins(1, 1, 1, 1)
        panel = QFrame()
        panel.setObjectName("confirmationPanel")
        outer.addWidget(panel)
        layout = QVBoxLayout(panel)
        layout.setContentsMargins(26, 24, 26, 24)
        layout.setSpacing(14)

        heading = QLabel(title)
        heading.setObjectName("confirmationTitle")
        heading.setWordWrap(True)
        heading.setTextFormat(Qt.TextFormat.PlainText)
        layout.addWidget(heading)
        description = QLabel(message)
        description.setObjectName("confirmationDescription")
        description.setWordWrap(True)
        description.setTextFormat(Qt.TextFormat.PlainText)
        layout.addWidget(description)

        layout.addSpacing(8)
        buttons = QHBoxLayout()
        buttons.setSpacing(10)
        buttons.addStretch(1)
        self.cancel_button = QPushButton("Hủy")
        self.cancel_button.setObjectName("confirmationCancel")
        self.cancel_button.setAutoDefault(False)
        self.cancel_button.setDefault(True)
        self.cancel_button.clicked.connect(self.reject)
        self.confirm_button = QPushButton(action)
        self.confirm_button.setObjectName("confirmationAccept")
        self.confirm_button.setAutoDefault(False)
        self.confirm_button.clicked.connect(self.accept)
        for button in (self.cancel_button, self.confirm_button):
            button.setCursor(Qt.CursorShape.PointingHandCursor)
            buttons.addWidget(button)
        layout.addLayout(buttons)
        self.cancel_button.setFocus()
