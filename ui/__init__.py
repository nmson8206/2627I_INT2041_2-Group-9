"""Gói giao diện người dùng (UI) của ứng dụng Theo dõi tư thế AI.

Xuất các widget thành phần độc lập:
- MainWindow: Cửa sổ chính điều phối giao diện.
- HeaderWidget, VideoCardWidget, StatusCardWidget, FooterWidget: Các thẻ giao diện mô-đun.
"""

from .footer import FooterWidget
from .header import HeaderWidget
from .main_window import MainWindow
from .status_card import StatusCardWidget
from .video_card import VideoCardWidget

__all__ = [
    "FooterWidget",
    "HeaderWidget",
    "MainWindow",
    "StatusCardWidget",
    "VideoCardWidget",
]
