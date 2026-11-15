"""Lịch sử phiên: số liệu có trọng số theo thời gian, lọc ngày và xuất CSV."""
import csv
from datetime import datetime, timedelta
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QAbstractItemView, QComboBox, QFileDialog, QFrame, QHBoxLayout,
    QHeaderView, QLabel, QListView, QProgressBar, QPushButton,
    QStyledItemDelegate, QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget,
)

from .combo_box import StyledComboBox


def duration(seconds):
    seconds = max(0, int(seconds))
    hours, rest = divmod(seconds, 3600)
    minutes, seconds = divmod(rest, 60)
    return f"{hours:02d}:{minutes:02d}:{seconds:02d}"


def local_date(value):
    return datetime.fromisoformat(value).astimezone()


class AnalyticsPage(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName('analyticsPage')
        self.sessions = []
        self.filtered_sessions = []

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(16)

        # 1. Thanh công cụ lọc & xuất dữ liệu
        toolbar = QHBoxLayout()
        toolbar.setContentsMargins(0, 0, 0, 0)
        toolbar.setSpacing(12)

        self.period = self._build_period_combo()
        self.period.currentIndexChanged.connect(self.refresh)
        toolbar.addWidget(self.period)

        self.message = QLabel()
        self.message.setWordWrap(True)
        self.message.setObjectName('analyticsStatusNote')
        toolbar.addWidget(self.message, 1)

        self.export_button = QPushButton('Xuất CSV')
        self.export_button.setObjectName('analyticsExport')
        self.export_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.export_button.clicked.connect(self.choose_export)
        toolbar.addWidget(self.export_button)
        layout.addLayout(toolbar)

        # 2. Hàng thẻ chỉ số tổng quan (KPI Cards)
        overview = QHBoxLayout()
        overview.setSpacing(14)
        self.metrics = {}
        metric_specs = [
            ('sessions', 'Số phiên', 'Tổng phiên lọc', 'neutral'),
            ('time', 'Thời gian theo dõi', 'Có kết quả', 'primary'),
            ('good', 'Tư thế phù hợp', 'Tỷ lệ thời gian', 'good'),
            ('alerts', 'Lần nhắc', 'Cảnh báo tư thế', 'warning'),
        ]
        for key, title, badge_text, tone in metric_specs:
            card = QFrame()
            card.setObjectName('analyticsMetric')
            card_layout = QVBoxLayout(card)
            card_layout.setContentsMargins(20, 16, 20, 16)
            card_layout.setSpacing(8)

            top_row = QHBoxLayout()
            top_row.setContentsMargins(0, 0, 0, 0)
            top_row.setSpacing(8)
            caption = QLabel(title)
            caption.setObjectName('analyticsMetricCaption')
            badge = QLabel(badge_text)
            badge.setObjectName('analyticsMetricBadge')
            badge.setProperty('tone', tone)
            top_row.addWidget(caption)
            top_row.addStretch(1)
            top_row.addWidget(badge)

            value = QLabel('—')
            value.setObjectName('analyticsMetricValue')
            card_layout.addLayout(top_row)
            card_layout.addWidget(value)
            overview.addWidget(card, 1)
            self.metrics[key] = value
        layout.addLayout(overview)
        self.summary = self.metrics['sessions']

        # 3. Thẻ phân bố thời gian
        distribution = QFrame()
        distribution.setObjectName('analyticsDistribution')
        bars = QVBoxLayout(distribution)
        bars.setContentsMargins(22, 18, 22, 18)
        bars.setSpacing(12)

        distribution_title = QLabel('Phân bố thời gian')
        distribution_title.setObjectName('analyticsSectionTitle')
        bars.addWidget(distribution_title)

        self.bars = []
        bar_specs = [
            ('Phù hợp', 'good_time', 'good'),
            ('Cần điều chỉnh', 'bad_time', 'warning'),
            ('Chưa đủ dữ liệu', 'unknown_time', 'neutral'),
        ]
        for title, key, tone in bar_specs:
            row = QHBoxLayout()
            row.setSpacing(14)

            label_wrap = QHBoxLayout()
            label_wrap.setContentsMargins(0, 0, 0, 0)
            label_wrap.setSpacing(8)
            dot = QLabel('●')
            dot.setObjectName('analyticsBarDot')
            dot.setProperty('tone', tone)
            label = QLabel(title)
            label.setObjectName('analyticsBarLabel')
            label_wrap.addWidget(dot)
            label_wrap.addWidget(label)
            label_wrap.addStretch(1)

            label_container = QWidget()
            label_container.setObjectName('analyticsBarLabelWrap')
            label_container.setFixedWidth(155)
            label_container.setLayout(label_wrap)
            row.addWidget(label_container)

            bar = QProgressBar()
            bar.setObjectName(key)
            bar.setRange(0, 1000)
            bar.setFixedHeight(10)
            bar.setTextVisible(False)
            row.addWidget(bar, 1)

            value = QLabel()
            value.setObjectName('analyticsBarValue')
            value.setMinimumWidth(165)
            value.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
            row.addWidget(value)
            bar.value_label = value
            bars.addLayout(row)
            self.bars.append((key, bar))
        layout.addWidget(distribution)

        # 4. Thẻ bảng lịch sử các phiên gần đây (bo góc hoàn chỉnh)
        table_card = QFrame()
        table_card.setObjectName('analyticsTableCard')
        table_layout = QVBoxLayout(table_card)
        table_layout.setContentsMargins(20, 18, 20, 18)
        table_layout.setSpacing(12)

        table_header = QHBoxLayout()
        table_header.setContentsMargins(2, 0, 2, 0)
        history_title = QLabel('Các phiên gần đây')
        history_title.setObjectName('analyticsSectionTitle')
        self.table_count_badge = QLabel('0 phiên')
        self.table_count_badge.setObjectName('analyticsCountBadge')
        table_header.addWidget(history_title)
        table_header.addStretch(1)
        table_header.addWidget(self.table_count_badge)
        table_layout.addLayout(table_header)

        self.table = QTableWidget(0, 7)
        self.table.setObjectName('analyticsTable')
        self.table.setAccessibleName('Lịch sử phiên theo dõi')
        self.table.setFrameShape(QFrame.Shape.NoFrame)
        self.table.setHorizontalHeaderLabels([
            'Thời điểm', 'Thời lượng', 'Phù hợp',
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
        self.table.verticalHeader().setDefaultSectionSize(44)
        header.setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        header.setMinimumSectionSize(90)
        self.table.setShowGrid(False)
        self.table.setAlternatingRowColors(True)
        self.table.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        table_layout.addWidget(self.table, 1)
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

    def set_sessions(self, sessions):
        self.sessions = list(sessions)
        self.refresh()

    def show_error(self, message):
        self.set_sessions([])
        self.message.setText(message)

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
        percentage = f'{100 * good / total:.1f}%' if total else '—'
        self.metrics['sessions'].setText(str(len(rows)))
        self.metrics['time'].setText(duration(total))
        self.metrics['good'].setText(percentage)
        self.metrics['alerts'].setText(str(sum(s['alert_count'] for s in rows)))
        self.table_count_badge.setText(f'{len(rows)} phiên')

        for key, bar in self.bars:
            seconds = sum(s[key] for s in rows)
            bar.setValue(round(1000 * seconds / total) if total else 0)
            bar.value_label.setText(
                f'{duration(seconds)}  ·  {100 * seconds / total:.1f}%' if total else 'Chưa có dữ liệu'
            )
        self.message.setText(
            'Chưa có phiên trong khoảng thời gian này.' if not rows else ''
        )
        self.export_button.setEnabled(bool(rows))
        self.table.setRowCount(len(rows))
        for row, session in enumerate(rows):
            values = [
                local_date(session['created_at']).strftime('%d/%m/%Y %H:%M'),
                *(duration(session[k]) for k in ('total_time', 'good_time', 'bad_time', 'unknown_time')),
                f'{100 * session["good_time"] / session["total_time"]:.1f}%' if session['total_time'] else '—',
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
            writer.writerows(self.filtered_sessions)

    def choose_export(self):
        path, _ = QFileDialog.getSaveFileName(
            self, 'Xuất lịch sử phiên', 'lich_su_tu_the.csv', 'CSV (*.csv)'
        )
        if not path:
            return
        if not path.lower().endswith('.csv'):
            path += '.csv'
        try:
            self.export_csv(path)
        except OSError:
            self.message.setText('Không ghi được tệp. Hãy chọn thư mục có quyền ghi và thử lại.')
        else:
            self.message.setText(f'Đã xuất {len(self.filtered_sessions)} phiên: {path}')
