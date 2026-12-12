"""Tổng quan thói quen ngồi và lịch sử phiên dành cho người dùng."""
import csv
from datetime import datetime, timedelta
from pathlib import Path

from PySide6.QtCore import QEvent, QRectF, QSize, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QFontMetrics, QPainter, QPen
from PySide6.QtWidgets import (
    QAbstractItemView,
    QBoxLayout,
    QComboBox,
    QDialog,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QListView,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QStyle,
    QStyledItemDelegate,
    QStyleOptionViewItem,
    QTableWidget,
    QTableWidgetItem,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from .combo_box import StyledComboBox

POSTURE_STATES = (
    ('good_time', 'Ngồi đúng', '#10b981'),
    ('bad_time', 'Cần điều chỉnh', '#f59e0b'),
    ('unknown_time', 'Chưa ghi nhận', '#94a3b8'),
)
PERCENTAGE_HELP = (
    'Tỷ lệ thời gian ngồi đúng trên tổng thời gian theo dõi, '
    'bao gồm cả thời gian chưa ghi nhận được tư thế.'
)
UNKNOWN_HELP = 'Thời gian camera chưa ghi nhận được tư thế của bạn.'


def duration(seconds):
    seconds = max(0, int(seconds))
    hours, rest = divmod(seconds, 3600)
    minutes, seconds = divmod(rest, 60)
    return f'{hours:02d}:{minutes:02d}:{seconds:02d}'


def friendly_duration(seconds):
    """Đọc nhanh thời lượng; giữ độ chính xác đến giây cho phiên ngắn."""
    if 0 < seconds < 1:
        return 'Dưới 1 giây'
    hours, rest = divmod(max(0, int(seconds)), 3600)
    minutes, seconds = divmod(rest, 60)
    if hours:
        return f'{hours} giờ' + (f' {minutes} phút' if minutes else '')
    if minutes:
        return f'{minutes} phút' + (f' {seconds} giây' if seconds else '')
    return f'{seconds} giây'


def local_date(value):
    return datetime.fromisoformat(value).astimezone()


def good_percentage(good: float, bad: float, total: float) -> float | None:
    """Tỷ lệ trên toàn bộ thời gian theo dõi khi đã có đánh giá tư thế."""
    if total <= 0 or good + bad <= 0:
        return None
    return 100 * good / total


def format_percentage(value: float | None) -> str:
    return '—' if value is None else f'{value:.1f}%'


def short_percentage(value):
    return '—' if value is None else f'{value:.0f}%'


def text_label(text, name, *, wrap=False):
    label = QLabel(text)
    label.setObjectName(name)
    label.setTextFormat(Qt.TextFormat.PlainText)
    label.setWordWrap(wrap)
    return label


class PostureRing(QWidget):
    """Biểu đồ vòng có nhãn văn bản để đọc được cả khi không phân biệt màu."""

    def __init__(self, parent=None, *, hero=False):
        super().__init__(parent)
        self.hero = hero
        self.setObjectName('analyticsRing')
        self.setMinimumSize(240 if hero else 148, 240 if hero else 148)
        self.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)
        self.values = (0, 0, 0)
        self.total = 0
        self.dark = False
        layout = QVBoxLayout(self)
        layout.setContentsMargins(22, 22, 22, 22)
        layout.setSpacing(0)
        layout.addStretch()
        self.value = text_label('—', 'analyticsRingValue')
        self.caption = text_label('ngồi đúng', 'analyticsRingCaption')
        for label in (self.value, self.caption):
            label.setAlignment(Qt.AlignmentFlag.AlignCenter)
            layout.addWidget(label)
        layout.addStretch()
        self.setToolTip(PERCENTAGE_HELP)

    def sizeHint(self):
        side = 320 if self.hero else 160
        return QSize(side, side)

    def set_data(self, total, good, bad, unknown):
        self.total = total
        self.values = (good, bad, unknown)
        percentage = good_percentage(good, bad, total)
        self.value.setText(short_percentage(percentage))
        self.setAccessibleName(f'Thời gian ngồi đúng: {format_percentage(percentage)}')
        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        stroke = 20 if self.hero else 12
        side = min(self.width(), self.height()) - stroke - 6
        rect = QRectF((self.width() - side) / 2, (self.height() - side) / 2, side, side)
        pen = QPen(QColor('#334155' if self.dark else '#edf2f7'), stroke)
        pen.setCapStyle(Qt.PenCapStyle.FlatCap)
        painter.setPen(pen)
        painter.drawEllipse(rect)
        start = 90 * 16
        if self.total > 0:
            # Mỗi cung dùng cùng mẫu số với tỷ lệ; không bỏ phần chưa ghi nhận.
            remaining = 360 * 16
            for seconds, (_, _, color) in zip(self.values, POSTURE_STATES):
                span = min(remaining, round(360 * 16 * max(0, seconds) / self.total))
                if span > 0:
                    pen.setColor(QColor(color))
                    painter.setPen(pen)
                    painter.drawArc(rect, start, -span)
                    start -= span
                    remaining -= span


class PostureOverview(QFrame):
    def __init__(self, parent=None, *, hero=False):
        super().__init__(parent)
        self.hero = hero
        self.setObjectName('analyticsOverview')
        self.setProperty('hero', hero)
        layout = QVBoxLayout(self)
        if hero:
            layout.setContentsMargins(32, 24, 32, 28)
        else:
            layout.setContentsMargins(24, 18, 24, 20)
        layout.setSpacing(20 if hero else 12)
        layout.addWidget(text_label('Tổng quan tư thế', 'analyticsSectionTitle'))
        body = QHBoxLayout()
        body.setSpacing(40 if hero else 24)
        if hero:
            body.addStretch(1)
        self.ring = PostureRing(hero=hero)
        body.addWidget(self.ring, 0, Qt.AlignmentFlag.AlignVCenter)
        legend_widget = QWidget()
        legend = QVBoxLayout(legend_widget)
        legend.setContentsMargins(0, 0, 0, 0)
        legend.setSpacing(24 if hero else 16)
        if hero:
            legend_widget.setMinimumWidth(220)
            legend_widget.setMaximumWidth(320)
        self.values = {}
        for key, title, _ in POSTURE_STATES:
            row = QHBoxLayout()
            row.setSpacing(8)
            dot = QFrame()
            dot.setObjectName('analyticsDot')
            dot.setProperty('state', key)
            dot.setFixedSize(8, 8)
            row.addWidget(dot)
            label = text_label(title, 'analyticsLegendLabel')
            row.addWidget(label)
            value = text_label('—', 'analyticsLegendValue')
            value.setProperty('state', key)
            if hero:
                row.addStretch()
                entry = QVBoxLayout()
                entry.setSpacing(4)
                entry.addLayout(row)
                value_row = QHBoxLayout()
                value_row.setContentsMargins(16, 0, 0, 0)
                value_row.addWidget(value)
                entry.addLayout(value_row)
                legend.addLayout(entry)
            else:
                row.addStretch()
                row.addWidget(value)
                legend.addLayout(row)
            self.values[key] = value
            if key == 'unknown_time':
                label.setToolTip(UNKNOWN_HELP)
                value.setToolTip(UNKNOWN_HELP)
        body.addWidget(legend_widget, 1, Qt.AlignmentFlag.AlignVCenter)
        if hero:
            body.addStretch(1)
        layout.addLayout(body)

    def _resize_ring(self):
        if self.hero:
            side = max(260, min(336, round(self.width() * .32)), self.ring.layout().minimumSize().width() + 16)
            self.ring.setFixedSize(side, side)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._resize_ring()

    def changeEvent(self, event):
        super().changeEvent(event)
        if getattr(self, 'hero', False) and event.type() in (QEvent.Type.FontChange, QEvent.Type.StyleChange):
            QTimer.singleShot(0, self._resize_ring)

    def set_data(self, total, good, bad, unknown, *, error=False):
        self.ring.set_data(total, good, bad, unknown)
        self._resize_ring()
        for (key, _, _), seconds in zip(POSTURE_STATES, (good, bad, unknown)):
            self.values[key].setText('—' if error else friendly_duration(seconds))
            self.values[key].setAccessibleName(friendly_duration(seconds))
            detail = f'{duration(seconds)} · {seconds / total:.1%}' if total else ''
            self.values[key].setToolTip(
                UNKNOWN_HELP + ('\n' + detail if detail else '') if key == 'unknown_time' else detail
            )

    def set_dark_mode(self, dark):
        self.ring.dark = dark
        self.ring.update()


class SessionDelegate(QStyledItemDelegate):
    """Ngày giờ hai dòng và thanh tỷ lệ gọn trong danh sách phiên."""

    def __init__(self, page):
        super().__init__(page.table)
        self.page = page

    def paint(self, painter, option, index):
        if index.column() not in (0, 2):
            return super().paint(painter, option, index)
        opt = QStyleOptionViewItem(option)
        self.initStyleOption(opt, index)
        opt.text = ''
        painter.save()
        option.widget.style().drawControl(QStyle.ControlElement.CE_ItemViewItem, opt, painter, option.widget)
        rect = option.rect.adjusted(14, 0, -14, 0)
        dark = self.page._dark
        selected = bool(option.state & QStyle.StateFlag.State_Selected)
        primary = QColor('#c7d2fe' if dark and selected else '#4338ca' if selected
                         else '#e2e8f0' if dark else '#334155')
        muted = QColor('#a3b2c7' if dark else '#64748b')
        font = option.font
        if index.column() == 0:
            session = index.data(Qt.ItemDataRole.UserRole)
            when = local_date(session['created_at'])
            today = datetime.now().astimezone().date()
            day = ('Hôm nay' if when.date() == today else 'Hôm qua'
                   if when.date() == today - timedelta(days=1) else when.strftime('%d/%m/%Y'))
            line = QFontMetrics(font).height()
            y = rect.center().y() - line - 2
            font.setWeight(font.Weight.DemiBold)
            painter.setFont(font)
            painter.setPen(primary)
            painter.drawText(QRectF(rect.x(), y, rect.width(), line + 2), Qt.AlignmentFlag.AlignLeft, day)
            font.setWeight(font.Weight.Normal)
            if font.pixelSize() > 0:
                font.setPixelSize(max(11, round(font.pixelSize() * .9)))
            painter.setFont(font)
            painter.setPen(muted)
            painter.drawText(QRectF(rect.x(), y + line + 5, rect.width(), line + 2),
                             Qt.AlignmentFlag.AlignLeft, f'Kết thúc lúc {when:%H:%M}')
        else:
            percentage = index.data(Qt.ItemDataRole.UserRole)
            painter.setFont(font)
            painter.setPen(muted if percentage is None else primary)
            painter.drawText(rect, Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft, index.data())
            if percentage is not None:
                width = min(80, max(0, rect.width() - 65))
                track = QRectF(rect.right() - width, rect.center().y() - 3, width, 6)
                painter.setPen(Qt.PenStyle.NoPen)
                painter.setBrush(QColor('#334155' if dark else '#edf2f7'))
                painter.drawRoundedRect(track, 3, 3)
                painter.setBrush(QColor('#10b981'))
                track.setWidth(width * min(100, max(0, percentage)) / 100)
                painter.drawRoundedRect(track, 3, 3)
        painter.restore()


class SessionDetailDialog(QDialog):
    def __init__(self, session, parent, dark=False):
        super().__init__(parent)
        self.session = session
        self.setObjectName('analyticsDetailDialog')
        self.setWindowTitle('Chi tiết phiên')
        self.setModal(True)
        self.setMinimumWidth(580)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(26, 24, 26, 24)
        layout.setSpacing(18)
        layout.addWidget(text_label('Chi tiết phiên', 'analyticsDetailTitle'))
        when = local_date(session['created_at'])
        layout.addWidget(text_label(f'{when:%d/%m/%Y} · Kết thúc lúc {when:%H:%M}', 'analyticsMuted'))
        summary = QHBoxLayout()
        for title, value in (('Thời gian theo dõi', friendly_duration(session['total_time'])),
                             ('Nhắc tư thế', f"{session['alert_count']} lần")):
            column = QVBoxLayout()
            column.addWidget(text_label(title, 'analyticsMuted'))
            column.addWidget(text_label(value, 'analyticsDetailValue'))
            summary.addLayout(column, 1)
        layout.addLayout(summary)
        self.overview = PostureOverview()
        self.overview.set_data(*(session[key] for key in ('total_time', 'good_time', 'bad_time', 'unknown_time')))
        self.overview.set_dark_mode(dark)
        layout.addWidget(self.overview)
        note = text_label('Tỷ lệ ngồi đúng tính trên toàn bộ thời gian theo dõi. '
                          'Phần chưa ghi nhận là lúc camera chưa xác định được tư thế.', 'analyticsMuted', wrap=True)
        layout.addWidget(note)
        buttons = QHBoxLayout()
        buttons.addStretch()
        self.close_button = QPushButton('Đóng')
        self.close_button.setObjectName('analyticsDetailClose')
        self.close_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.close_button.clicked.connect(self.accept)
        self.close_button.setDefault(True)
        buttons.addWidget(self.close_button)
        layout.addLayout(buttons)


class AnalyticsPage(QWidget):
    reload_requested = Signal()
    tracking_requested = Signal()
    PAGE_SIZE = 5

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName('analyticsPage')
        self.sessions = []
        self.filtered_sessions = []
        self._history_notice = ''
        self._load_error = ''
        self._page_index = 0
        self._dark = False
        self.detail_dialog = None

        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        self.scroll = QScrollArea()
        self.scroll.setObjectName('analyticsScroll')
        self.scroll.setFrameShape(QFrame.Shape.NoFrame)
        self.scroll.setWidgetResizable(True)
        self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        content = QWidget()
        content.setObjectName('analyticsContent')
        layout = QVBoxLayout(content)
        layout.setContentsMargins(0, 0, 8, 0)
        layout.setSpacing(18)
        self.scroll.setWidget(content)
        self.scroll.viewport().installEventFilter(self)
        outer.addWidget(self.scroll)

        toolbar = QHBoxLayout()
        toolbar.setSpacing(12)
        self.period = self._build_period_combo()
        self.period.currentIndexChanged.connect(self.refresh)
        toolbar.addWidget(self.period)
        toolbar.addStretch()
        self.export_button = QPushButton('Xuất lịch sử')
        self.export_button.setToolTip('Lưu các phiên trong khoảng thời gian đã chọn thành tệp CSV.')
        self.export_button.setObjectName('analyticsExport')
        self.export_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.export_button.clicked.connect(self.choose_export)
        toolbar.addWidget(self.export_button)
        layout.addLayout(toolbar)

        self.message = text_label('', 'analyticsStatusNote', wrap=True)
        layout.addWidget(self.message)

        overview = QBoxLayout(QBoxLayout.Direction.LeftToRight)
        self._overview_layout = overview
        overview.setSpacing(18)
        self.distribution = PostureOverview(hero=True)
        overview.addWidget(self.distribution, 7)
        self.metrics = {'good': self.distribution.ring.value}
        activity = QFrame()
        activity.setObjectName('analyticsActivity')
        activity_layout = QBoxLayout(QBoxLayout.Direction.TopToBottom, activity)
        self._activity_layout = activity_layout
        activity_layout.setContentsMargins(28, 28, 28, 28)
        activity_layout.setSpacing(20)
        time_group = QWidget()
        time_layout = QVBoxLayout(time_group)
        time_layout.setContentsMargins(0, 0, 0, 0)
        time_layout.setSpacing(12)
        time_layout.addWidget(text_label('Thời gian theo dõi', 'analyticsActivityTitle'))
        self.metrics['time'] = text_label('0 giây', 'analyticsTimeValue', wrap=True)
        time_layout.addWidget(self.metrics['time'])
        activity_layout.addWidget(time_group)
        activity_layout.addStretch()
        divider = QFrame()
        self._activity_divider = divider
        divider.setObjectName('analyticsDivider')
        divider.setFixedHeight(1)
        activity_layout.addWidget(divider)
        counts_group = QWidget()
        counts = QHBoxLayout(counts_group)
        counts.setContentsMargins(0, 0, 0, 0)
        counts.setSpacing(20)
        for key, title in (('sessions', 'phiên theo dõi'), ('alerts', 'lần nhắc tư thế')):
            column = QVBoxLayout()
            column.setSpacing(3)
            value = text_label('0', 'analyticsCountValue')
            self.metrics[key] = value
            column.addWidget(value)
            column.addWidget(text_label(title, 'analyticsMuted'))
            counts.addLayout(column, 1)
        activity_layout.addWidget(counts_group)
        overview.addWidget(activity, 3)
        layout.addLayout(overview)
        self.summary = self.metrics['sessions']

        table_card = QFrame()
        table_card.setObjectName('analyticsTableCard')
        table_layout = QVBoxLayout(table_card)
        table_layout.setContentsMargins(10, 18, 10, 12)
        table_layout.setSpacing(12)
        history_header = QHBoxLayout()
        history_header.setContentsMargins(12, 0, 12, 0)
        history_header.addWidget(text_label('Lịch sử theo dõi', 'analyticsSectionTitle'))
        self.history_count = text_label('0 phiên', 'analyticsHistoryCount')
        history_header.addWidget(self.history_count)
        history_header.addStretch()
        self.history_toggle = QToolButton()
        self.history_toggle.setObjectName('analyticsHistoryToggle')
        self.history_toggle.setCheckable(True)
        self.history_toggle.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
        self.history_toggle.setCursor(Qt.CursorShape.PointingHandCursor)
        self.history_toggle.toggled.connect(self._set_history_expanded)
        history_header.addWidget(self.history_toggle)
        table_layout.addLayout(history_header)

        self.history_body = QWidget()
        history_layout = QVBoxLayout(self.history_body)
        history_layout.setContentsMargins(0, 0, 0, 0)
        history_layout.setSpacing(12)
        self.history_hint = text_label('Chọn một phiên để xem chi tiết', 'analyticsMuted')
        history_layout.addWidget(self.history_hint, 0, Qt.AlignmentFlag.AlignLeft)

        self.table = QTableWidget(0, 5)
        self.table.setObjectName('analyticsTable')
        self.table.setAccessibleName('Lịch sử theo dõi. Chọn một phiên hoặc nhấn Enter để xem chi tiết.')
        self.table.setFrameShape(QFrame.Shape.NoFrame)
        self.table.setHorizontalHeaderLabels(['Phiên theo dõi', 'Thời lượng', 'Ngồi đúng', 'Nhắc tư thế', ''])
        self.table.setItemDelegate(SessionDelegate(self))
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.table.verticalHeader().hide()
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.table.horizontalHeader().setSectionResizeMode(4, QHeaderView.ResizeMode.Fixed)
        for column in range(5):
            self.table.horizontalHeaderItem(column).setTextAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
        self.table.horizontalHeaderItem(2).setToolTip(PERCENTAGE_HELP)
        self.table.horizontalHeader().setMinimumSectionSize(28)
        self.table.setColumnWidth(4, 36)
        self.table.setShowGrid(False)
        self.table.setMouseTracking(True)
        self.table.setCursor(Qt.CursorShape.PointingHandCursor)
        self.table.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.table.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.table.cellClicked.connect(self.show_session_detail)
        self.table.installEventFilter(self)
        history_layout.addWidget(self.table)
        self.empty_message = text_label('', 'analyticsEmptyTitle', wrap=True)
        self.empty_message.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.empty_description = text_label('', 'analyticsMuted', wrap=True)
        self.empty_description.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.empty_state = QWidget()
        empty_layout = QVBoxLayout(self.empty_state)
        empty_layout.setContentsMargins(24, 36, 24, 36)
        empty_layout.setSpacing(10)
        empty_layout.addStretch()
        empty_layout.addWidget(self.empty_message)
        empty_layout.addWidget(self.empty_description)
        empty_layout.addSpacing(8)
        self.empty_action = QPushButton()
        self.empty_action.setObjectName('analyticsEmptyAction')
        self.empty_action.setCursor(Qt.CursorShape.PointingHandCursor)
        self.empty_action.clicked.connect(self._empty_action)
        empty_layout.addWidget(self.empty_action, 0, Qt.AlignmentFlag.AlignHCenter)
        empty_layout.addStretch()
        history_layout.addWidget(self.empty_state, 1)

        self.pagination = QWidget()
        pagination_layout = QHBoxLayout(self.pagination)
        pagination_layout.setContentsMargins(12, 0, 12, 0)
        self.page_label = text_label('', 'analyticsMuted')
        pagination_layout.addWidget(self.page_label)
        pagination_layout.addStretch()
        self.previous_button = QPushButton('‹  Trước')
        self.next_button = QPushButton('Sau  ›')
        for button, step, name in ((self.previous_button, -1, 'Trang trước'), (self.next_button, 1, 'Trang sau')):
            button.setObjectName('analyticsPageButton')
            button.setAccessibleName(name)
            button.setCursor(Qt.CursorShape.PointingHandCursor)
            button.clicked.connect(lambda checked=False, step=step: self.change_page(step))
            pagination_layout.addWidget(button)
        history_layout.addWidget(self.pagination)
        table_layout.addWidget(self.history_body)
        layout.addWidget(table_card)
        layout.addStretch(1)
        self._set_history_expanded(False)
        self.refresh()

    def _set_history_expanded(self, expanded):
        self.history_body.setVisible(expanded)
        self.history_toggle.setText('Ẩn lịch sử' if expanded else 'Mở rộng')
        self.history_toggle.setArrowType(Qt.ArrowType.UpArrow if expanded else Qt.ArrowType.DownArrow)
        self.history_toggle.setAccessibleName('Ẩn lịch sử theo dõi' if expanded else 'Mở rộng lịch sử theo dõi')
        if not expanded:
            self.scroll.verticalScrollBar().setValue(0)

    def _adapt_overview(self):
        # Dùng độ rộng trang để thanh cuộn khi mở lịch sử không đổi bố cục tổng quan.
        compact = self.width() < 1070
        self._overview_layout.setDirection(QBoxLayout.Direction.TopToBottom if compact else QBoxLayout.Direction.LeftToRight)
        self._overview_layout.setStretch(0, 0 if compact else 7)
        self._overview_layout.setStretch(1, 0 if compact else 3)
        self._activity_layout.setDirection(QBoxLayout.Direction.LeftToRight if compact else QBoxLayout.Direction.TopToBottom)
        self._activity_divider.setVisible(not compact)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._adapt_overview()

    @staticmethod
    def _build_period_combo() -> QComboBox:
        combo = StyledComboBox()
        combo.setObjectName('analyticsPeriod')
        combo.setAccessibleName('Khoảng thời gian thống kê')
        combo.addItems(['Tất cả thời gian', 'Hôm nay', '7 ngày gần đây', '30 ngày gần đây'])
        combo.setCursor(Qt.CursorShape.PointingHandCursor)
        view = QListView(combo)
        view.setObjectName('analyticsOptions')
        view.setItemDelegate(QStyledItemDelegate(view))
        view.setUniformItemSizes(True)
        view.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        combo.setView(view)
        popup = view.window()
        popup.setObjectName('analyticsPeriodPopup')
        popup.setWindowFlag(Qt.WindowType.FramelessWindowHint, True)
        popup.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        popup.setStyleSheet('#analyticsPeriodPopup { background: transparent; border: none; padding: 0px; }')
        return combo

    def set_dark_mode(self, dark):
        self._dark = dark
        self.distribution.set_dark_mode(dark)
        self.table.viewport().update()
        if self.detail_dialog is not None:
            self.detail_dialog.overview.set_dark_mode(dark)

    def set_sessions(self, sessions, *, notice=''):
        self.sessions = sorted(sessions, key=lambda session: (local_date(session['created_at']), session['id']), reverse=True)
        self._history_notice = notice
        self._load_error = ''
        self.refresh()

    def show_error(self, message):
        self.sessions = []
        self._history_notice = ''
        self._load_error = message
        self.refresh()
        self.history_toggle.setChecked(True)

    def refresh(self):
        self._page_index = 0
        today = datetime.now().astimezone().date()
        days = {1: 1, 2: 7, 3: 30}.get(self.period.currentIndex())
        self.filtered_sessions = [
            s for s in self.sessions
            if days is None or today - timedelta(days=days - 1) <= local_date(s['created_at']).date() <= today
        ]
        rows = self.filtered_sessions
        total = sum(s['total_time'] for s in rows)
        good = sum(s['good_time'] for s in rows)
        bad = sum(s['bad_time'] for s in rows)
        unknown = sum(s['unknown_time'] for s in rows)
        self.distribution.set_data(total, good, bad, unknown, error=bool(self._load_error))
        for key, value in {
            'sessions': str(len(rows)), 'time': friendly_duration(total),
            'alerts': str(sum(s['alert_count'] for s in rows)),
        }.items():
            self.metrics[key].setText('—' if self._load_error else value)
        self.message.setText(self._history_notice)
        self.message.setToolTip('')
        self.message.setVisible(bool(self._history_notice))
        self.export_button.setEnabled(bool(rows))
        self.table.setVisible(bool(rows))
        self.history_hint.setVisible(bool(rows))
        self.empty_state.setVisible(not rows)
        self.pagination.setVisible(bool(rows))
        self.history_count.setText('Chưa tải được' if self._load_error else f'{len(rows)} phiên')
        if not rows:
            if self._load_error:
                title, description = 'Chưa tải được lịch sử', self._load_error
                self.empty_action.setText('Thử lại')
            elif self.sessions:
                title, description = 'Chưa có phiên trong thời gian này', 'Thử chọn một khoảng thời gian khác để xem lại các phiên.'
                self.empty_action.setText('Xem tất cả phiên')
            else:
                title, description = 'Thói quen tốt bắt đầu từ một phiên', 'Kết thúc một phiên theo dõi để xem lịch sử tại đây.'
                self.empty_action.setText('Đi đến theo dõi')
            self.empty_message.setText(title)
            self.empty_description.setText(description)
        self._render_table()

    def _empty_action(self):
        if self._load_error:
            self.reload_requested.emit()
        elif self.sessions:
            self.period.setCurrentIndex(0)
        else:
            self.tracking_requested.emit()

    def _render_table(self):
        start = self._page_index * self.PAGE_SIZE
        rows = self.filtered_sessions[start:start + self.PAGE_SIZE]
        self.table.setRowCount(len(rows))
        for row, session in enumerate(rows):
            percentage = good_percentage(session['good_time'], session['bad_time'], session['total_time'])
            values = [
                local_date(session['created_at']).strftime('%d/%m/%Y %H:%M'),
                friendly_duration(session['total_time']),
                'Chưa ghi nhận' if percentage is None else short_percentage(percentage),
                'Không có' if not session['alert_count'] else f"{session['alert_count']} lần", '›',
            ]
            for col, value in enumerate(values):
                item = QTableWidgetItem(value)
                item.setTextAlignment(Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft)
                if col == 0:
                    item.setData(Qt.ItemDataRole.UserRole, session)
                    item.setToolTip(f"Kết thúc: {local_date(session['created_at']):%d/%m/%Y %H:%M:%S}")
                elif col == 2:
                    item.setData(Qt.ItemDataRole.UserRole, percentage)
                    item.setToolTip(f'{format_percentage(percentage)}\n{PERCENTAGE_HELP}' if percentage is not None else UNKNOWN_HELP)
                elif col == 4:
                    item.setToolTip('Xem chi tiết phiên')
                self.table.setItem(row, col, item)
        count = len(self.filtered_sessions)
        self.page_label.setText(f'{start + 1}–{start + len(rows)} trong {count} phiên' if count else '')
        self.previous_button.setEnabled(self._page_index > 0)
        self.next_button.setEnabled(start + self.PAGE_SIZE < count)
        self._fit_table()

    def _fit_table(self):
        row_height = max(60, self.table.fontMetrics().height() * 3 + 10)
        self.table.verticalHeader().setDefaultSectionSize(row_height)
        self.table.setFixedHeight(self.table.horizontalHeader().sizeHint().height() + row_height * self.table.rowCount() + 2)

    def change_page(self, step):
        last = max(0, (len(self.filtered_sessions) - 1) // self.PAGE_SIZE)
        self._page_index = min(last, max(0, self._page_index + step))
        self._render_table()

    def changeEvent(self, event):
        super().changeEvent(event)
        if hasattr(self, 'table') and event.type() in (QEvent.Type.FontChange, QEvent.Type.StyleChange):
            QTimer.singleShot(0, self._fit_table)

    def eventFilter(self, watched, event):
        if (hasattr(self, '_overview_layout') and watched is self.scroll.viewport()
                and event.type() == QEvent.Type.Resize):
            self._adapt_overview()
        if (watched is self.table and event.type() == QEvent.Type.KeyPress
                and event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter, Qt.Key.Key_Space)):
            self.show_session_detail(self.table.currentRow())
            return True
        return super().eventFilter(watched, event)

    def show_session_detail(self, row, column=0):
        index = self._page_index * self.PAGE_SIZE + row
        if row < 0 or index >= len(self.filtered_sessions):
            return
        if self.detail_dialog is not None:
            self.detail_dialog.raise_()
            return
        dialog = SessionDetailDialog(self.filtered_sessions[index], self, self._dark)
        self.detail_dialog = dialog
        dialog.finished.connect(self._close_detail)
        dialog.open()

    def _close_detail(self, result):
        dialog = self.detail_dialog
        self.detail_dialog = None
        if dialog is not None:
            dialog.deleteLater()
        self.table.setFocus()

    def export_csv(self, path):
        # UTF-8 BOM để Excel nhận đúng tiếng Việt. Xuất toàn bộ bộ lọc, không chỉ trang đang xem.
        fields = ['id', 'created_at', 'total_time', 'good_time', 'bad_time',
                  'unknown_time', 'good_percentage', 'alert_count']
        with Path(path).open('w', newline='', encoding='utf-8-sig') as output:
            writer = csv.DictWriter(output, fieldnames=fields, extrasaction='ignore')
            writer.writeheader()
            for session in self.filtered_sessions:
                percentage = good_percentage(session['good_time'], session['bad_time'], session['total_time'])
                writer.writerow(dict(session, good_percentage=percentage))

    def choose_export(self):
        path, _ = QFileDialog.getSaveFileName(self, 'Xuất lịch sử theo dõi', 'lich_su_tu_the.csv', 'CSV (*.csv)')
        if not path:
            return
        if not path.lower().endswith('.csv'):
            path += '.csv'
        self.message.setVisible(True)
        self.message.setToolTip('')
        try:
            self.export_csv(path)
        except OSError:
            self.message.setText('Không lưu được tệp. Hãy chọn thư mục khác và thử lại.')
        else:
            self.message.setText(f'Đã xuất {len(self.filtered_sessions)} phiên.')
            self.message.setToolTip(path)
