"""Gói giao diện người dùng (UI) của ứng dụng theo dõi tư thế ngồi.

Xuất các widget thành phần độc lập:
- MainWindow: Cửa sổ chính điều phối giao diện.
- SidebarWidget: Thanh điều hướng dạng trượt (Gemini Rail).
- HeaderWidget, VideoCardWidget, StatusCardWidget, FooterWidget: Các thẻ giao diện mô-đun.
"""

from .footer import FooterWidget
from .header import HeaderWidget
from .main_window import MainWindow
from .sidebar import SidebarWidget
from .status_card import StatusCardWidget
from .video_card import VideoCardWidget

__all__ = [
    "FooterWidget",
    "HeaderWidget",
    "MainWindow",
    "SidebarWidget",
    "StatusCardWidget",
    "VideoCardWidget",
]
