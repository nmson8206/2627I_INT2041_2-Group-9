"""Cài đặt giao diện và nhắc nhở có phản hồi lưu rõ ràng."""

from PySide6.QtCore import Qt, Signal, QSignalBlocker
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QFrame,
    QHBoxLayout,
    QLabel,
    QListView,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QSpinBox,
    QStyledItemDelegate,
    QVBoxLayout,
    QWidget,
)


from .combo_box import StyledComboBox


class SettingsPage(QWidget):
    """Thay đổi chủ đề/cỡ chữ ngay; không phát lệnh camera hay backend."""

    reminders_changed = Signal(int, int)
    appearance_changed = Signal(str, str)
    restore_settings_requested = Signal()
    confirm_exit_changed = Signal(bool)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("settingsPage")
        page = QVBoxLayout(self)
        page.setContentsMargins(0, 0, 0, 0)
        page.setSpacing(16)

        scroll = QScrollArea()
        scroll.setObjectName("settingsScroll")
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        content = QWidget()
        content.setObjectName("settingsContent")
        content_layout = QHBoxLayout(content)
        content_layout.setContentsMargins(12, 4, 18, 24)
        column = QWidget()
        column.setObjectName("settingsColumn")
        column.setMaximumWidth(1080)
        column.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
        self.sections = QVBoxLayout(column)
        self.sections.setContentsMargins(0, 0, 0, 0)
        self.sections.setSpacing(28)
        content_layout.addWidget(column)
        scroll.setWidget(content)
        page.addWidget(scroll, 1)

        appearance = self._section("Giao diện")
        self.theme_selector = self._combo("themeSelector", ["Sáng", "Tối", "Theo hệ thống"])
        for index, key in enumerate(("light", "dark", "system")):
            self.theme_selector.setItemData(index, key)
        self.font_size_selector = self._combo("fontSizeSelector", ["Tiêu chuẩn", "Lớn"])
        for index, key in enumerate(("standard", "large")):
            self.font_size_selector.setItemData(index, key)
        for control in (self.theme_selector, self.font_size_selector):
            control.setEnabled(True)
            control.setToolTip("")
            control.currentIndexChanged.connect(self._appearance_changed)
        self._row(appearance, "Chủ đề", "Sáng, tối hoặc theo hệ thống.", self.theme_selector)
        self._row(appearance, "Cỡ chữ", "Chọn kích thước chữ phù hợp để dễ đọc hơn.", self.font_size_selector)

        reminders = self._section("Nhắc nhở")
        self.warning_delay = self._seconds("warningDelay")
        self.warning_cooldown = self._seconds("warningCooldown")
        def seconds_control(field):
            control = QWidget()
            row = QHBoxLayout(control)
            row.setContentsMargins(0, 0, 0, 0)
            row.setSpacing(8)
            row.addWidget(field)
            unit = QLabel("giây")
            unit.setObjectName("settingsUnit")
            row.addWidget(unit)
            return control
        for field in (self.warning_delay, self.warning_cooldown):
            field.setRange(1, 3600)
            field.setSpecialValueText("")
            field.setEnabled(True)
            field.editingFinished.connect(self._reminders_changed)
        self._row(reminders, "Thời gian trước khi nhắc",
                  "Nhắc khi tư thế cần điều chỉnh kéo dài liên tục.", seconds_control(self.warning_delay))
        self._row(reminders, "Khoảng cách giữa các lần nhắc",
                  "Thời gian tối thiểu giữa hai lời nhắc liên tiếp.", seconds_control(self.warning_cooldown))
        self.save_message = QLabel()
        self.save_message.setWordWrap(True)
        self.save_message.setObjectName("settingsDescription")
        reminders.addWidget(self.save_message)

        background = self._section("Kết thúc phiên")
        self.confirm_exit_toggle = self._toggle("confirmExitToggle")
        self.confirm_exit_toggle.setEnabled(True)
        self.confirm_exit_toggle.toggled.connect(self.confirm_exit_changed)
        self._row(background, "Xác nhận trước khi thoát",
                  "Hỏi lại khi bạn thoát ứng dụng trong lúc phiên theo dõi chưa kết thúc.",
                  self.confirm_exit_toggle)

        general = self._section("Khác")
        self.restore_settings_button = self._button("Khôi phục mặc định", "restoreSettingsButton")
        self.restore_settings_button.setEnabled(True)
        self.restore_settings_button.clicked.connect(self.restore_settings_requested)
        self._row(general, "Đặt lại cài đặt", "Không xóa lịch sử phiên.", self.restore_settings_button)
        self.sections.addStretch(1)

    def set_reminders(self, delay, cooldown):
        for field, value in ((self.warning_delay, delay), (self.warning_cooldown, cooldown)):
            blocker = QSignalBlocker(field)
            field.setValue(round(value))
            del blocker

    def _reminders_changed(self):
        self.reminders_changed.emit(self.warning_delay.value(), self.warning_cooldown.value())

    def set_appearance(self, theme: str, font_size: str) -> None:
        """Đồng bộ lựa chọn đã lưu mà không phát tín hiệu thay đổi."""
        for selector, value in ((self.theme_selector, theme), (self.font_size_selector, font_size)):
            blocker = QSignalBlocker(selector)
            selector.setCurrentIndex(selector.findData(value))
            del blocker

    def set_confirm_exit(self, enabled: bool) -> None:
        blocker = QSignalBlocker(self.confirm_exit_toggle)
        self.confirm_exit_toggle.setChecked(enabled)
        del blocker

    def _appearance_changed(self) -> None:
        self.appearance_changed.emit(self.theme_selector.currentData(), self.font_size_selector.currentData())

    def _section(self, title: str) -> QVBoxLayout:
        group = QWidget()
        group.setObjectName("settingsGroup")
        group_layout = QVBoxLayout(group)
        group_layout.setContentsMargins(0, 0, 0, 0)
        group_layout.setSpacing(12)
        header = QHBoxLayout()
        heading = QLabel(title)
        heading.setObjectName("settingsSectionTitle")
        header.addWidget(heading)
        header.addStretch(1)
        group_layout.addLayout(header)
        card = QFrame()
        card.setObjectName("settingsSection")
        layout = QVBoxLayout(card)
        layout.setContentsMargins(20, 0, 20, 0)
        layout.setSpacing(0)
        group_layout.addWidget(card)
        self.sections.addWidget(group)
        return layout

    def _row(self, section: QVBoxLayout, title: str, description: str, control: QWidget) -> None:
        if section.count():
            divider = QFrame()
            divider.setObjectName("settingsDivider")
            divider.setFixedHeight(1)
            section.addWidget(divider)
        row = QWidget()
        row.setObjectName("settingsRow")
        layout = QHBoxLayout(row)
        layout.setContentsMargins(0, 18, 0, 18)
        layout.setSpacing(24)
        text = QVBoxLayout()
        text.setSpacing(6)
        label = QLabel(title)
        label.setObjectName("settingsLabel")
        label.setWordWrap(True)
        detail = QLabel(description)
        detail.setObjectName("settingsDescription")
        detail.setWordWrap(True)
        text.addWidget(label)
        text.addWidget(detail)
        layout.addLayout(text, 1)
        control.setAccessibleName(title)
        control.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)
        layout.addWidget(control, 0, Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        section.addWidget(row)

    @staticmethod
    def _combo(name: str, options: list[str]) -> QComboBox:
        combo = StyledComboBox()
        combo.setObjectName(name)
        combo.addItems(options)
        combo.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToContents)
        combo.setMinimumWidth(120)
        view = QListView(combo)
        view.setObjectName("settingsOptions")
        view.setItemDelegate(QStyledItemDelegate(view))
        view.setUniformItemSizes(True)
        view.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        combo.setView(view)
        popup = view.window()
        popup.setObjectName(name + "Popup")
        popup.setWindowFlag(Qt.WindowType.FramelessWindowHint, True)
        popup.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        popup.setStyleSheet(
            f"#{name}Popup {{ background: transparent; border: none; padding: 0px; }}"
        )
        combo.setEnabled(False)
        return combo

    @staticmethod
    def _seconds(name: str) -> QSpinBox:
        field = QSpinBox()
        field.setObjectName(name)
        field.setSpecialValueText("Chưa thiết lập")
        field.setFixedWidth(88)
        field.lineEdit().setTextMargins(10, 0, 0, 0)
        field.setEnabled(False)
        return field

    @staticmethod
    def _toggle(name: str) -> QCheckBox:
        toggle = QCheckBox()
        toggle.setFixedWidth(38)
        toggle.setObjectName(name)
        toggle.setEnabled(False)
        return toggle

    @staticmethod
    def _button(text: str, name: str) -> QPushButton:
        button = QPushButton(text)
        button.setObjectName(name)
        button.setEnabled(False)
        return button
