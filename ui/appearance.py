"""Tạo style giao diện từ QSS gốc; không thay đổi cấu hình camera/AI."""

import re
from pathlib import Path

from PySide6.QtCore import QByteArray, QRectF, Qt
from PySide6.QtGui import QIcon, QPainter, QPixmap
from PySide6.QtSvg import QSvgRenderer

# Màu nền, chữ và viền được ánh xạ riêng để nút vẫn giữ độ tương phản.
DARK_BACKGROUNDS = {
    '#ffffff': '#1e293b', '#f8fafc': '#0f172a', '#f1f5f9': '#273449',
    '#edf2f8': '#162236', '#edf2f7': '#243247', '#e2e8f0': '#334155',
    '#eef2ff': '#2a2850', '#e0e7ff': '#353263',
    '#ecfdf5': '#12372f', '#f0fdf4': '#12372f', '#d1fae5': '#174638',
    '#fffbeb': '#3b301b', '#fef3c7': '#49391d',
    '#fef2f2': '#3c232c', '#fff8f8': '#35222b', '#eff6ff': '#1d3150',
}
DARK_TEXT = {
    '#0f172a': '#f1f5f9', '#1e293b': '#f1f5f9', '#334155': '#e2e8f0',
    '#475569': '#cbd5e1', '#64748b': '#a3b2c7', '#718097': '#a3b2c7',
    '#94a3b8': '#8b9bb2', '#4f46e5': '#a5b4fc', '#4338ca': '#c7d2fe',
    '#6366f1': '#a5b4fc', '#6366a0': '#a5b4fc',
    '#065f46': '#a7f3d0', '#047857': '#6ee7b7', '#854d0e': '#fde68a',
    '#b45309': '#fcd34d', '#b91c1c': '#fca5a5', '#dc2626': '#fca5a5',
    '#1d4ed8': '#93c5fd', '#c08080': '#bd8e9b',
}
DARK_BORDERS = {
    '#e2e8f0': '#334155', '#cbd5e1': '#475569', '#c8d2e1': '#475569',
    '#f1f5f9': '#334155',
    '#edf2f7': '#334155', '#c7d2fe': '#504b82', '#e0e7ff': '#504b82',
    '#a5b4fc': '#818cf8', '#bbf7d0': '#28634f', '#a7f3d0': '#28634f',
    '#6ee7b7': '#368367', '#fde68a': '#75602c', '#fecaca': '#75404e',
    '#f1dede': '#67404b', '#bfdbfe': '#395a82',
}


def build_stylesheet(source: str, dark: bool, large_text: bool) -> str:
    if dark:
        def recolor(match):
            prop, value = match.groups()
            colors = DARK_TEXT if prop == 'color' else (
                DARK_BACKGROUNDS if prop.startswith('background') else DARK_BORDERS
            )
            value = re.sub(r'#[0-9a-fA-F]{6}', lambda m: colors.get(m[0].lower(), m[0]), value)
            return f'{prop}:{value};'
        source = re.sub(
            r'\b(color|background(?:-color)?|border(?:-color|-left|-right|-top|-bottom)?):([^;{}]+);',
            recolor, source,
        )
        source = source.replace('/chevron_down.svg', '/chevron_down_dark.svg')
        source = source.replace('/toggle_off.svg', '/toggle_off_dark.svg')
        source = source.replace('/toggle_on.svg', '/toggle_on_dark.svg')
    if large_text:
        source = re.sub(r'font-size:\s*([\d.]+)px',
                        lambda m: f'font-size: {float(m[1]) * 1.2:g}px', source)
    return source


def sidebar_icon(path: Path, dark: bool) -> QIcon:
    if not dark:
        return QIcon(str(path))
    svg = path.read_bytes()
    for original, replacement in ((b'#64748b', b'#a3b2c7'),
                                  (b'#475569', b'#cbd5e1'),
                                  (b'#4f46e5', b'#a5b4fc')):
        svg = svg.replace(original, replacement)
    renderer = QSvgRenderer(QByteArray(svg))
    pixmap = QPixmap(48, 48)
    pixmap.setDevicePixelRatio(2)
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap)
    renderer.render(painter, QRectF(0, 0, 24, 24))
    painter.end()
    return QIcon(pixmap)
