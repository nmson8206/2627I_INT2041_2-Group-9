"""Thanh điều hướng bên trái (Sidebar) phong cách Google Gemini.

File này quản lý:
- Thanh điều hướng trượt linh hoạt: Thu gọn dạng thanh icon (68px) và mở rộng (230px).
- Hiệu ứng chuyển động mượt mà (Slide Animation) khi đóng/mở bằng nút Hamburger.
- 3 mục điều hướng chính:
  1. Theo dõi trực tiếp (Giao diện chính với camera)
  2. Lịch sử & Thống kê (Dữ liệu thống kê phiên làm việc)
  3. Cài đặt hệ thống (Cấu hình thiết bị & cảnh báo, đặt ở gần đáy)
- Phát tín hiệu page_changed(int) khi người dùng chọn mục.
"""

from pathlib import Path

from PySide6.QtCore import (
    QEasingCurve,
    QParallelAnimationGroup,
    QPropertyAnimation,
    QSize,
    Qt,
    Signal,
)
from PySide6.QtGui import QIcon

from .appearance import sidebar_icon
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

ICONS_DIR = Path(__file__).parent / "icons"

COLLAPSED_WIDTH = 68
EXPANDED_WIDTH = 250
ANIMATION_DURATION_MS = 220


class SidebarWidget(QFrame):
    """Thanh điều hướng Sidebar dạng trượt có thể thu gọn thành thanh icon rail."""

    page_changed = Signal(int)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("sidebar")

        self._expanded = False
        self._current_index = 0

        # Kích thước ban đầu: dạng thanh icon thu gọn
        self.setFixedWidth(COLLAPSED_WIDTH)

        # Layout chính của thanh bên
        self.layout_main = QVBoxLayout(self)
        self.layout_main.setContentsMargins(12, 16, 12, 16)
        self.layout_main.setSpacing(10)
        self.layout_main.setAlignment(Qt.AlignmentFlag.AlignHCenter)

        # 1. Hàng trên cùng: Nút Hamburger + Logo & Tiêu đề nhóm
        self._build_top_header()

        # 2. Nhóm nút điều hướng chính
        self._build_nav_buttons()

        # 3. Chân thanh bên: Phiên bản v1.0.0
        self.version_lbl = QLabel("v1.0.0")
        self.version_lbl.setObjectName("sidebarVersion")
        self.version_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.version_lbl.hide()
        self.layout_main.addWidget(self.version_lbl)

        # Thiết lập hiệu ứng chuyển động trượt (Slide Animation)
        self._setup_animation()

        # Cập nhật giao diện ban đầu (thu gọn)
        self._update_button_states()

    def _build_top_header(self) -> None:
        """Tạo cụm tiêu đề trên cùng với nút Hamburger toggle."""
        self.top_row = QHBoxLayout()
        self.top_row.setSpacing(10)
        self.top_row.setContentsMargins(0, 0, 0, 0)

        # Nút đóng/mở Sidebar dạng tròn
        self.btn_toggle = QPushButton()
        self.btn_toggle.setObjectName("btnToggleSidebar")
        self.btn_toggle.setIcon(QIcon(str(ICONS_DIR / "menu.svg")))
        self.btn_toggle.setIconSize(QSize(22, 22))
        self.btn_toggle.setFixedSize(44, 44)
        self.btn_toggle.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_toggle.setToolTip("Mở rộng thanh điều hướng")
        self.btn_toggle.clicked.connect(self.toggle)
        self.top_row.addWidget(self.btn_toggle)

        # Logo và Tên hệ thống (chỉ hiện khi mở rộng)
        self.brand_widget = QWidget()
        self.brand_widget.setObjectName("brandWidget")
        brand_layout = QHBoxLayout(self.brand_widget)
        brand_layout.setContentsMargins(0, 0, 0, 0)
        brand_layout.setSpacing(8)

        logo_icon = QLabel()
        logo_icon.setPixmap(QIcon(str(ICONS_DIR / "posture_logo.svg")).pixmap(28, 28))
        logo_icon.setFixedSize(28, 28)

        brand_text = QVBoxLayout()
        brand_text.setSpacing(1)
        brand_text.setContentsMargins(0, 0, 0, 0)

        title = QLabel("CỘT SỐNG VÀNG")
        title.setObjectName("brandTitle")
        sub = QLabel("Smart Posture Guard")
        sub.setObjectName("brandSubtitle")

        brand_text.addWidget(title)
        brand_text.addWidget(sub)

        brand_layout.addWidget(logo_icon)
        brand_layout.addLayout(brand_text)
        brand_layout.addStretch(1)

        self.brand_widget.hide()
        self.top_row.addWidget(self.brand_widget, 1)

        self.layout_main.addLayout(self.top_row)
        self.layout_main.addSpacing(14)

    def _build_nav_buttons(self) -> None:
        """Tạo 3 nút điều hướng: Theo dõi, Thống kê và Cài đặt ở đáy."""
        self._normal_icons = [
            QIcon(str(ICONS_DIR / "camera.svg")),
            QIcon(str(ICONS_DIR / "chart.svg")),
            QIcon(str(ICONS_DIR / "settings.svg")),
        ]
        self._active_icons = [
            QIcon(str(ICONS_DIR / "camera_active.svg")),
            QIcon(str(ICONS_DIR / "chart_active.svg")),
            QIcon(str(ICONS_DIR / "settings_active.svg")),
        ]

        # Mục 1: Giao diện chính / Theo dõi trực tiếp
        self.btn_tracking = QPushButton()
        self.btn_tracking.setProperty("class", "navButton")
        self.btn_tracking.setIcon(self._active_icons[0])
        self.btn_tracking.setIconSize(QSize(22, 22))
        self.btn_tracking.setFixedSize(44, 44)
        self.btn_tracking.setToolTip("Theo dõi trực tiếp")
        self.btn_tracking.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_tracking.clicked.connect(lambda: self._on_nav_clicked(0))
        self.layout_main.addWidget(self.btn_tracking)

        # Mục 2: Lịch sử & Thống kê
        self.btn_analytics = QPushButton()
        self.btn_analytics.setProperty("class", "navButton")
        self.btn_analytics.setIcon(self._normal_icons[1])
        self.btn_analytics.setIconSize(QSize(22, 22))
        self.btn_analytics.setFixedSize(44, 44)
        self.btn_analytics.setToolTip("Lịch sử và Thống kê")
        self.btn_analytics.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_analytics.clicked.connect(lambda: self._on_nav_clicked(1))
        self.layout_main.addWidget(self.btn_analytics)

        # Đẩy nút Cài đặt xuống gần chân trang
        self.layout_main.addStretch(1)

        # Mục 3: Cài đặt hệ thống (ở gần cuối)
        self.btn_settings = QPushButton()
        self.btn_settings.setProperty("class", "navButton")
        self.btn_settings.setIcon(self._normal_icons[2])
        self.btn_settings.setIconSize(QSize(22, 22))
        self.btn_settings.setFixedSize(44, 44)
        self.btn_settings.setToolTip("Cài đặt hệ thống")
        self.btn_settings.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_settings.clicked.connect(lambda: self._on_nav_clicked(2))
        self.layout_main.addWidget(self.btn_settings)

        self.buttons = [self.btn_tracking, self.btn_analytics, self.btn_settings]
        self._button_labels = [
            "  Theo dõi trực tiếp",
            "  Lịch sử && Thống kê",
            "  Cài đặt hệ thống",
        ]

    def set_dark_mode(self, dark: bool) -> None:
        self.btn_toggle.setIcon(sidebar_icon(ICONS_DIR / "menu.svg", dark))
        self._normal_icons = [sidebar_icon(ICONS_DIR / f"{name}.svg", dark)
                              for name in ("camera", "chart", "settings")]
        self._active_icons = [sidebar_icon(ICONS_DIR / f"{name}_active.svg", dark)
                              for name in ("camera", "chart", "settings")]
        self._update_button_states()

    def _setup_animation(self) -> None:
        """Thiết lập animation trượt co giãn chiều rộng mượt mà."""
        self.anim_group = QParallelAnimationGroup(self)

        self.anim_min = QPropertyAnimation(self, b"minimumWidth")
        self.anim_min.setDuration(ANIMATION_DURATION_MS)
        self.anim_min.setEasingCurve(QEasingCurve.Type.InOutCubic)

        self.anim_max = QPropertyAnimation(self, b"maximumWidth")
        self.anim_max.setDuration(ANIMATION_DURATION_MS)
        self.anim_max.setEasingCurve(QEasingCurve.Type.InOutCubic)

        self.anim_group.addAnimation(self.anim_min)
        self.anim_group.addAnimation(self.anim_max)
        self.anim_group.finished.connect(self._on_animation_finished)

    def toggle(self) -> None:
        """Bật/tắt trạng thái mở rộng hoặc thu gọn với hiệu ứng trượt."""
        if self.anim_group.state() == QPropertyAnimation.State.Running:
            return

        self._expanded = not self._expanded

        if self._expanded:
            # Bắt đầu trượt mở rộng
            self.anim_min.setStartValue(COLLAPSED_WIDTH)
            self.anim_min.setEndValue(EXPANDED_WIDTH)
            self.anim_max.setStartValue(COLLAPSED_WIDTH)
            self.anim_max.setEndValue(EXPANDED_WIDTH)

            # Cập nhật text và trạng thái nút ngay khi bắt đầu mở rộng
            self._update_button_states()
            self.btn_toggle.setToolTip("Thu gọn thanh điều hướng")
            self.brand_widget.show()
            self.version_lbl.show()
            self.layout_main.setContentsMargins(14, 16, 14, 16)
        else:
            # Bắt đầu trượt thu gọn
            self.anim_min.setStartValue(EXPANDED_WIDTH)
            self.anim_min.setEndValue(COLLAPSED_WIDTH)
            self.anim_max.setStartValue(EXPANDED_WIDTH)
            self.anim_max.setEndValue(COLLAPSED_WIDTH)

            # Ẩn text ngay để thu gọn gọn gàng dạng icon
            self._update_button_states()
            self.btn_toggle.setToolTip("Mở rộng thanh điều hướng")
            self.brand_widget.hide()
            self.version_lbl.hide()
            self.layout_main.setContentsMargins(12, 16, 12, 16)

        self.anim_group.start()

    def _on_animation_finished(self) -> None:
        """Đảm bảo chiều rộng cố định sau khi animation hoàn tất."""
        target_width = EXPANDED_WIDTH if self._expanded else COLLAPSED_WIDTH
        self.setFixedWidth(target_width)

    def _on_nav_clicked(self, index: int) -> None:
        """Xử lý khi người dùng nhấn chọn một mục."""
        self.set_active_page(index)
        self.page_changed.emit(index)

    def set_active_page(self, index: int) -> None:
        """Đổi mục đang được kích hoạt và cập nhật màu sắc."""
        self._current_index = index
        self._update_button_states()

    def _update_button_states(self) -> None:
        """Cập nhật kích thước, nhãn và icon của các nút theo trạng thái mở rộng/thu gọn."""
        for idx, btn in enumerate(self.buttons):
            is_active = (idx == self._current_index)
            btn.setIcon(self._active_icons[idx] if is_active else self._normal_icons[idx])

            if self._expanded:
                btn.setText(self._button_labels[idx])
                btn.setFixedSize(EXPANDED_WIDTH - 28, 44)
                btn.setProperty("collapsed", False)
            else:
                btn.setText("")
                btn.setFixedSize(44, 44)
                btn.setProperty("collapsed", True)

            status = "active" if is_active else "inactive"
            btn.setProperty("status", status)
            btn.style().unpolish(btn)
            btn.style().polish(btn)

    @property
    def is_expanded(self) -> bool:
        """Kiểm tra thanh bên đang ở trạng thái mở rộng hay thu gọn."""
        return self._expanded
