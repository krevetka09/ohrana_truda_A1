import html
import math
from datetime import datetime

from PyQt6.QtCore import Qt, QSize, QEasingCurve, QPropertyAnimation, QTimer
from PyQt6.QtGui import QColor
from PyQt6.QtWidgets import (
    QCheckBox, QDialog, QFrame, QHBoxLayout, QLabel, QListWidget,
    QListWidgetItem, QMessageBox, QProgressBar, QPushButton, QScrollArea,
    QSizePolicy, QVBoxLayout, QWidget
)

from . import config
from .data_manager import DataManager
from .icons import chevron_left_icon, chevron_right_icon
from .styles import COLORS, apply_theme, fade_in, plural_ru


class OptionWidget(QFrame):
    """Вариант ответа в виде кликабельной карточки."""

    LETTERS = "АБВГДЕЖЗИК"

    def __init__(self, parent=None, on_toggle_callback=None, letter='А'):
        super().__init__(parent)
        self.setObjectName('OptionCard')
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setSizePolicy(
            QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred
        )

        self.on_toggle_callback = on_toggle_callback
        self.letter = letter
        self._selected = False
        self._correct = False
        self._wrong = False
        self._missed = False
        self._muted = False

        # Скрытый checkbox хранит состояние и совместим со старым кодом/тестами.
        self.checkbox = QCheckBox(self)
        self.checkbox.hide()
        self.checkbox.stateChanged.connect(self._on_state_changed)

        layout = QHBoxLayout(self)
        layout.setContentsMargins(13, 11, 14, 11)
        layout.setSpacing(11)

        self.badge = QLabel(letter)
        self.badge.setFixedSize(28, 28)
        self.badge.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.badge.setAttribute(
            Qt.WidgetAttribute.WA_TransparentForMouseEvents
        )
        layout.addWidget(self.badge)

        self.label = QLabel()
        self.label.setWordWrap(True)
        self.label.setTextFormat(Qt.TextFormat.PlainText)
        self.label.setAttribute(
            Qt.WidgetAttribute.WA_TransparentForMouseEvents
        )
        self.label.setSizePolicy(
            QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred
        )
        layout.addWidget(self.label, 1)

        self._refresh_style()

    def setText(self, text):
        self.label.setText(text)

    def set_letter(self, letter):
        self.letter = letter
        self._refresh_style()

    def _on_state_changed(self, state):
        self._selected = self.checkbox.isChecked()
        self._refresh_style()
        if self.on_toggle_callback:
            self.on_toggle_callback()

    def setChecked(self, checked):
        self.checkbox.blockSignals(True)
        self.checkbox.setChecked(checked)
        self.checkbox.blockSignals(False)
        self._selected = checked
        self._refresh_style()

    def isChecked(self):
        return self.checkbox.isChecked()

    def set_state(self, selected=False, correct=False, wrong=False,
                  enabled=True):
        self._selected = bool(selected)
        self._correct = bool(correct)
        self._wrong = bool(wrong)
        self.checkbox.blockSignals(True)
        self.checkbox.setChecked(self._selected)
        self.checkbox.blockSignals(False)
        self.setEnabled(enabled)
        self._refresh_style()

    def setEnabled(self, enabled):
        super().setEnabled(enabled)
        self.checkbox.setEnabled(enabled)
        self.setCursor(
            Qt.CursorShape.PointingHandCursor if enabled
            else Qt.CursorShape.ArrowCursor
        )
        self._refresh_style()

    def _refresh_style(self):
        self._muted = (
            not self.isEnabled() and not self._selected
            and not self._correct and not self._wrong
        )
        self._missed = self._correct and not self._selected
        for name, value in (
            ('selected', self._selected),
            ('correct', self._correct),
            ('wrong', self._wrong),
            ('missed', self._missed),
            ('muted', self._muted),
        ):
            self.setProperty(name, value)

        if self._missed:
            badge_text, badge_style = '✓', (
                f"background-color: {COLORS['green_soft']};"
                f"color: {COLORS['green_dark']};"
                "border: 1px solid #A7F3D0; border-radius: 14px;"
                "font-size: 14px; font-weight: 700;"
            )
        elif self._correct:
            badge_text, badge_style = '✓', (
                f"background-color: {COLORS['green']}; color: white;"
                "border: none; border-radius: 14px;"
                "font-size: 15px; font-weight: 700;"
            )
        elif self._wrong:
            badge_text, badge_style = '✕', (
                f"background-color: {COLORS['red']}; color: white;"
                "border: none; border-radius: 14px;"
                "font-size: 15px; font-weight: 700;"
            )
        elif self._selected:
            badge_text, badge_style = '✓', (
                f"background-color: {COLORS['primary']}; color: white;"
                "border: none; border-radius: 14px;"
                "font-size: 15px; font-weight: 700;"
            )
        else:
            badge_text, badge_style = self.letter, (
                "background-color: #F1F5F9; color: #64748B;"
                "border: 1px solid #E2E8F0; border-radius: 14px;"
                "font-size: 11px; font-weight: 700;"
            )

        self.badge.setText(badge_text)
        self.badge.setStyleSheet(badge_style)

        if self._missed:
            color = '#047857'
        elif self._correct:
            color = '#065F46'
        elif self._wrong:
            color = '#991B1B'
        elif self._muted:
            color = '#94A3B8'
        else:
            color = '#334155'
        self.label.setStyleSheet(
            f"font-size: 12.5px; color: {color}; background: transparent;"
        )

        self.style().unpolish(self)
        self.style().polish(self)
        self.update()

    def mousePressEvent(self, event):
        if (
            event.button() == Qt.MouseButton.LeftButton
            and self.checkbox.isEnabled()
        ):
            self.checkbox.setChecked(not self.checkbox.isChecked())
        super().mousePressEvent(event)


class TestingWindow(QDialog):
    def __init__(self, parent=None, is_readonly=False, test_data=None,
                 questions=None, mode='standard'):
        super().__init__(parent)
        apply_theme()

        self.is_readonly = is_readonly
        self.test_data = test_data
        self.mode = mode
        self._fade_done = False

        self.setWindowTitle(self._window_title())
        self.setMinimumSize(1000, 640)
        self._apply_initial_size()

        self.all_questions_pool = DataManager.load_questions()
        self.start_time = None if is_readonly else datetime.now()

        if self.is_readonly and self.test_data:
            self.questions = []
            details = self.test_data.get('details', {})
            for q_id_str in details.keys():
                try:
                    q_id = int(q_id_str)
                except (TypeError, ValueError):
                    continue
                for question in self.all_questions_pool:
                    if question['id'] == q_id:
                        self.questions.append(question)
                        break
        elif questions is not None:
            self.questions = list(questions)
        else:
            self.questions = DataManager.get_uniform_questions()

        self.answers = {}
        if self.is_readonly and self.test_data:
            for key, value in self.test_data.get('details', {}).items():
                try:
                    self.answers[int(key)] = value
                except (TypeError, ValueError):
                    continue

        self.current_q_index = 0
        self.option_widgets = []
        self.active_option_count = 0
        self.pass_threshold = self._threshold_for(len(self.questions))

        self._timer = QTimer(self)
        self._timer.setInterval(1000)
        self._timer.timeout.connect(self._update_timer)
        self._progress_animation = None

        self.init_ui()

        if self.questions:
            self.question_list.blockSignals(True)
            self.question_list.setCurrentRow(0)
            self.question_list.blockSignals(False)
            self.load_question(0)
            if not self.is_readonly:
                self._timer.start()
        else:
            QMessageBox.critical(
                self, "Ошибка",
                "Не удалось загрузить вопросы.\n"
                f"Проверьте файл:\n{config.QUESTIONS_FILE}"
            )

    def _window_title(self):
        if self.is_readonly and self.test_data:
            return (
                f"Тестирование №{self.test_data.get('test_id', '')} "
                f"от {self.test_data.get('date', '')}"
            )
        if self.mode == 'mistakes':
            return "Работа над ошибками · Охрана труда (А1)"
        return "Тестирование по охране труда (А1)"

    def _apply_initial_size(self):
        width, height = 1120, 700
        screen = self.screen()
        if screen is not None:
            available = screen.availableGeometry()
            width = min(width, max(1000, available.width() - 60))
            height = min(height, max(640, available.height() - 60))
        self.resize(width, height)

    @staticmethod
    def _threshold_for(question_count):
        if question_count <= 0:
            return 0
        return max(
            1,
            math.ceil(
                question_count * config.PASS_THRESHOLD / config.TOTAL_QUESTIONS
            )
        )

    # ------------------------------------------------------------------
    # Построение интерфейса
    # ------------------------------------------------------------------
    def init_ui(self):
        # QDialog не имеет centralWidget(), поэтому анимируем отдельный
        # контейнер, а не само окно.
        self.content = QWidget()
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.addWidget(self.content)

        root = QVBoxLayout(self.content)
        root.setContentsMargins(20, 16, 20, 18)
        root.setSpacing(12)

        root.addWidget(self._build_header())

        body = QHBoxLayout()
        body.setSpacing(12)
        body.addWidget(self._build_sidebar())
        body.addLayout(self._build_main_area(), 1)
        root.addLayout(body, 1)

    def _build_header(self):
        card = QFrame()
        card.setObjectName('Card')
        layout = QHBoxLayout(card)
        layout.setContentsMargins(20, 13, 20, 13)
        layout.setSpacing(14)

        titles = QVBoxLayout()
        titles.setSpacing(1)

        if self.is_readonly:
            overline_text = "ПРОСМОТР РЕЗУЛЬТАТА"
            title_text = "Результат тестирования"
        elif self.mode == 'mistakes':
            overline_text = "РЕЖИМ ПОВТОРЕНИЯ"
            title_text = "Работа над ошибками"
        else:
            overline_text = "КОНТРОЛЬ ЗНАНИЙ"
            title_text = "Тестирование по охране труда"

        overline = QLabel(overline_text)
        overline.setObjectName('Overline')
        titles.addWidget(overline)

        title = QLabel(title_text)
        title.setObjectName('PageTitle')
        titles.addWidget(title)

        question_word = plural_ru(
            len(self.questions),
            ('вопрос', 'вопроса', 'вопросов')
        )
        if self.is_readonly:
            subtitle_text = (
                f"Тест №{self.test_data.get('test_id', '')} · "
                f"{self.test_data.get('date', '')} · "
                f"{len(self.questions)} {question_word}"
            )
        else:
            subtitle_text = (
                f"{len(self.questions)} {question_word} · "
                f"порог {self.pass_threshold} из {len(self.questions)}"
            )
        subtitle = QLabel(subtitle_text)
        subtitle.setObjectName('PageSubtitle')
        titles.addWidget(subtitle)
        layout.addLayout(titles, 1)

        timer_box = QVBoxLayout()
        timer_box.setSpacing(0)
        timer_box.setAlignment(Qt.AlignmentFlag.AlignRight)
        self.timer_label = QLabel("00:00")
        self.timer_label.setObjectName('TimerValue')
        self.timer_label.setAlignment(Qt.AlignmentFlag.AlignRight)
        timer_caption = QLabel(
            "время теста" if self.is_readonly else "затрачено"
        )
        timer_caption.setObjectName('SectionHint')
        timer_caption.setAlignment(Qt.AlignmentFlag.AlignRight)
        timer_box.addWidget(self.timer_label)
        timer_box.addWidget(timer_caption)
        layout.addLayout(timer_box)

        if self.is_readonly and self.test_data:
            self.timer_label.setText(
                self.test_data.get('duration') or '—'
            )
        return card

    def _build_sidebar(self):
        card = QFrame()
        card.setObjectName('Card')
        card.setFixedWidth(238)
        layout = QVBoxLayout(card)
        layout.setContentsMargins(12, 13, 12, 12)
        layout.setSpacing(8)

        header = QHBoxLayout()
        header.setSpacing(6)
        title = QLabel("Вопросы")
        title.setObjectName('SectionTitle')
        header.addWidget(title)
        header.addStretch()
        self.lbl_answered = QLabel(f"0/{len(self.questions)}")
        self.lbl_answered.setStyleSheet(
            f"background-color: {COLORS['primary_soft']};"
            f"color: {COLORS['primary_dark']}; border-radius: 10px;"
            "padding: 3px 9px; font-size: 10.5px; font-weight: 700;"
        )
        header.addWidget(self.lbl_answered)
        layout.addLayout(header)

        self.question_list = QListWidget()
        self.question_list.setObjectName('QuestionList')
        self.question_list.setHorizontalScrollBarPolicy(
            Qt.ScrollBarPolicy.ScrollBarAlwaysOff
        )
        self.question_list.setVerticalScrollMode(
            QListWidget.ScrollMode.ScrollPerPixel
        )
        self.question_list.currentRowChanged.connect(self.load_question)

        for i, question in enumerate(self.questions):
            item = QListWidgetItem()
            item.setToolTip(question['text'])
            item.setText(f"Вопрос {i + 1}")
            item.setSizeHint(QSize(0, 38))
            item.setForeground(QColor(COLORS['muted']))
            if self.is_readonly:
                color = self._readonly_item_color(question['id'])
                symbol = self._symbol_for_color(color)
                item.setText(f"{symbol}  Вопрос {i + 1}")
                item.setForeground(color)
            self.question_list.addItem(item)

        layout.addWidget(self.question_list, 1)

        if not self.is_readonly:
            self.btn_finish = QPushButton("Завершить тестирование")
            self.btn_finish.setObjectName('DangerButton')
            self.btn_finish.setCursor(Qt.CursorShape.PointingHandCursor)
            self.btn_finish.setFixedHeight(44)
            self.btn_finish.clicked.connect(self.finish_testing)
            layout.addWidget(self.btn_finish)
        return card

    def _build_main_area(self):
        layout = QVBoxLayout()
        layout.setSpacing(10)

        self.scroll_area = QScrollArea()
        self.scroll_area.setWidgetResizable(True)
        self.scroll_area.setFrameShape(QFrame.Shape.NoFrame)
        self.scroll_area.setHorizontalScrollBarPolicy(
            Qt.ScrollBarPolicy.ScrollBarAlwaysOff
        )
        self.scroll_area.setStyleSheet(
            "QScrollArea { background: transparent; border: none; }"
            "QWidget#ScrollBody { background: transparent; }"
        )

        scroll_content = QWidget()
        scroll_content.setObjectName('ScrollBody')
        scroll_layout = QVBoxLayout(scroll_content)
        scroll_layout.setContentsMargins(0, 0, 8, 0)
        scroll_layout.setSpacing(10)

        self.question_container = QWidget()
        container_layout = QVBoxLayout(self.question_container)
        container_layout.setContentsMargins(0, 0, 0, 0)
        container_layout.setSpacing(10)

        question_card = QFrame()
        question_card.setObjectName('QuestionCard')
        question_layout = QVBoxLayout(question_card)
        question_layout.setContentsMargins(20, 15, 20, 18)
        question_layout.setSpacing(8)

        question_header = QHBoxLayout()
        self.lbl_question_counter = QLabel()
        self.lbl_question_counter.setObjectName('Overline')
        question_header.addWidget(self.lbl_question_counter)
        question_header.addStretch()
        self.lbl_status = QLabel()
        self.lbl_status.hide()
        question_header.addWidget(self.lbl_status)
        question_layout.addLayout(question_header)

        self.lbl_question_text = QLabel()
        self.lbl_question_text.setObjectName('QuestionText')
        self.lbl_question_text.setWordWrap(True)
        self.lbl_question_text.setTextFormat(Qt.TextFormat.PlainText)
        question_layout.addWidget(self.lbl_question_text)
        container_layout.addWidget(question_card)

        self.options_layout = QVBoxLayout()
        self.options_layout.setContentsMargins(2, 2, 2, 2)
        self.options_layout.setSpacing(8)
        container_layout.addLayout(self.options_layout)

        self.lbl_correct_info = QLabel("")
        self.lbl_correct_info.setWordWrap(True)
        self.lbl_correct_info.setTextFormat(Qt.TextFormat.RichText)
        self.lbl_correct_info.setStyleSheet(
            "background-color: #FFF7ED; border: 1px solid #FED7AA;"
            "border-radius: 10px; padding: 11px 13px;"
            "color: #7C2D12; font-size: 11.5px;"
        )
        self.lbl_correct_info.hide()
        container_layout.addWidget(self.lbl_correct_info)

        self.lbl_reference = QLabel("")
        self.lbl_reference.setWordWrap(True)
        self.lbl_reference.setTextFormat(Qt.TextFormat.RichText)
        self.lbl_reference.setStyleSheet(
            "background-color: #FFFBEB; border: 1px solid #FDE68A;"
            "border-radius: 10px; padding: 11px 13px;"
            "color: #57534E; font-size: 11px;"
        )
        self.lbl_reference.hide()
        container_layout.addWidget(self.lbl_reference)

        scroll_layout.addWidget(self.question_container)
        scroll_layout.addStretch()
        self.scroll_area.setWidget(scroll_content)
        layout.addWidget(self.scroll_area, 1)

        layout.addWidget(self._build_controls())
        return layout

    def _build_controls(self):
        card = QFrame()
        card.setObjectName('ControlsCard')
        layout = QVBoxLayout(card)
        layout.setContentsMargins(14, 9, 14, 11)
        layout.setSpacing(7)

        progress_row = QHBoxLayout()
        progress_row.setSpacing(10)
        self.progress_bar = QProgressBar()
        self.progress_bar.setRange(0, max(1, len(self.questions)))
        self.progress_bar.setValue(0)
        self.progress_bar.setTextVisible(False)
        self.progress_bar.setFixedHeight(7)
        progress_row.addWidget(self.progress_bar, 1)

        self.lbl_progress_text = QLabel("Выбрано 0 из 0")
        self.lbl_progress_text.setObjectName('SectionHint')
        self.lbl_progress_text.setAlignment(
            Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter
        )
        progress_row.addWidget(self.lbl_progress_text)
        layout.addLayout(progress_row)

        controls = QHBoxLayout()
        controls.setSpacing(8)

        self.btn_prev = QPushButton()
        self.btn_prev.setObjectName('IconButton')
        self.btn_prev.setFixedSize(50, 44)
        self.btn_prev.setIcon(
            chevron_left_icon(COLORS['muted'], 22)
        )
        self.btn_prev.setIconSize(QSize(22, 22))
        self.btn_prev.setToolTip("Предыдущий вопрос")
        self.btn_prev.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_prev.clicked.connect(
            lambda: self.question_list.setCurrentRow(
                max(0, self.current_q_index - 1)
            )
        )
        controls.addWidget(self.btn_prev)

        self.btn_next = QPushButton()
        self.btn_next.setObjectName('IconButton')
        self.btn_next.setFixedSize(50, 44)
        self.btn_next.setIcon(
            chevron_right_icon(COLORS['muted'], 22)
        )
        self.btn_next.setIconSize(QSize(22, 22))
        self.btn_next.setToolTip("Следующий вопрос")
        self.btn_next.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_next.clicked.connect(
            lambda: self.question_list.setCurrentRow(
                min(len(self.questions) - 1, self.current_q_index + 1)
            )
        )
        controls.addWidget(self.btn_next)
        controls.addStretch()

        self.btn_confirm = QPushButton("Подтвердить ответ")
        self.btn_confirm.setObjectName('PrimaryButton')
        self.btn_confirm.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_confirm.setMinimumWidth(200)
        self.btn_confirm.setFixedHeight(44)
        self.btn_confirm.clicked.connect(self.confirm_answer)
        controls.addWidget(self.btn_confirm)
        controls.addStretch()

        self.btn_clear = QPushButton("Очистить выбор")
        self.btn_clear.setObjectName('GhostButton')
        self.btn_clear.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_clear.setMinimumWidth(140)
        self.btn_clear.setFixedHeight(44)
        self.btn_clear.clicked.connect(self.clear_selection)
        controls.addWidget(self.btn_clear)

        self.btn_close = QPushButton("Закрыть")
        self.btn_close.setObjectName('SecondaryButton')
        self.btn_close.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_close.setMinimumWidth(130)
        self.btn_close.setFixedHeight(44)
        self.btn_close.clicked.connect(self.reject)
        self.btn_close.hide()
        controls.addWidget(self.btn_close)

        if self.is_readonly:
            self.btn_confirm.hide()
            self.btn_clear.hide()
            self.btn_close.show()
            self.btn_prev.setVisible(len(self.questions) > 1)
            self.btn_next.setVisible(len(self.questions) > 1)

        layout.addLayout(controls)
        return card

    # ------------------------------------------------------------------
    # Отображение вопроса
    # ------------------------------------------------------------------
    def load_question(self, index):
        if index < 0 or index >= len(self.questions):
            return

        self.current_q_index = index
        question = self.questions[index]
        q_id = question['id']
        self.lbl_question_counter.setText(
            f"ВОПРОС {index + 1} ИЗ {len(self.questions)}"
        )
        self.lbl_question_text.setText(question['text'])
        self.scroll_area.verticalScrollBar().setValue(0)

        answer = self.answers.get(q_id, {})
        is_confirmed = bool(answer.get('confirmed', False))
        selected_list = answer.get('selected', [])
        if not isinstance(selected_list, list):
            selected_list = []
        if selected_list == [-1]:
            selected_list = []

        score, status = self._score_and_status(answer)
        self._update_status_pill(score, status, is_confirmed)

        if self.is_readonly or is_confirmed:
            self._show_answer_info(question, answer, score, status)
        else:
            self.lbl_correct_info.hide()
            self.lbl_reference.hide()

        for widget in self.option_widgets:
            widget.hide()

        letters = OptionWidget.LETTERS
        for i, option_text in enumerate(question['options']):
            if i < len(self.option_widgets):
                widget = self.option_widgets[i]
            else:
                widget = OptionWidget(
                    on_toggle_callback=self._on_option_toggled,
                    letter=letters[i] if i < len(letters) else str(i + 1)
                )
                self.options_layout.addWidget(widget)
                self.option_widgets.append(widget)

            widget.set_letter(letters[i] if i < len(letters) else str(i + 1))
            widget.setText(option_text)
            widget.show()

            if self.is_readonly or is_confirmed:
                is_correct = i in question['correct_indices']
                is_selected = i in selected_list
                widget.set_state(
                    selected=is_selected,
                    correct=is_correct,
                    wrong=is_selected and not is_correct,
                    enabled=False
                )
            else:
                widget.set_state(
                    selected=i in selected_list,
                    enabled=True
                )

        self.active_option_count = len(question['options'])
        self.update_selection_limit()
        self.btn_confirm.setEnabled(
            not self.is_readonly and not is_confirmed
        )
        self.btn_clear.setEnabled(
            not self.is_readonly and not is_confirmed
        )
        self._update_progress()

        if self.isVisible():
            fade_in(self.question_container, duration=190, start=0.35)

    def _score_and_status(self, answer):
        if not answer:
            return 0.0, 'unanswered'

        selected = answer.get('selected')
        raw_status = str(answer.get('status', ''))
        if raw_status == 'unanswered' or selected in (None, '', -1, []):
            return 0.0, 'unanswered'

        score = DataManager._score_of(answer)
        if score >= 1.0:
            return score, 'correct'
        if score > 0:
            return score, 'partial'
        return score, 'incorrect'

    def _update_status_pill(self, score, status, is_confirmed):
        if not (self.is_readonly or is_confirmed):
            self.lbl_status.hide()
            return

        if status == 'unanswered':
            text = 'Без ответа'
            soft, strong = COLORS['amber_soft'], COLORS['amber_dark']
        elif status == 'correct':
            text = 'Верно'
            soft, strong = COLORS['green_soft'], COLORS['green_dark']
        elif status == 'partial':
            text = f"Частично · {score:.2f}"
            soft, strong = COLORS['amber_soft'], COLORS['amber_dark']
        else:
            text = 'Ошибка'
            soft, strong = COLORS['red_soft'], COLORS['red_dark']

        self.lbl_status.setText(text)
        self.lbl_status.setStyleSheet(
            f"background-color: {soft}; color: {strong};"
            "border-radius: 10px; padding: 4px 10px;"
            "font-size: 10.5px; font-weight: 700;"
        )
        self.lbl_status.show()

    def _show_answer_info(self, question, answer, score, status):
        correct_texts = [
            question['options'][i]
            for i in question['correct_indices']
            if 0 <= i < len(question['options'])
        ]
        correct_html = html.escape('; '.join(correct_texts))

        if status == 'unanswered':
            self.lbl_correct_info.setText(
                "Ответ не был дан.<br>"
                f"<span style='color:{COLORS['red_dark']}; font-weight:600;'>"
                f"Правильные ответы:</span> {correct_html}"
            )
            self.lbl_correct_info.show()
        elif score < 1.0:
            self.lbl_correct_info.setText(
                f"Ваш результат: {score:.2f} из 1.00.<br>"
                f"<span style='color:{COLORS['red_dark']}; font-weight:600;'>"
                f"Правильные ответы:</span> {correct_html}"
            )
            self.lbl_correct_info.show()
        else:
            self.lbl_correct_info.hide()

        reference = (question.get('reference') or '').strip()
        if reference:
            safe_reference = html.escape(reference).replace('\n', '<br>')
            self.lbl_reference.setText(
                f"<b>Источник / Обоснование:</b><br>{safe_reference}"
            )
            self.lbl_reference.show()
        else:
            self.lbl_reference.hide()

    def _show_readonly_info(self, question):
        answer = self.answers.get(question['id'], {})
        score, status = self._score_and_status(answer)
        self._show_answer_info(question, answer, score, status)

    def _readonly_item_color(self, q_id):
        answer = self.answers.get(q_id, {})
        score, status = self._score_and_status(answer)
        if status == 'unanswered':
            return QColor(COLORS['amber'])
        return self._color_for_score(score)

    @staticmethod
    def _color_for_score(score):
        if score >= 1.0:
            return QColor(COLORS['green'])
        if score > 0:
            return QColor(COLORS['amber'])
        return QColor(COLORS['red'])

    @staticmethod
    def _symbol_for_color(color):
        if color == QColor(COLORS['green']):
            return '✓'
        if color == QColor(COLORS['red']):
            return '✕'
        return '!'

    @staticmethod
    def _apply_item_color(item, color):
        item.setForeground(color)

    def _mark_item(self, index, color, symbol):
        item = self.question_list.item(index)
        if item:
            item.setForeground(color)
            item.setText(f"{symbol}  Вопрос {index + 1}")

    # ------------------------------------------------------------------
    # Выбор и подтверждение ответов
    # ------------------------------------------------------------------
    def _selected_indices(self):
        return [
            i for i, widget in enumerate(
                self.option_widgets[:self.active_option_count]
            )
            if widget.isChecked()
        ]

    def _on_option_toggled(self):
        self.update_selection_limit()
        self.save_current_selection()

    def update_selection_limit(self):
        if self.is_readonly or not self.questions:
            return

        question = self.questions[self.current_q_index]
        q_id = question['id']
        is_confirmed = bool(self.answers.get(q_id, {}).get('confirmed', False))
        max_allowed = max(1, len(question['correct_indices']))
        active_widgets = self.option_widgets[:self.active_option_count]
        checked_count = sum(1 for widget in active_widgets if widget.isChecked())

        for widget in active_widgets:
            if is_confirmed:
                widget.setEnabled(False)
            elif widget.isChecked():
                widget.setEnabled(True)
            else:
                widget.setEnabled(checked_count < max_allowed)

    def save_current_selection(self):
        """Запоминает выбранные варианты, даже если ответ ещё не подтверждён."""
        if self.is_readonly or not self.questions:
            return

        question = self.questions[self.current_q_index]
        q_id = question['id']
        existing = self.answers.get(q_id)
        if existing and existing.get('confirmed', False):
            return

        selected = self._selected_indices()
        if selected:
            self.answers[q_id] = {
                'selected': selected,
                'score': 0.0,
                'status': 'unconfirmed',
                'confirmed': False
            }
        elif q_id in self.answers:
            del self.answers[q_id]

        self._update_progress()

    @staticmethod
    def _calculate_score(question, selected):
        correct_indices = set(question.get('correct_indices', []))
        if not correct_indices or not selected:
            return 0.0

        points_per_one = 1.0 / len(correct_indices)
        correct_selected = sum(1 for index in selected if index in correct_indices)
        score = round(correct_selected * points_per_one, 2)
        return 1.0 if score > 0.98 else score

    def confirm_answer(self):
        selected = self._selected_indices()
        if not selected:
            QMessageBox.information(
                self, "Подсказка", "Сначала выберите хотя бы один вариант ответа."
            )
            return

        question = self.questions[self.current_q_index]
        score = self._calculate_score(question, selected)
        self.answers[question['id']] = {
            'selected': selected,
            'score': score,
            'status': 'correct' if score >= 1.0 else 'incorrect',
            'confirmed': True
        }

        color = self._color_for_score(score)
        symbol = '✓' if score >= 1.0 else ('!' if score > 0 else '✕')
        self._mark_item(self.current_q_index, color, symbol)
        self._update_progress()

        next_index = self.current_q_index + 1
        if next_index < len(self.questions):
            self.question_list.setCurrentRow(next_index)
        else:
            self.load_question(self.current_q_index)

    def clear_selection(self):
        if self.is_readonly:
            return

        question = self.questions[self.current_q_index]
        if self.answers.get(question['id'], {}).get('confirmed', False):
            return

        for widget in self.option_widgets[:self.active_option_count]:
            widget.setChecked(False)

        self.update_selection_limit()
        self.save_current_selection()

    # ------------------------------------------------------------------
    # Прогресс и таймер
    # ------------------------------------------------------------------
    def _update_progress(self):
        if not self.questions:
            return
        answered = sum(
            1 for question in self.questions
            if self._has_selection(self.answers.get(question['id']))
        )
        total = len(self.questions)
        self.lbl_answered.setText(f"{answered}/{total}")
        self.lbl_progress_text.setText(f"Выбрано {answered} из {total}")
        self.progress_bar.setRange(0, max(1, total))

        target = answered
        if self.isVisible():
            if self._progress_animation is None:
                self._progress_animation = QPropertyAnimation(
                    self.progress_bar, b'value', self
                )
                self._progress_animation.setDuration(300)
                self._progress_animation.setEasingCurve(
                    QEasingCurve.Type.OutCubic
                )
            self._progress_animation.stop()
            self._progress_animation.setStartValue(
                self.progress_bar.value()
            )
            self._progress_animation.setEndValue(target)
            self._progress_animation.start()
        else:
            self.progress_bar.setValue(target)

    def _update_timer(self):
        if not self.start_time:
            return
        elapsed = int((datetime.now() - self.start_time).total_seconds())
        self.timer_label.setText(self._format_duration(elapsed))

    @staticmethod
    def _format_duration(seconds):
        hours, remainder = divmod(max(0, int(seconds)), 3600)
        minutes, secs = divmod(remainder, 60)
        if hours:
            return f"{hours:02d}:{minutes:02d}:{secs:02d}"
        return f"{minutes:02d}:{secs:02d}"

    def _stop_timer(self):
        if self._timer.isActive():
            self._timer.stop()

    # ------------------------------------------------------------------
    # Завершение тестирования
    # ------------------------------------------------------------------
    @staticmethod
    def _has_selection(answer):
        if not answer:
            return False
        selected = answer.get('selected')
        return selected not in (None, '', -1, [])

    def finish_testing(self):
        if not self.questions:
            return

        self.save_current_selection()

        unanswered_indices = [
            i for i, question in enumerate(self.questions)
            if not self._has_selection(self.answers.get(question['id']))
        ]

        if unanswered_indices:
            numbers = ', '.join(str(i + 1) for i in unanswered_indices)
            message = (
                f"Вы не выбрали вариант ответа на вопросы: {numbers}.\n\n"
                "Завершить тестирование? Неотвеченные вопросы будут "
                "засчитаны как 0 баллов."
            )
            reply = QMessageBox.warning(
                self, "Предупреждение", message,
                QMessageBox.StandardButton.Ok | QMessageBox.StandardButton.Cancel
            )
            if reply != QMessageBox.StandardButton.Ok:
                return
        else:
            reply = QMessageBox.question(
                self, "Завершение",
                "Вы дали ответы на все вопросы, хотите завершить тестирование?",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
            )
            if reply != QMessageBox.StandardButton.Yes:
                return

        final_details = {}
        total_score = 0.0
        correct_count = 0

        for i, question in enumerate(self.questions):
            q_id = question['id']
            answer = self.answers.get(q_id)

            if not self._has_selection(answer):
                final_details[q_id] = {
                    'selected': [],
                    'score': 0.0,
                    'status': 'unanswered',
                    'confirmed': True
                }
                self._mark_item(
                    i, QColor(COLORS['amber']), '!'
                )
                continue

            if not answer.get('confirmed', False):
                score = self._calculate_score(
                    question, answer.get('selected', [])
                )
                answer = {
                    'selected': answer.get('selected', []),
                    'score': score,
                    'status': 'correct' if score >= 1.0 else 'incorrect',
                    'confirmed': True
                }

            final_details[q_id] = answer
            total_score += answer.get('score', 0.0)
            if answer.get('score', 0.0) >= 1.0:
                correct_count += 1

            color = self._color_for_score(answer.get('score', 0.0))
            symbol = (
                '✓' if answer.get('score', 0.0) >= 1.0
                else ('!' if answer.get('score', 0.0) > 0 else '✕')
            )
            self._mark_item(i, color, symbol)

        duration = "00:00"
        if self.start_time:
            elapsed = datetime.now() - self.start_time
            duration = self._format_duration(int(elapsed.total_seconds()))

        passed = total_score >= self.pass_threshold
        self._stop_timer()

        try:
            DataManager.save_test_result(passed, final_details, duration)
        except OSError as error:
            QMessageBox.critical(
                self, "Ошибка сохранения",
                "Не удалось сохранить результат тестирования.\n"
                "Закройте файлы results.csv и statistic.csv, если они "
                f"открыты в другой программе.\n\n{error}"
            )
            return

        self.accept()

        parent = self.parent() or self
        percent = (
            total_score / len(self.questions) * 100 if self.questions else 0
        )
        status_line = (
            'Тестирование пройдено!'
            if passed else 'Тестирование не пройдено!'
        )
        QMessageBox.information(
            parent, "Результат",
            f"{status_line}\n\n"
            f"Баллы: {round(total_score, 2)} из {len(self.questions)}\n"
            f"Процент: {percent:.0f}%\n"
            f"Порог: {self.pass_threshold} из {len(self.questions)}\n"
            f"Верных ответов: {correct_count}\n"
            f"Время: {duration}"
        )

    def reject(self):
        if self.is_readonly:
            super().reject()
            return

        reply = QMessageBox.question(
            self, "Выход",
            "Прервать тестирование? Результат не будет сохранён.",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
        )
        if reply == QMessageBox.StandardButton.Yes:
            self._stop_timer()
            super().reject()

    def closeEvent(self, event):
        # Не останавливаем таймер здесь: QDialog при закрытии вызывает
        # reject(), и пользователь может отменить выход. Таймер остановится
        # только после подтверждения.
        super().closeEvent(event)

    # ------------------------------------------------------------------
    # Анимация появления
    # ------------------------------------------------------------------
    def showEvent(self, event):
        super().showEvent(event)
        if not self._fade_done:
            self._fade_done = True
            fade_in(self.content, duration=300, start=0.0)
