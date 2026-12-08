"""Сборка иконки приложения: tests_icon.svg -> app_icon.png / app_icon.ico."""

import os
import sys

from PyQt6.QtCore import QByteArray, QRectF, Qt
from PyQt6.QtGui import QGuiApplication, QImage, QPainter
from PyQt6.QtSvg import QSvgRenderer

PROJECT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ASSETS_DIR = os.path.join(PROJECT_DIR, 'assets')
SVG_PATH = os.path.join(ASSETS_DIR, 'tests_icon.svg')
PNG_PATH = os.path.join(ASSETS_DIR, 'app_icon.png')
ICO_PATH = os.path.join(ASSETS_DIR, 'app_icon.ico')

ICO_SIZES = (16, 24, 32, 48, 64, 128, 256)


def render_svg(path, size):
    with open(path, 'r', encoding='utf-8') as file:
        svg = file.read()

    renderer = QSvgRenderer(QByteArray(svg.encode('utf-8')))
    if not renderer.isValid():
        raise RuntimeError(f"Некорректный SVG: {path}")

    image = QImage(size, size, QImage.Format.Format_ARGB32)
    image.fill(Qt.GlobalColor.transparent)

    painter = QPainter(image)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
    renderer.render(painter, QRectF(0, 0, size, size))
    painter.end()
    return image


def main():
    app = QGuiApplication(sys.argv)

    image = render_svg(SVG_PATH, 256)
    if not image.save(PNG_PATH):
        raise RuntimeError(f"Не удалось сохранить {PNG_PATH}")

    from PIL import Image

    base = Image.open(PNG_PATH).convert('RGBA')
    base.save(
        ICO_PATH, format='ICO',
        sizes=[(size, size) for size in ICO_SIZES]
    )

    with Image.open(ICO_PATH) as ico:
        print('ICO sizes:', ico.info.get('sizes'))
    print('saved', ICO_PATH, os.path.getsize(ICO_PATH), 'bytes')
    print('saved', PNG_PATH, os.path.getsize(PNG_PATH), 'bytes')
    return 0


if __name__ == '__main__':
    sys.exit(main())
