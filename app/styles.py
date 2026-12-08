"""Общая тема оформления приложения."""

from PyQt6.QtCore import QEasingCurve, QPropertyAnimation
from PyQt6.QtGui import QColor, QFont
from PyQt6.QtWidgets import (
    QApplication, QGraphicsDropShadowEffect, QGraphicsOpacityEffect, QWidget
)

FONT_FAMILY = "Segoe UI"

COLORS = {
    'bg': '#F4F7FC',
    'card': '#FFFFFF',
    'border': '#E6ECF5',
    'text': '#0F172A',
    'muted': '#64748B',
    'subtle': '#94A3B8',
    'primary': '#3B82F6',
    'primary_dark': '#2563EB',
    'primary_soft': '#EFF6FF',
    'green': '#10B981',
    'green_dark': '#059669',
    'green_soft': '#ECFDF5',
    'red': '#EF4444',
    'red_dark': '#DC2626',
    'red_soft': '#FEF2F2',
    'amber': '#F59E0B',
    'amber_dark': '#B45309',
    'amber_soft': '#FFF7ED',
    'indigo': '#6366F1',
    'indigo_soft': '#EEF2FF',
    'slate_soft': '#F8FAFC',
    'slate_border': '#EEF2F7',
}


APP_QSS = f"""
* {{
    font-family: "{FONT_FAMILY}";
}}
QMainWindow, QDialog {{
    background-color: {COLORS['bg']};
}}
QWidget {{
    color: {COLORS['text']};
    font-size: 10pt;
}}
QLabel {{
    background: transparent;
}}
QFrame#Card {{
    background-color: {COLORS['card']};
    border: 1px solid {COLORS['border']};
    border-radius: 16px;
}}
QLabel#PageTitle {{
    font-size: 22px;
    font-weight: 700;
    color: {COLORS['text']};
}}
QLabel#PageSubtitle {{
    font-size: 12px;
    color: {COLORS['muted']};
}}
QLabel#SectionTitle {{
    font-size: 14px;
    font-weight: 700;
    color: {COLORS['text']};
}}
QLabel#SectionHint {{
    font-size: 10.5px;
    color: {COLORS['subtle']};
}}
QLabel#Overline {{
    font-size: 10px;
    font-weight: 700;
    color: {COLORS['subtle']};
}}
QLabel#KpiTitle {{
    font-size: 11px;
    font-weight: 600;
    color: {COLORS['muted']};
}}
QLabel#KpiValue {{
    font-size: 24px;
    font-weight: 700;
    color: {COLORS['text']};
}}
QLabel#KpiHint {{
    font-size: 10.5px;
    color: {COLORS['subtle']};
}}
QLabel#QuestionText {{
    font-size: 16px;
    font-weight: 600;
    color: {COLORS['text']};
}}
QLabel#TimerValue {{
    font-size: 20px;
    font-weight: 700;
    color: {COLORS['primary_dark']};
}}
QLabel#HistoryEmpty {{
    color: {COLORS['subtle']};
    font-size: 11.5px;
}}
QPushButton {{
    border-radius: 10px;
    padding: 10px 16px;
    font-size: 12px;
    font-weight: 600;
}}
QPushButton#PrimaryButton {{
    background-color: {COLORS['primary']};
    color: #FFFFFF;
    border: none;
}}
QPushButton#PrimaryButton:hover {{
    background-color: {COLORS['primary_dark']};
}}
QPushButton#PrimaryButton:pressed {{
    background-color: #1D4ED8;
}}
QPushButton#PrimaryButton:disabled {{
    background-color: #E2E8F0;
    color: #94A3B8;
}}
QPushButton#SecondaryButton {{
    background-color: {COLORS['primary_soft']};
    color: {COLORS['primary_dark']};
    border: 1px solid #DBEAFE;
}}
QPushButton#SecondaryButton:hover {{
    background-color: #DBEAFE;
}}
QPushButton#GhostButton {{
    background-color: transparent;
    color: {COLORS['muted']};
    border: 1px solid #E2E8F0;
}}
QPushButton#GhostButton:hover {{
    background-color: {COLORS['slate_soft']};
    border-color: #CBD5E1;
}}
QPushButton#GhostButton:disabled {{
    color: #CBD5E1;
    border-color: #EEF2F7;
}}
QPushButton#MistakesButton {{
    background-color: {COLORS['amber_soft']};
    color: {COLORS['amber_dark']};
    border: 1px solid #FED7AA;
}}
QPushButton#MistakesButton:hover {{
    background-color: #FFEDD5;
}}
QPushButton#MistakesButton:disabled {{
    background-color: {COLORS['slate_soft']};
    color: {COLORS['subtle']};
    border-color: {COLORS['border']};
}}
QPushButton#DangerButton {{
    background-color: {COLORS['red_soft']};
    color: {COLORS['red_dark']};
    border: 1px solid #FECACA;
}}
QPushButton#DangerButton:hover {{
    background-color: #FEE2E2;
}}
QPushButton#IconButton {{
    background-color: {COLORS['slate_soft']};
    color: #475569;
    border: 1px solid {COLORS['border']};
    border-radius: 12px;
    padding: 0px;
    font-size: 1px;
    font-weight: 600;
}}
QPushButton#IconButton:hover {{
    background-color: {COLORS['primary_soft']};
    border-color: #BFDBFE;
    color: {COLORS['primary_dark']};
}}
QPushButton#IconButton:disabled {{
    color: #CBD5E1;
    background-color: #F8FAFC;
}}
QFrame#HistoryItem {{
    background-color: #FFFFFF;
    border: 1px solid {COLORS['slate_border']};
    border-radius: 12px;
}}
QFrame#HistoryItem:hover {{
    background-color: #F8FAFF;
    border-color: #C7DBFF;
}}
QListWidget#HistoryList {{
    background: transparent;
    border: none;
    outline: none;
}}
QListWidget#HistoryList::item {{
    background: transparent;
    border: none;
}}
QListWidget#HistoryList::item:selected {{
    background: transparent;
}}
QListWidget#QuestionList {{
    background: transparent;
    border: none;
    outline: none;
    font-size: 11.5px;
}}
QListWidget#QuestionList::item {{
    border-radius: 8px;
    margin: 2px 0;
    padding: 8px 10px;
}}
QListWidget#QuestionList::item:hover {{
    background-color: {COLORS['primary_soft']};
}}
QListWidget#QuestionList::item:selected {{
    background-color: #DBEAFE;
    color: #1D4ED8;
    font-weight: 600;
}}
QFrame#OptionCard {{
    background-color: #FFFFFF;
    border: 1px solid #E2E8F0;
    border-radius: 10px;
}}
QFrame#OptionCard:hover {{
    border-color: #93C5FD;
    background-color: #F8FAFC;
}}
QFrame#OptionCard[selected="true"] {{
    border: 2px solid {COLORS['primary']};
    background-color: {COLORS['primary_soft']};
}}
QFrame#OptionCard[correct="true"] {{
    border: 2px solid {COLORS['green']};
    background-color: {COLORS['green_soft']};
}}
QFrame#OptionCard[wrong="true"] {{
    border: 2px solid {COLORS['red']};
    background-color: {COLORS['red_soft']};
}}
QFrame#OptionCard[missed="true"] {{
    border: 1px dashed #6EE7B7;
    background-color: #F7FEFB;
}}
QFrame#OptionCard[muted="true"] {{
    background-color: {COLORS['slate_soft']};
    border-color: {COLORS['slate_border']};
}}
QFrame#QuestionCard {{
    background-color: #FFFFFF;
    border: 1px solid {COLORS['border']};
    border-radius: 14px;
}}
QFrame#ControlsCard {{
    background-color: #FFFFFF;
    border: 1px solid {COLORS['border']};
    border-radius: 14px;
}}
QProgressBar {{
    background-color: #EEF2F7;
    border: none;
    border-radius: 4px;
}}
QProgressBar::chunk {{
    background-color: {COLORS['primary']};
    border-radius: 4px;
}}
QSpinBox {{
    background-color: #FFFFFF;
    color: {COLORS['text']};
    border: 1px solid #E2E8F0;
    border-radius: 10px;
    padding: 4px 8px;
    min-height: 30px;
    font-size: 12px;
    font-weight: 600;
}}
QSpinBox:hover {{
    border-color: #CBD5E1;
}}
QSpinBox:focus {{
    border-color: #93C5FD;
}}
QSpinBox:disabled {{
    background-color: {COLORS['slate_soft']};
    color: {COLORS['subtle']};
}}
QLabel#StepperLabel {{
    font-size: 11px;
    font-weight: 600;
    color: {COLORS['muted']};
}}
QFrame#Stepper {{
    background-color: #FFFFFF;
    border: 1px solid #E2E8F0;
    border-radius: 12px;
}}
QFrame#Stepper:disabled {{
    background-color: {COLORS['slate_soft']};
}}
QPushButton#StepperButton {{
    background-color: transparent;
    border: none;
    border-radius: 10px;
    padding: 0px;
    font-size: 1px;
}}
QPushButton#StepperButton:hover:!disabled {{
    background-color: {COLORS['primary_soft']};
}}
QPushButton#StepperButton:pressed:!disabled {{
    background-color: #DBEAFE;
}}
QPushButton#StepperButton:disabled {{
    background-color: transparent;
}}
QSpinBox#StepperInput {{
    background-color: transparent;
    border: none;
    border-radius: 8px;
    padding: 0px;
    min-height: 32px;
    font-size: 15px;
    font-weight: 700;
    color: {COLORS['text']};
}}
QSpinBox#StepperInput:focus {{
    border: none;
    background-color: {COLORS['primary_soft']};
}}
QSpinBox#StepperInput:disabled {{
    background-color: transparent;
    color: {COLORS['subtle']};
}}
QScrollBar:vertical {{
    background: transparent;
    width: 8px;
    margin: 0px;
}}
QScrollBar::handle:vertical {{
    background: #CBD5E1;
    min-height: 26px;
    border-radius: 4px;
}}
QScrollBar::handle:vertical:hover {{
    background: #94A3B8;
}}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{
    height: 0px;
}}
QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {{
    background: transparent;
}}
QScrollBar:horizontal {{
    height: 0px;
}}
QToolTip {{
    background-color: {COLORS['text']};
    color: #FFFFFF;
    border: none;
    padding: 6px 8px;
    border-radius: 6px;
    font-size: 10pt;
}}
QMessageBox {{
    background-color: #FFFFFF;
}}
QMessageBox QLabel {{
    color: {COLORS['text']};
    font-size: 10pt;
}}
QMessageBox QPushButton {{
    background-color: {COLORS['primary_soft']};
    color: {COLORS['primary_dark']};
    border: 1px solid #DBEAFE;
    border-radius: 8px;
    padding: 7px 16px;
    min-width: 74px;
}}
QMessageBox QPushButton:hover {{
    background-color: #DBEAFE;
}}
QMessageBox QPushButton:pressed {{
    background-color: #BFDBFE;
}}
"""


def apply_theme(app=None):
    """Применяет единый стиль ко всему приложению (идемпотентно)."""
    if app is None:
        app = QApplication.instance()
    if app is None:
        return
    if app.property('a1_theme_applied'):
        return
    app.setStyle('Fusion')
    app.setFont(QFont(FONT_FAMILY, 10))
    app.setStyleSheet(APP_QSS)
    app.setProperty('a1_theme_applied', True)


def add_shadow(widget, blur=22, y_offset=5, alpha=26):
    """Мягкая тень для карточки."""
    effect = QGraphicsDropShadowEffect(widget)
    effect.setBlurRadius(blur)
    effect.setOffset(0, y_offset)
    effect.setColor(QColor(15, 23, 42, alpha))
    widget.setGraphicsEffect(effect)
    return effect


def fade_in(widget: QWidget, duration=280, start=0.0, end=1.0):
    """Плавное появление виджета. Возвращает анимацию (нужно сохранить ссылку)."""
    previous = getattr(widget, '_a1_fade_animation', None)
    if previous is not None:
        previous.stop()

    if not isinstance(widget.graphicsEffect(), QGraphicsOpacityEffect):
        effect = QGraphicsOpacityEffect(widget)
        widget.setGraphicsEffect(effect)
    else:
        effect = widget.graphicsEffect()

    animation = QPropertyAnimation(effect, b'opacity', widget)
    animation.setDuration(duration)
    animation.setStartValue(start)
    animation.setEndValue(end)
    animation.setEasingCurve(QEasingCurve.Type.OutCubic)

    def cleanup():
        # Эффект нужен только на время анимации: если оставить его на окне,
        # вложенные эффекты графиков могут ломать перерисовку.
        if widget.graphicsEffect() is effect:
            widget.setGraphicsEffect(None)
            widget.update()

    animation.finished.connect(cleanup)
    animation.start()
    widget._a1_fade_animation = animation
    return animation


def plural_ru(number, forms):
    """Склонение русских существительных: forms = ('ответ', 'ответа', 'ответов')."""
    number = abs(int(number))
    if number % 10 == 1 and number % 100 != 11:
        return forms[0]
    if 2 <= number % 10 <= 4 and not 12 <= number % 100 <= 14:
        return forms[1]
    return forms[2]
