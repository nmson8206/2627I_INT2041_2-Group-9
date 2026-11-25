"""Lịch sử phiên: số liệu có trọng số theo thời gian, lọc ngày và xuất CSV."""
import csv
from datetime import datetime, timedelta
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QAbstractItemView,
    QComboBox,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QListView,
    QProgressBar,
    QPushButton,
    QStyledItemDelegate,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from .combo_box import StyledComboBox


def duration(seconds):
    seconds = max(0, int(seconds))
    hours, rest = divmod(seconds, 3600)
    minutes, seconds = divmod(rest, 60)
    return f"{hours:02d}:{minutes:02d}:{seconds:02d}"


def local_date(value):
    return datetime.fromisoformat(value).astimezone()


def good_percentage(good: float, bad: float, total: float) -> float | None:
    """Tỷ lệ trên toàn bộ thời gian theo dõi khi đã có đánh giá tư thế."""
    if total <= 0 or good + bad <= 0:
        return None
    return 100 * good / total


def format_percentage(value: float | None) -> str:
    return '—' if value is None else f'{value:.1f}%'


class AnalyticsPage(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName('analyticsPage')
        self.sessions = []
        self.filtered_sessions = []
        self._history_notice = ''
        self._load_error = ''

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(12)

        # 1. Thanh công cụ lọc & xuất dữ liệu
        toolbar = QHBoxLayout()
        toolbar.setContentsMargins(0, 0, 0, 0)
        toolbar.setSpacing(12)

        self.period = self._build_period_combo()
        self.period.currentIndexChanged.connect(self.refresh)
        toolbar.addWidget(self.period)

        self.message = QLabel()
        self.message.setWordWrap(True)
        self.message.setTextFormat(Qt.TextFormat.PlainText)
        self.message.setObjectName('analyticsStatusNote')
        toolbar.addWidget(self.message, 1)

        self.export_button = QPushButton('Xuất CSV')
        self.export_button.setObjectName('analyticsExport')
        self.export_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.export_button.clicked.connect(self.choose_export)
        toolbar.addWidget(self.export_button)
        layout.addLayout(toolbar)

        # 2. Các chỉ số tổng quan
        overview = QHBoxLayout()
        overview.setSpacing(14)
        self.metrics = {}
        metric_specs = [
            ('sessions', 'Số phiên'),
            ('time', 'Thời gian theo dõi'),
            ('good', 'Tỷ lệ phù hợp'),
            ('alerts', 'Lần nhắc'),
        ]
        for key, title in metric_specs:
            card = QFrame()
            card.setObjectName('analyticsMetric')
            card_layout = QVBoxLayout(card)
            card_layout.setContentsMargins(20, 12, 20, 12)
            card_layout.setSpacing(6)

            caption = QLabel(title)
            caption.setObjectName('analyticsMetricCaption')

            value = QLabel('—')
            value.setObjectName('analyticsMetricValue')
            card_layout.addWidget(caption)
            card_layout.addWidget(value)
            overview.addWidget(card, 1)
            self.metrics[key] = value
        layout.addLayout(overview)
        self.summary = self.metrics['sessions']

        # 3. Thẻ phân bố thời gian
        self.distribution = QFrame()
        self.distribution.setObjectName('analyticsDistribution')
        bars = QVBoxLayout(self.distribution)
        bars.setContentsMargins(20, 14, 20, 14)
        bars.setSpacing(9)

        distribution_title = QLabel('Phân bố thời gian')
        distribution_title.setObjectName('analyticsSectionTitle')
        bars.addWidget(distribution_title)

        self.bars = []
        bar_specs = [
            ('Phù hợp', 'good_time'),
            ('Cần điều chỉnh', 'bad_time'),
            ('Chưa đủ dữ liệu', 'unknown_time'),
        ]
        for title, key in bar_specs:
            row = QHBoxLayout()
            row.setSpacing(14)

            label = QLabel(title)
            label.setObjectName('analyticsBarLabel')
            label.setFixedWidth(155)
            row.addWidget(label)

            bar = QProgressBar()
            bar.setObjectName(key)
            bar.setAccessibleName(title)
            bar.setRange(0, 1000)
            bar.setFixedHeight(10)
            bar.setTextVisible(False)
            row.addWidget(bar, 1)

            value = QLabel()
            value.setObjectName('analyticsBarValue')
            value.setMinimumWidth(165)
            value.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
            row.addWidget(value)
            bars.addLayout(row)
            self.bars.append((key, bar, value))
        layout.addWidget(self.distribution)

        # 4. Lịch sử theo bộ lọc
        table_card = QFrame()
        table_card.setObjectName('analyticsTableCard')
        table_layout = QVBoxLayout(table_card)
        table_layout.setContentsMargins(20, 14, 20, 14)
        table_layout.setSpacing(10)

        history_title = QLabel('Lịch sử phiên')
        history_title.setObjectName('analyticsSectionTitle')
        table_layout.addWidget(history_title)

        self.table = QTableWidget(0, 7)
        self.table.setObjectName('analyticsTable')
        self.table.setAccessibleName('Lịch sử phiên theo dõi')
        self.table.setFrameShape(QFrame.Shape.NoFrame)
        self.table.setHorizontalHeaderLabels([
            'Kết thúc lúc', 'Thời lượng', 'Phù hợp',
            'Cần chỉnh', 'Chưa rõ', 'Tỷ lệ phù hợp', 'Lần nhắc',
        ])
        header = self.table.horizontalHeader()
        for col in range(7):
            item = self.table.horizontalHeaderItem(col)
            if item is not None:
                item.setTextAlignment(
                    Qt.AlignmentFlag.AlignVCenter
                    | (Qt.AlignmentFlag.AlignLeft if col == 0 else Qt.AlignmentFlag.AlignCenter)
                )
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.table.verticalHeader().hide()
        self.table.verticalHeader().setDefaultSectionSize(38)
        header.setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(5, QHeaderView.ResizeMode.ResizeToContents)
        header.setMinimumSectionSize(90)
        self.table.setShowGrid(False)
        self.table.setAlternatingRowColors(True)
        self.table.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        table_layout.addWidget(self.table, 1)
        self.empty_message = QLabel()
        self.empty_message.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.empty_message.setObjectName('analyticsStatusNote')
        self.empty_message.setTextFormat(Qt.TextFormat.PlainText)
        self.empty_message.setWordWrap(True)
        table_layout.addWidget(self.empty_message, 1)
        layout.addWidget(table_card, 1)
        self.refresh()

    @staticmethod
    def _build_period_combo() -> QComboBox:
        combo = StyledComboBox()
        combo.setObjectName('analyticsPeriod')
        combo.setAccessibleName('Khoảng thời gian thống kê')
        combo.addItems(['Tất cả phiên', 'Hôm nay', '7 ngày gần đây', '30 ngày gần đây'])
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
        popup.setStyleSheet(
            '#analyticsPeriodPopup { background: transparent; border: none; padding: 0px; }'
        )
        return combo

    def set_sessions(self, sessions, *, notice=''):
        self.sessions = list(sessions)
        self._history_notice = notice
        self._load_error = ''
        self.refresh()

    def show_error(self, message):
        self.sessions = []
        self._history_notice = ''
        self._load_error = message
        self.refresh()

    def refresh(self):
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
        metrics = {
            'sessions': str(len(rows)),
            'time': duration(total),
            'good': format_percentage(good_percentage(good, bad, total)),
            'alerts': str(sum(s['alert_count'] for s in rows)),
        }
        for key, value in metrics.items():
            self.metrics[key].setText('—' if self._load_error else value)

        self.distribution.setVisible(bool(rows))
        for key, bar, value in self.bars:
            seconds = sum(s[key] for s in rows)
            share = seconds / total if total else 0
            bar.setValue(round(bar.maximum() * share))
            value.setText(f'{duration(seconds)}  ·  {share:.1%}' if total else '—')

        self.message.setText(self._history_notice)
        self.message.setToolTip('')
        self.export_button.setEnabled(bool(rows))
        self.table.setVisible(bool(rows))
        self.empty_message.setVisible(not rows)
        if not rows:
            if self._load_error:
                self.empty_message.setText(self._load_error)
            elif self.sessions:
                self.empty_message.setText('Không có phiên trong khoảng thời gian đã chọn.')
            else:
                self.empty_message.setText('Kết thúc một phiên theo dõi để xem lịch sử tại đây.')

        self.table.setRowCount(len(rows))
        for row, session in enumerate(rows):
            percentage = good_percentage(session['good_time'], session['bad_time'], session['total_time'])
            values = [
                local_date(session['created_at']).strftime('%d/%m/%Y %H:%M'),
                *(duration(session[k]) for k in ('total_time', 'good_time', 'bad_time', 'unknown_time')),
                format_percentage(percentage),
                str(session['alert_count']),
            ]
            for col, value in enumerate(values):
                item = QTableWidgetItem(value)
                item.setTextAlignment(
                    Qt.AlignmentFlag.AlignVCenter
                    | (Qt.AlignmentFlag.AlignLeft if col == 0 else Qt.AlignmentFlag.AlignCenter)
                )
                self.table.setItem(row, col, item)

    def export_csv(self, path):
        # UTF-8 BOM để Excel nhận đúng tiếng Việt. Giữ giây thô để phân tích lại.
        fields = [
            'id', 'created_at', 'total_time', 'good_time',
            'bad_time', 'unknown_time', 'good_percentage', 'alert_count',
        ]
        with Path(path).open('w', newline='', encoding='utf-8-sig') as output:
            writer = csv.DictWriter(output, fieldnames=fields, extrasaction='ignore')
            writer.writeheader()
            for session in self.filtered_sessions:
                percentage = good_percentage(session['good_time'], session['bad_time'], session['total_time'])
                writer.writerow(dict(session, good_percentage=percentage))

    def choose_export(self):
        path, _ = QFileDialog.getSaveFileName(
            self, 'Xuất lịch sử phiên', 'lich_su_tu_the.csv', 'CSV (*.csv)'
        )
        if not path:
            return
        if not path.lower().endswith('.csv'):
            path += '.csv'
        self.message.setToolTip('')
        try:
            self.export_csv(path)
        except OSError:
            self.message.setText('Không ghi được tệp. Hãy chọn thư mục có quyền ghi và thử lại.')
        else:
            self.message.setText(f'Đã xuất {len(self.filtered_sessions)} phiên.')
            self.message.setToolTip(path)
