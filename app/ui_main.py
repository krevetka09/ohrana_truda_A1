import math

from PyQt6.QtCore import Qt, QSize, pyqtSignal
from PyQt6.QtGui import QColor
from PyQt6.QtWidgets import (
    QFrame, QHBoxLayout, QLabel, QListWidget, QListWidgetItem, QMainWindow,
    QMessageBox, QProgressBar, QPushButton, QScrollArea, QSizePolicy,
    QVBoxLayout, QWidget
)
from matplotlib.backends.backend_qtagg import FigureCanvasQTAgg as FigureCanvas
from matplotlib.figure import Figure

from . import config
from .data_manager import DataManager
from .icons import gear_icon, make_icon
from .styles import (
    COLORS, add_shadow, apply_theme, fade_in, plural_ru
)
from .ui_manage import ManageDialog
from .ui_test import TestingWindow


def _format_score(value):
    if abs(value - round(value)) < 0.01:
        return str(int(round(value)))
    return f"{value:.2f}".rstrip('0').rstrip('.')


class ElidedLabel(QLabel):
    """QLabel, который сам сокращает текст с многоточием по ширине."""

    def __init__(self, text='', parent=None):
        super().__init__(parent)
        self._full_text = ''
        self.setSizePolicy(
            QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred
        )
        self.setText(text)

    def setText(self, text):
        self._full_text = ' '.join(str(text).split())
        self._update_elided()

    def full_text(self):
        return self._full_text

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._update_elided()

    def _update_elided(self):
        width = max(0, self.width() - 2)
        if width <= 0:
            super().setText(self._full_text)
            return
        elided = self.fontMetrics().elidedText(
            self._full_text, Qt.TextElideMode.ElideRight, width
        )
        super().setText(elided)


def _clear_layout(layout):
    while layout.count():
        item = layout.takeAt(0)
        widget = item.widget()
        if widget is not None:
            widget.deleteLater()
            continue
        child = item.layout()
        if child is not None:
            _clear_layout(child)


class HistoryItem(QFrame):
    clicked = pyqtSignal()

    def __init__(self, result, parent=None):
        super().__init__(parent)
        self.setObjectName('HistoryItem')
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFixedHeight(76)

        passed = result.get('passed', False)
        strong = COLORS['green_dark'] if passed else COLORS['red_dark']
        soft = COLORS['green_soft'] if passed else COLORS['red_soft']

        layout = QHBoxLayout(self)
        layout.setContentsMargins(10, 9, 12, 9)
        layout.setSpacing(10)

        status = QLabel()
        status.setFixedSize(34, 34)
        status.setAlignment(Qt.AlignmentFlag.AlignCenter)
        status.setStyleSheet(
            f"background-color: {soft}; border-radius: 17px;"
        )
        status.setPixmap(
            make_icon('check' if passed else 'close', strong, 18).pixmap(
                18, 18
            )
        )
        status.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        layout.addWidget(status)

        text_layout = QVBoxLayout()
        text_layout.setSpacing(2)
        title = QLabel(f"Тест №{result.get('test_id', '')}")
        title.setStyleSheet(
            "font-size: 12px; font-weight: 600; color: #1E293B;"
        )
        title.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        meta = QLabel(f"{result.get('date', '')} · {result.get('duration', '—')}")
        meta.setStyleSheet("font-size: 10px; color: #94A3B8;")
        meta.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        text_layout.addWidget(title)
        text_layout.addWidget(meta)
        layout.addLayout(text_layout, 1)

        score = QLabel(
            f"{_format_score(result.get('score', 0))}/"
            f"{result.get('max_score', 0)}"
        )
        score.setAlignment(
            Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter
        )
        score.setStyleSheet(
            f"font-size: 13px; font-weight: 700; color: {strong};"
        )
        score.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        layout.addWidget(score)

        self.setToolTip(
            f"Тест №{result.get('test_id', '')} от {result.get('date', '')}\n"
            f"Результат: {_format_score(result.get('score', 0))} "
            f"из {result.get('max_score', 0)}\n"
            f"Время: {result.get('duration', '—')}"
        )

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self.clicked.emit()
        super().mousePressEvent(event)


class KpiCard(QFrame):
    def __init__(self, icon, title, accent, soft, parent=None):
        super().__init__(parent)
        self.setObjectName('Card')
        self.setFixedHeight(90)
        self.setMinimumWidth(0)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        add_shadow(self, blur=18, y_offset=4, alpha=18)

        layout = QHBoxLayout(self)
        layout.setContentsMargins(13, 12, 13, 12)
        layout.setSpacing(11)

        icon_label = QLabel()
        icon_label.setFixedSize(40, 40)
        icon_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        icon_label.setStyleSheet(
            f"background-color: {soft}; border-radius: 12px;"
        )
        if isinstance(icon, str):
            icon_label.setText(icon)
            icon_label.setStyleSheet(
                f"background-color: {soft}; color: {accent};"
                "border-radius: 12px; font-size: 17px; font-weight: 700;"
            )
        else:
            icon_label.setPixmap(icon.pixmap(21, 21))
        layout.addWidget(icon_label)

        text_layout = QVBoxLayout()
        text_layout.setSpacing(0)
        title_label = QLabel(title)
        title_label.setObjectName('KpiTitle')
        title_label.setMinimumWidth(0)
        self.value_label = QLabel('—')
        self.value_label.setObjectName('KpiValue')
        self.value_label.setMinimumWidth(0)
        self.hint_label = QLabel('нет данных')
        self.hint_label.setObjectName('KpiHint')
        self.hint_label.setMinimumWidth(0)
        text_layout.addWidget(title_label)
        text_layout.addWidget(self.value_label)
        text_layout.addWidget(self.hint_label)
        layout.addLayout(text_layout, 1)


class LegendRow(QWidget):
    def __init__(self, color, label, value, percent, muted=False, parent=None):
        super().__init__(parent)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(8)

        dot = QLabel()
        dot.setFixedSize(10, 10)
        dot.setStyleSheet(
            f"background-color: {color}; border-radius: 5px;"
        )
        layout.addWidget(dot)

        text_color = COLORS['subtle'] if muted else COLORS['muted']
        name = QLabel(label)
        name.setStyleSheet(f"font-size: 11px; color: {text_color};")
        layout.addWidget(name)
        layout.addStretch()

        value_color = COLORS['subtle'] if muted else COLORS['text']
        amount = QLabel(f"{int(value)} · {percent:.0f}%")
        amount.setStyleSheet(
            f"font-size: 11px; font-weight: 600; color: {value_color};"
        )
        layout.addWidget(amount)


class DifficultRow(QWidget):
    def __init__(self, number, item, max_wrong, parent=None):
        super().__init__(parent)
        self.setFixedHeight(48)

        question = item['question']
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 3, 0, 3)
        layout.setSpacing(8)

        rank = QLabel(str(number))
        rank.setFixedSize(24, 24)
        rank.setAlignment(Qt.AlignmentFlag.AlignCenter)
        rank.setStyleSheet(
            f"background-color: {COLORS['red_soft']};"
            f"color: {COLORS['red_dark']}; border-radius: 12px;"
            "font-size: 10px; font-weight: 700;"
        )
        layout.addWidget(rank)

        body = QVBoxLayout()
        body.setSpacing(4)
        text = ElidedLabel(question['text'])
        text.setStyleSheet("font-size: 11px; color: #334155;")
        text.setToolTip(question['text'])
        body.addWidget(text)

        progress = QProgressBar()
        progress.setRange(0, max(1, max_wrong))
        progress.setValue(item['wrong'])
        progress.setTextVisible(False)
        progress.setFixedHeight(4)
        progress.setStyleSheet(
            "QProgressBar { background-color: #F1F5F9; border: none;"
            "border-radius: 2px; }"
            f"QProgressBar::chunk {{ background-color: {COLORS['red']};"
            "border-radius: 2px; }"
        )
        body.addWidget(progress)
        layout.addLayout(body, 1)

        errors = QLabel(str(item['wrong']))
        errors.setFixedWidth(22)
        errors.setAlignment(Qt.AlignmentFlag.AlignCenter)
        errors.setStyleSheet(
            f"color: {COLORS['red_dark']}; font-size: 11px; font-weight: 700;"
        )
        errors.setToolTip(
            f"Ошибок: {item['wrong']} из {item['asked']} попыток"
        )
        layout.addWidget(errors)


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        apply_theme()
        self.setWindowTitle("Охрана труда · Тестирование А1")
        self.setMinimumSize(1080, 680)
        self._apply_initial_size()
        self._fade_done = False
        self._difficult_all = []
        self.init_ui()
        self.update_statistics_view()

    def _apply_initial_size(self):
        width, height = 1220, 760
        screen = self.screen()
        if screen is not None:
            available = screen.availableGeometry()
            width = min(width, max(1080, available.width() - 60))
            height = min(height, max(680, available.height() - 60))
        self.resize(width, height)

    # ------------------------------------------------------------------
    # Построение интерфейса
    # ------------------------------------------------------------------
    @staticmethod
    def _make_card():
        card = QFrame()
        card.setObjectName('Card')
        add_shadow(card, blur=20, y_offset=5, alpha=20)
        return card

    def init_ui(self):
        central = QWidget()
        self.setCentralWidget(central)
        root = QVBoxLayout(central)
        root.setContentsMargins(26, 20, 26, 22)
        root.setSpacing(16)

        root.addWidget(self._build_header())

        body = QHBoxLayout()
        body.setSpacing(16)
        body.addWidget(self._build_left_column())
        body.addWidget(self._build_right_area(), 1)
        root.addLayout(body, 1)
        self._refresh_questions_info()

    def _build_header(self):
        header = QWidget()
        layout = QHBoxLayout(header)
        layout.setContentsMargins(2, 0, 2, 0)
        layout.setSpacing(14)

        logo = QLabel('')
        logo.setFixedSize(54, 54)
        logo.setStyleSheet(
            "background: qlineargradient(x1:0, y1:0, x2:1, y2:1,"
            " stop:0 #3B82F6, stop:1 #6366F1);"
            "border-radius: 16px;"
        )
        layout.addWidget(logo)

        titles = QVBoxLayout()
        titles.setSpacing(1)
        self.lbl_title = ElidedLabel("Тестирование по охране труда")
        self.lbl_title.setObjectName('PageTitle')
        self.lbl_subtitle = QLabel()
        self.lbl_subtitle.setObjectName('PageSubtitle')
        titles.addWidget(self.lbl_title)
        titles.addWidget(self.lbl_subtitle)
        layout.addLayout(titles, 1)

        self.lbl_threshold = QLabel()
        self.lbl_threshold.setFixedHeight(44)
        self.lbl_threshold.setAlignment(
            Qt.AlignmentFlag.AlignCenter
        )
        self.lbl_threshold.setStyleSheet(
            f"background-color: {COLORS['green_soft']};"
            f"color: {COLORS['green_dark']};"
            "border: 1px solid #A7F3D0; border-radius: 12px;"
            "padding: 0px 18px; font-size: 11.5px; font-weight: 600;"
        )
        layout.addWidget(self.lbl_threshold)

        self.btn_manage = QPushButton("Управление")
        self.btn_manage.setObjectName('GhostButton')
        self.btn_manage.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_manage.setFixedHeight(44)
        self.btn_manage.setMinimumWidth(158)
        self.btn_manage.setIcon(gear_icon(COLORS['muted'], 20))
        self.btn_manage.setIconSize(QSize(20, 20))
        self.btn_manage.setToolTip(
            "Параметры теста, импорт базы вопросов, сохранение прогресса "
            "и очистка истории"
        )
        self.btn_manage.clicked.connect(self.open_manage_dialog)
        layout.addWidget(self.btn_manage)
        return header

    def _refresh_questions_info(self):
        try:
            questions = DataManager.load_questions()
        except (OSError, ValueError):
            questions = []
        count = len(questions)

        if count:
            base_name = DataManager.get_questions_name()
            title_text = (
                f"Тестирование по базе вопросов '{base_name}'"
            )
            self.lbl_title.setText(title_text)
            self.lbl_title.setToolTip(title_text)
            self.lbl_subtitle.setText(
                f"{count} "
                f"{plural_ru(count, ('вопрос', 'вопроса', 'вопросов'))} · "
                f"порог {config.PASS_THRESHOLD} из {config.TOTAL_QUESTIONS}"
            )
            self.lbl_threshold.setVisible(True)
            self.lbl_threshold.setText(
                f"✓  Порог прохождения  {config.PASS_THRESHOLD} / "
                f"{config.TOTAL_QUESTIONS}"
            )
            question_word = plural_ru(
                config.TOTAL_QUESTIONS, ('вопрос', 'вопроса', 'вопросов')
            )
            question_adjective = (
                'случайный' if question_word == 'вопрос' else 'случайных'
            )
            self.lbl_quick_description.setText(
                f"{config.TOTAL_QUESTIONS} {question_adjective} "
                f"{question_word} из базы. "
                "На каждый вопрос отводится неограниченное время."
            )
            self.btn_start.setEnabled(True)
        else:
            self.lbl_title.setText("Загрузите базу вопросов")
            self.lbl_title.setToolTip("")
            self.lbl_subtitle.setText(
                "Импортируйте CSV-файл через «Управление»"
            )
            self.lbl_threshold.setVisible(False)
            self.lbl_quick_description.setText(
                "Чтобы начать тестирование, загрузите базу вопросов "
                "в окне «Управление»."
            )
            self.btn_start.setEnabled(False)

    def _build_left_column(self):
        column = QWidget()
        column.setFixedWidth(322)
        layout = QVBoxLayout(column)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(14)

        quick_card = self._make_card()
        quick_layout = QVBoxLayout(quick_card)
        quick_layout.setContentsMargins(18, 16, 18, 18)
        quick_layout.setSpacing(9)

        overline = QLabel("БЫСТРЫЙ СТАРТ")
        overline.setObjectName('Overline')
        quick_layout.addWidget(overline)

        heading = QLabel("Проверьте свои знания")
        heading.setStyleSheet(
            "font-size: 15px; font-weight: 700; color: #0F172A;"
        )
        quick_layout.addWidget(heading)

        self.lbl_quick_description = QLabel()
        self.lbl_quick_description.setWordWrap(True)
        self.lbl_quick_description.setStyleSheet(
            "font-size: 11.5px; color: #64748B; line-height: 135%;"
        )
        quick_layout.addWidget(self.lbl_quick_description)

        self.btn_start = QPushButton("Начать тестирование")
        self.btn_start.setObjectName('PrimaryButton')
        self.btn_start.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_start.setFixedHeight(46)
        self.btn_start.clicked.connect(self.start_new_test)
        quick_layout.addWidget(self.btn_start)

        self.btn_mistakes_quick = QPushButton("Работа над ошибками")
        self.btn_mistakes_quick.setObjectName('MistakesButton')
        self.btn_mistakes_quick.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_mistakes_quick.setFixedHeight(42)
        self.btn_mistakes_quick.clicked.connect(self.start_mistakes_test)
        quick_layout.addWidget(self.btn_mistakes_quick)

        self.lbl_mistakes_hint = QLabel(
            "Вопросы, в которых вы чаще всего ошибались"
        )
        self.lbl_mistakes_hint.setWordWrap(True)
        self.lbl_mistakes_hint.setStyleSheet(
            "font-size: 10.5px; color: #94A3B8;"
        )
        quick_layout.addWidget(self.lbl_mistakes_hint)
        layout.addWidget(quick_card)

        history_card = self._make_card()
        history_layout = QVBoxLayout(history_card)
        history_layout.setContentsMargins(14, 14, 14, 12)
        history_layout.setSpacing(8)

        history_header = QHBoxLayout()
        history_header.setSpacing(8)
        history_title = QLabel("История тестов")
        history_title.setObjectName('SectionTitle')
        history_header.addWidget(history_title)
        history_header.addStretch()
        self.lbl_history_count = QLabel("0")
        self.lbl_history_count.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.lbl_history_count.setStyleSheet(
            f"background-color: {COLORS['primary_soft']};"
            f"color: {COLORS['primary_dark']}; border-radius: 10px;"
            "padding: 2px 9px; font-size: 10px; font-weight: 700;"
        )
        history_header.addWidget(self.lbl_history_count)
        history_layout.addLayout(history_header)

        self.tests_list = QListWidget()
        self.tests_list.setObjectName('HistoryList')
        self.tests_list.setSpacing(6)
        self.tests_list.setHorizontalScrollBarPolicy(
            Qt.ScrollBarPolicy.ScrollBarAlwaysOff
        )
        self.tests_list.setVerticalScrollMode(
            QListWidget.ScrollMode.ScrollPerPixel
        )
        history_layout.addWidget(self.tests_list, 1)

        self.history_empty = QLabel(
            "Пока нет пройденных тестов.\n"
            "Начните первое тестирование!"
        )
        self.history_empty.setObjectName('HistoryEmpty')
        self.history_empty.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.history_empty.setWordWrap(True)
        self.history_empty.setMinimumHeight(120)
        history_layout.addWidget(self.history_empty, 1)

        layout.addWidget(history_card, 1)
        return column

    def _build_right_area(self):
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setHorizontalScrollBarPolicy(
            Qt.ScrollBarPolicy.ScrollBarAlwaysOff
        )
        scroll.setStyleSheet(
            "QScrollArea { background: transparent; border: none; }"
            "QWidget#ScrollBody { background: transparent; }"
        )

        body = QWidget()
        body.setObjectName('ScrollBody')
        layout = QVBoxLayout(body)
        layout.setContentsMargins(0, 0, 8, 0)
        layout.setSpacing(14)

        kpi_row = QHBoxLayout()
        kpi_row.setSpacing(12)
        total_card = KpiCard(
            make_icon('clipboard', COLORS['primary'], 21),
            'Тестов пройдено',
            COLORS['primary'], COLORS['primary_soft']
        )
        total_card.setMinimumWidth(0)
        self.lbl_total_tests = total_card.value_label
        self.lbl_total_answers = total_card.hint_label
        kpi_row.addWidget(total_card)

        passed_card = KpiCard(
            make_icon('check_circle', COLORS['green'], 21),
            'Успешно',
            COLORS['green'], COLORS['green_soft']
        )
        self.lbl_passed_tests = passed_card.value_label
        self.lbl_passed_hint = passed_card.hint_label
        kpi_row.addWidget(passed_card)

        avg_card = KpiCard(
            make_icon('trending_up', COLORS['indigo'], 21),
            'Средний балл',
            COLORS['indigo'], COLORS['indigo_soft']
        )
        self.lbl_avg_correct = avg_card.value_label
        self.lbl_avg_hint = avg_card.hint_label
        kpi_row.addWidget(avg_card)

        best_card = KpiCard(
            make_icon('star', COLORS['amber'], 21),
            'Лучший балл',
            COLORS['amber'], COLORS['amber_soft']
        )
        self.lbl_best_score = best_card.value_label
        self.lbl_best_hint = best_card.hint_label
        kpi_row.addWidget(best_card)
        layout.addLayout(kpi_row)

        charts_row = QHBoxLayout()
        charts_row.setSpacing(14)
        charts_row.addWidget(self._build_donut_card(), 5)
        charts_row.addWidget(self._build_difficult_card(), 6)
        layout.addLayout(charts_row)

        layout.addWidget(self._build_dynamics_card())
        layout.addStretch()

        scroll.setWidget(body)
        return scroll

    def _build_donut_card(self):
        card = self._make_card()
        card.setFixedHeight(320)
        layout = QVBoxLayout(card)
        layout.setContentsMargins(16, 14, 16, 14)
        layout.setSpacing(6)

        header = QHBoxLayout()
        title = QLabel("Распределение ответов")
        title.setObjectName('SectionTitle')
        header.addWidget(title)
        header.addStretch()
        hint = QLabel("за всё время")
        hint.setObjectName('SectionHint')
        header.addWidget(hint)
        layout.addLayout(header)

        content = QHBoxLayout()
        content.setSpacing(8)

        self.figure = Figure(figsize=(3.1, 3.1), dpi=100)
        self.figure.patch.set_alpha(0)
        self.canvas = FigureCanvas(self.figure)
        self.canvas.setMinimumSize(160, 180)
        self.canvas.setSizePolicy(
            QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding
        )
        self.canvas.setStyleSheet("background: transparent;")
        content.addWidget(self.canvas, 1)

        legend = QWidget()
        self.legend_layout = QVBoxLayout(legend)
        self.legend_layout.setContentsMargins(0, 12, 2, 12)
        self.legend_layout.setSpacing(11)
        self.legend_layout.setAlignment(Qt.AlignmentFlag.AlignVCenter)
        content.addWidget(legend, 1)

        layout.addLayout(content, 1)
        return card

    def _build_difficult_card(self):
        card = self._make_card()
        card.setFixedHeight(320)
        layout = QVBoxLayout(card)
        layout.setContentsMargins(16, 14, 16, 14)
        layout.setSpacing(6)

        header = QHBoxLayout()
        title = QLabel("Вопросы повышенной сложности")
        title.setObjectName('SectionTitle')
        header.addWidget(title)
        header.addStretch()
        self.lbl_difficult_count = QLabel("0")
        self.lbl_difficult_count.setStyleSheet(
            f"background-color: {COLORS['red_soft']};"
            f"color: {COLORS['red_dark']}; border-radius: 9px;"
            "padding: 2px 8px; font-size: 9px; font-weight: 700;"
        )
        header.addWidget(self.lbl_difficult_count)
        layout.addLayout(header)

        self.difficult_rows = QWidget()
        self.difficult_rows.setMinimumWidth(0)
        self.difficult_layout = QVBoxLayout(self.difficult_rows)
        self.difficult_layout.setContentsMargins(0, 2, 0, 0)
        self.difficult_layout.setSpacing(0)
        layout.addWidget(self.difficult_rows, 1)

        self.btn_mistakes_card = QPushButton(
            "Пройти по сложным вопросам"
        )
        self.btn_mistakes_card.setObjectName('MistakesButton')
        self.btn_mistakes_card.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_mistakes_card.setFixedHeight(36)
        self.btn_mistakes_card.clicked.connect(self.start_mistakes_test)
        layout.addWidget(self.btn_mistakes_card)
        return card

    def _build_dynamics_card(self):
        card = self._make_card()
        card.setFixedHeight(200)
        layout = QVBoxLayout(card)
        layout.setContentsMargins(16, 14, 16, 12)
        layout.setSpacing(4)

        header = QHBoxLayout()
        title = QLabel("Динамика результатов")
        title.setObjectName('SectionTitle')
        header.addWidget(title)
        header.addStretch()
        hint = QLabel("последние 10 тестов")
        hint.setObjectName('SectionHint')
        header.addWidget(hint)
        layout.addLayout(header)

        self.bar_figure = Figure(figsize=(6.4, 2.0), dpi=100)
        self.bar_figure.patch.set_alpha(0)
        self.bar_canvas = FigureCanvas(self.bar_figure)
        self.bar_canvas.setMinimumHeight(145)
        self.bar_canvas.setMinimumWidth(0)
        self.bar_canvas.setStyleSheet("background: transparent;")
        layout.addWidget(self.bar_canvas)
        return card

    # ------------------------------------------------------------------
    # Статистика
    # ------------------------------------------------------------------
    def update_statistics_view(self):
        results = DataManager.get_all_results()
        stats = DataManager.get_statistics()

        total_tests = len(results)
        passed_tests = sum(1 for result in results if result['passed'])
        total_answers = int(stats.get('total_answers', 0))

        self.lbl_total_tests.setText(str(total_tests))
        self.lbl_total_answers.setText(
            f"{total_answers} {plural_ru(total_answers, ('ответ', 'ответа', 'ответов'))}"
        )
        self.lbl_passed_tests.setText(str(passed_tests))

        if total_tests:
            pass_rate = passed_tests / total_tests * 100
            avg_percent = sum(r['percent'] for r in results) / total_tests
            avg_points = sum(
                r['score'] / r['max_score'] * config.TOTAL_QUESTIONS
                for r in results if r['max_score']
            ) / total_tests
            best = max(results, key=lambda r: r['percent'])

            self.lbl_passed_hint.setText(f"{pass_rate:.0f}% успешных")
            self.lbl_avg_correct.setText(f"{avg_percent:.0f}%")
            self.lbl_avg_hint.setText(
                f"≈ {avg_points:.1f} из {config.TOTAL_QUESTIONS}"
            )
            self.lbl_best_score.setText(f"{best['percent']:.0f}%")
            self.lbl_best_hint.setText(
                f"{_format_score(best['score'])} из {best['max_score']}"
            )
        else:
            self.lbl_passed_hint.setText("нет данных")
            self.lbl_avg_correct.setText("—")
            self.lbl_avg_hint.setText("нет данных")
            self.lbl_best_score.setText("—")
            self.lbl_best_hint.setText("нет данных")

        self._update_donut(stats)
        self._update_dynamics(results)
        self._update_difficult(bool(results))
        self.populate_tests_list(results)

        if self.isVisible():
            fade_in(self.canvas, duration=260, start=0.45)
            fade_in(self.bar_canvas, duration=280, start=0.45)

    def _update_donut(self, stats):
        correct = int(stats.get('correct_questions', 0))
        partial = int(stats.get('partial_answers', 0))
        incorrect = int(stats.get('incorrect_answers', 0))
        unanswered = int(stats.get('unanswered', 0))
        total = correct + partial + incorrect + unanswered

        self.figure.clear()
        ax = self.figure.add_subplot(111)
        ax.set_aspect('equal')

        if total > 0:
            values = [correct, partial, incorrect, unanswered]
            colors = ['#34D399', '#FBBF24', '#F87171', '#FDE68A']
            ax.pie(
                values, colors=colors, startangle=90, counterclock=False,
                wedgeprops=dict(width=0.38, edgecolor='white', linewidth=3)
            )
            ax.text(
                0, 0.07, str(total), ha='center', va='center',
                fontsize=21, fontweight='bold', color='#0F172A'
            )
            ax.text(
                0, -0.17, 'ответов', ha='center', va='center',
                fontsize=10.5, color='#64748B'
            )
        else:
            ax.pie(
                [1], colors=['#EEF2F7'], startangle=90,
                wedgeprops=dict(width=0.38, edgecolor='white', linewidth=3)
            )
            ax.text(
                0, 0.06, 'Нет', ha='center', va='center',
                fontsize=15, fontweight='bold', color='#94A3B8'
            )
            ax.text(
                0, -0.16, 'данных', ha='center', va='center',
                fontsize=10.5, color='#94A3B8'
            )

        ax.axis('off')
        self.figure.subplots_adjust(left=0.02, right=0.98, top=0.98, bottom=0.02)
        self.canvas.draw()

        _clear_layout(self.legend_layout)
        rows = [
            ('Верно', correct, '#34D399'),
            ('Частично', partial, '#FBBF24'),
            ('Ошибки', incorrect, '#F87171'),
            ('Без ответа', unanswered, '#FDE68A'),
        ]
        for label, value, color in rows:
            percent = (value / total * 100) if total else 0
            self.legend_layout.addWidget(
                LegendRow(color, label, value, percent, muted=value == 0)
            )
        self.legend_layout.addStretch()

    def _update_dynamics(self, results):
        self.bar_figure.clear()
        ax = self.bar_figure.add_subplot(111)
        ax.set_facecolor('none')
        threshold_percent = (
            config.PASS_THRESHOLD / config.TOTAL_QUESTIONS * 100
            if config.TOTAL_QUESTIONS else 0
        )
        threshold_percent = max(0, min(100, threshold_percent))

        recent = results[-10:]
        if recent:
            values = [result['percent'] for result in recent]
            colors = [
                '#34D399' if result['passed'] else '#F87171'
                for result in recent
            ]
            positions = list(range(len(recent)))
            bars = ax.bar(
                positions, values, color=colors, width=0.58,
                zorder=3, edgecolor='none'
            )
            for bar, value in zip(bars, values):
                ax.text(
                    bar.get_x() + bar.get_width() / 2,
                    min(value + 2.5, 106),
                    f"{value:.0f}%",
                    ha='center', va='bottom', fontsize=9,
                    color='#475569'
                )

            ax.axhline(
                threshold_percent, color='#F59E0B', linewidth=1,
                linestyle=(0, (4, 3)), zorder=2
            )
            ax.text(
                -0.55, min(threshold_percent + 1.5, 108),
                f'порог {threshold_percent:.0f}%', ha='left', va='bottom',
                fontsize=8, color='#B45309'
            )
            ax.set_ylim(0, 112)
            ticks = {0, 25, 50, 75, 100}
            threshold_tick = round(threshold_percent)
            # Не добавляем порог отдельной отметкой, если она сливается
            # с соседними подписями оси.
            if all(abs(threshold_tick - tick) >= 12 for tick in ticks):
                ticks.add(threshold_tick)
            ax.set_yticks(sorted(ticks))
            ax.set_xticks(positions)
            ax.set_xticklabels(
                [f"№{result['test_id']}" for result in recent],
                fontsize=9
            )
            ax.set_xlim(-0.6, len(recent) - 0.4)
        else:
            ax.text(
                0.5, 0.55, 'Пока нет результатов',
                ha='center', va='center', fontsize=11, color='#94A3B8',
                transform=ax.transAxes
            )
            ax.text(
                0.5, 0.36, 'Пройдите первый тест — здесь появится динамика',
                ha='center', va='center', fontsize=10, color='#94A3B8',
                transform=ax.transAxes
            )
            ax.set_xticks([])
            ax.set_yticks([])

        ax.grid(
            axis='y', color='#E9EEF6', linewidth=0.8, linestyle='-',
            zorder=0
        )
        for side in ('top', 'right', 'left'):
            ax.spines[side].set_visible(False)
        ax.spines['bottom'].set_visible(bool(recent))
        ax.spines['bottom'].set_color('#E2E8F0')
        ax.tick_params(axis='both', colors='#94A3B8', length=0, labelsize=9)
        self.bar_figure.subplots_adjust(
            left=0.08, right=0.99, top=0.9, bottom=0.2
        )
        self.bar_canvas.draw()

    def _update_difficult(self, has_results=True):
        self._difficult_all = DataManager.get_difficult_question_stats()
        count = len(self._difficult_all)
        top = self._difficult_all[:5]

        _clear_layout(self.difficult_layout)
        if top:
            max_wrong = max(item['wrong'] for item in top)
            for index, item in enumerate(top, start=1):
                self.difficult_layout.addWidget(
                    DifficultRow(index, item, max_wrong)
                )
            self.difficult_layout.addStretch()
        else:
            if has_results:
                empty_text = (
                    "Отлично! Вопросов с ошибками пока нет.\n"
                    "Пройдите тестирование, чтобы увидеть слабые места."
                )
                empty_color = COLORS['green_dark']
            else:
                empty_text = (
                    "Пока нет данных.\n"
                    "Пройдите первое тестирование — здесь появятся "
                    "вопросы, требующие повторения."
                )
                empty_color = COLORS['subtle']
            empty = QLabel(empty_text)
            empty.setWordWrap(True)
            empty.setAlignment(Qt.AlignmentFlag.AlignCenter)
            empty.setStyleSheet(
                f"color: {empty_color}; font-size: 11px;"
                "padding: 24px 8px;"
            )
            self.difficult_layout.addWidget(empty, 1)

        self.lbl_difficult_count.setText(str(count))
        enabled = count > 0
        self.btn_mistakes_quick.setEnabled(enabled)
        self.btn_mistakes_card.setEnabled(enabled)

        if enabled:
            preview = min(count, config.TOTAL_QUESTIONS)
            self.btn_mistakes_quick.setText(f"Работа над ошибками · {count}")
            self.btn_mistakes_card.setText(
                f"Пройти по сложным вопросам ({preview})"
            )
            self.lbl_mistakes_hint.setText(
                f"Вопросов с ошибками: {count}. "
                "Сначала предлагаются самые проблемные."
            )
            self.btn_mistakes_quick.setToolTip(
                f"Будет задано до {preview} вопросов с ошибками"
            )
        else:
            self.btn_mistakes_quick.setText("Работа над ошибками")
            self.btn_mistakes_card.setText("Пройти по сложным вопросам")
            if has_results:
                self.lbl_mistakes_hint.setText(
                    "Пока ошибок нет — отличный результат!"
                )
            else:
                self.lbl_mistakes_hint.setText(
                    "Сначала пройдите тестирование — здесь появятся "
                    "слабые места."
                )
            self.btn_mistakes_quick.setToolTip(
                "Сначала пройдите тестирование"
            )

    def populate_tests_list(self, results=None):
        if results is None:
            results = DataManager.get_all_results()
        results = sorted(results, key=lambda r: r['test_id'], reverse=True)

        self.tests_list.clear()
        self.lbl_history_count.setText(str(len(results)))
        self.tests_list.setVisible(bool(results))
        self.history_empty.setVisible(not results)

        for result in results:
            item = QListWidgetItem()
            item.setSizeHint(QSize(0, 84))
            item.setFlags(Qt.ItemFlag.ItemIsEnabled)
            item.setData(Qt.ItemDataRole.UserRole, result)
            self.tests_list.addItem(item)

            widget = HistoryItem(result)
            widget.clicked.connect(
                lambda data=result: self.open_readonly_test_data(data)
            )
            self.tests_list.setItemWidget(item, widget)

    # ------------------------------------------------------------------
    # Действия
    # ------------------------------------------------------------------
    def open_manage_dialog(self):
        dialog = ManageDialog(self)
        dialog.questions_changed.connect(self._refresh_questions_info)
        dialog.settings_changed.connect(self._refresh_questions_info)
        dialog.data_dir_changed.connect(self._on_data_dir_changed)
        dialog.exec()
        self._refresh_questions_info()
        self.update_statistics_view()
        dialog.deleteLater()

    def _on_data_dir_changed(self):
        self._refresh_questions_info()
        self.update_statistics_view()

    def _check_questions(self):
        try:
            questions = DataManager.load_questions()
        except (OSError, ValueError):
            questions = []
        if not questions:
            QMessageBox.critical(
                self, "Ошибка",
                "Не удалось загрузить вопросы.\n"
                f"Проверьте файл:\n{config.QUESTIONS_FILE}"
            )
            return False
        return True

    def start_new_test(self):
        if not self._check_questions():
            return

        if TestingWindow(self).exec():
            self.update_statistics_view()

    def start_mistakes_test(self):
        if not self._check_questions():
            return

        difficult = DataManager.get_difficult_question_stats()
        if not difficult:
            QMessageBox.information(
                self, "Работа над ошибками",
                "Пока нет вопросов, в которых вы ошибались.\n"
                "Сначала пройдите обычное тестирование."
            )
            self.update_statistics_view()
            return

        questions = [item['question'] for item in difficult]
        questions = questions[:config.TOTAL_QUESTIONS]
        threshold = max(
            1,
            math.ceil(
                len(questions) * config.PASS_THRESHOLD / config.TOTAL_QUESTIONS
            )
        )

        message = (
            f"Будет задано {len(questions)} "
            f"{plural_ru(len(questions), ('вопрос', 'вопроса', 'вопросов'))} "
            "с наибольшим числом ошибок"
        )
        if len(difficult) > len(questions):
            message += f" (самые сложные из {len(difficult)})"
        message += (
            f".\n\nПорог прохождения: {threshold} из {len(questions)}.\n"
            "Начать?"
        )

        answer = QMessageBox.question(
            self, "Работа над ошибками", message,
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
        )
        if answer != QMessageBox.StandardButton.Yes:
            return

        window = TestingWindow(
            self, questions=questions, mode='mistakes'
        )
        if window.exec():
            self.update_statistics_view()

    def open_readonly_test(self, item):
        data = item.data(Qt.ItemDataRole.UserRole)
        if data:
            self.open_readonly_test_data(data)

    def open_readonly_test_data(self, data):
        TestingWindow(
            self, is_readonly=True, test_data=data
        ).exec()

    # ------------------------------------------------------------------
    # Анимация появления
    # ------------------------------------------------------------------
    def showEvent(self, event):
        super().showEvent(event)
        if not self._fade_done:
            self._fade_done = True
            fade_in(self.centralWidget(), duration=360, start=0.0)
