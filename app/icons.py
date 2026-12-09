"""Векторные иконки приложения.

Иконки рисуются из SVG в памяти под несколько масштабов, поэтому не
пикселят на экранах с высокой плотностью и не обрезаются шрифтом.
"""

import os

from PyQt6.QtCore import QByteArray, QRectF, Qt
from PyQt6.QtGui import QIcon, QPainter, QPixmap
from PyQt6.QtSvg import QSvgRenderer

from . import config

_SVG = """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24">
  <path fill="{color}" d="{path}"/>
</svg>"""

_PATHS = {
    'gear': (
        'M19.14 12.94c.04-.3.06-.61.06-.94 0-.32-.02-.64-.07-.94l2.03-1.58'
        'c.18-.14.23-.41.12-.61l-1.92-3.32c-.12-.22-.37-.29-.59-.22l-2.39.96'
        'c-.5-.38-1.03-.7-1.62-.94l-.36-2.54c-.04-.24-.24-.41-.48-.41h-3.84'
        'c-.24 0-.43.17-.47.41l-.36 2.54c-.59.24-1.13.57-1.62.94l-2.39-.96'
        'c-.22-.08-.47 0-.59.22L2.74 8.87c-.12.21-.08.47.12.61l2.03 1.58'
        'c-.05.3-.09.63-.09.94s.02.64.07.94l-2.03 1.58c-.18.14-.23.41-.12.61'
        'l1.92 3.32c.12.22.37.29.59.22l2.39-.96c.5.38 1.03.7 1.62.94l.36 2.54'
        'c.05.24.24.41.48.41h3.84c.24 0 .44-.17.47-.41l.36-2.54'
        'c.59-.24 1.13-.56 1.62-.94l2.39.96c.22.08.47 0 .59-.22l1.92-3.32'
        'c.12-.22.07-.47-.12-.61l-2.01-1.58zM12 15.6c-1.98 0-3.6-1.62-3.6-3.6'
        's1.62-3.6 3.6-3.6 3.6 1.62 3.6 3.6-1.62 3.6-3.6 3.6z'
    ),
    'chevron_left': 'M15.41 7.41L14 6l-6 6 6 6 1.41-1.41L10.83 12z',
    'chevron_right': 'M8.59 16.59L13.17 12 8.59 7.41 10 6l6 6-6 6z',
    'check': 'M9 16.17L4.83 12l-1.42 1.41L9 19 21 7l-1.41-1.41z',
    'plus': 'M19 13h-6v6h-2v-6H5v-2h6V5h2v6h6z',
    'minus': 'M19 13H5v-2h14z',
    'close': (
        'M19 6.41L17.59 5 12 10.59 6.41 5 5 6.41 10.59 12 5 17.59 6.41 19 '
        '12 13.41 17.59 19 19 17.59 13.41 12z'
    ),
    'database': (
        'M4 6c0 1.11.89 2 2 2h12c1.11 0 2-.89 2-2s-.89-2-2-2H6c-1.11 0-2 .89-2 '
        '2zm0 5c0 1.11.89 2 2 2h12c1.11 0 2-.89 2-2s-.89-2-2-2H6c-1.11 0-2 '
        '.89-2 2zm0 5c0 1.11.89 2 2 2h12c1.11 0 2-.89 2-2s-.89-2-2-2H6c-1.11 0-2 '
        '.89-2 2z'
    ),
    'folder': (
        'M10 4H4c-1.1 0-1.99.9-1.99 2L2 18c0 1.1.9 2 2 2h16c1.1 0 2-.9 2-2V8'
        'c0-1.1-.9-2-2-2h-8l-2-2z'
    ),
    'archive': (
        'M20.54 5.23l-1.39-1.68C18.88 3.21 18.47 3 18 3H6c-.47 0-.88.21-1.16.55'
        'L3.46 5.23C3.17 5.57 3 6.02 3 6.5V19c0 1.1.9 2 2 2h14c1.1 0 2-.9 2-2'
        'V6.5c0-.48-.17-.93-.46-1.27zM12 17.5L6.5 12H10v-2h4v2h3.5L12 17.5z'
        'M5.12 5l.81-1h12l.94 1H5.12z'
    ),
    'warning': 'M1 21h22L12 2 1 21zm12-3h-2v-2h2v2zm0-4h-2v-4h2v4z',
    'clipboard': (
        'M19 3h-4.18C14.4 1.84 13.3 1 12 1c-1.3 0-2.4.84-2.82 2H5c-1.1 0-2 '
        '.9-2 2v14c0 1.1.9 2 2 2h14c1.1 0 2-.9 2-2V5c0-1.1-.9-2-2-2zm-7 0'
        'c.55 0 1 .45 1 1s-.45 1-1 1-1-.45-1-1 .45-1 1-1zm7 16H5V5h2v3h10V5h2v14z'
    ),
    'check_circle': (
        'M12 2C6.48 2 2 6.48 2 12s4.48 10 10 10 10-4.48 10-10S17.52 2 12 2zm-2 '
        '15l-5-5 1.41-1.41L10 14.17l7.59-7.59L19 8l-9 9z'
    ),
    'trending_up': (
        'M16 6l2.29 2.29-4.88 4.88-4-4L2 16.59 3.41 18l6-6 4 4 6.3-6.29L22 12V6z'
    ),
    'star': (
        'M12 17.27L18.18 21l-1.64-7.03L22 9.24l-7.19-.61L12 2 9.19 8.63 2 9.24'
        'l5.46 4.73L5.82 21z'
    ),
}


def make_icon(name, color='#64748B', size=24):
    """Иконка по имени из SVG, готовая к любому масштабу."""
    path = _PATHS[name]
    svg = _SVG.format(color=color, path=path)
    renderer = QSvgRenderer(QByteArray(svg.encode('utf-8')))

    icon = QIcon()
    for scale in (1, 1.5, 2, 3):
        pixels = max(8, int(round(size * scale)))
        pixmap = QPixmap(pixels, pixels)
        pixmap.fill(Qt.GlobalColor.transparent)

        painter = QPainter(pixmap)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        renderer.render(painter, QRectF(0, 0, pixels, pixels))
        painter.end()

        icon.addPixmap(pixmap)
    return icon


def gear_icon(color='#475569', size=22):
    return make_icon('gear', color, size)


def chevron_left_icon(color='#475569', size=22):
    return make_icon('chevron_left', color, size)


def chevron_right_icon(color='#475569', size=22):
    return make_icon('chevron_right', color, size)


def plus_icon(color='#475569', size=20):
    return make_icon('plus', color, size)


def minus_icon(color='#475569', size=20):
    return make_icon('minus', color, size)


def app_icon():
    """Иконка приложения: сначала app_icon.ico, иначе исходный SVG."""
    path = config.icon_path()
    if path and os.path.exists(path):
        return QIcon(path)

    svg_path = config.svg_icon_path()
    if svg_path and os.path.exists(svg_path):
        with open(svg_path, 'r', encoding='utf-8') as file:
            svg = file.read()
        renderer = QSvgRenderer(QByteArray(svg.encode('utf-8')))
        pixmap = QPixmap(256, 256)
        pixmap.fill(Qt.GlobalColor.transparent)
        painter = QPainter(pixmap)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        renderer.render(painter, QRectF(0, 0, 256, 256))
        painter.end()
        return QIcon(pixmap)

    return QIcon()
