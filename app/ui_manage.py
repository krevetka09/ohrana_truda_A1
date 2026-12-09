"""Окно управления данными: импорт вопросов, экспорт и очистка."""

import os
import shutil
from datetime import datetime

from PyQt6.QtCore import QSize, Qt, QTimer, pyqtSignal
from PyQt6.QtWidgets import (
    QDialog, QFileDialog, QFrame, QHBoxLayout, QLabel, QMessageBox,
    QPushButton, QScrollArea, QSpinBox, QVBoxLayout, QWidget
)

from . import config
from .data_manager import DataManager
from .icons import gear_icon, make_icon, minus_icon, plus_icon
from .styles import COLORS, add_shadow, apply_theme, fade_in, plural_ru


def _questions_text(count):
    return (
        f"{count} "
        f"{plural_ru(count, ('вопрос', 'вопроса', 'вопросов'))}"
    )


def _tests_text(count):
    return f"{count} {plural_ru(count, ('тест', 'теста', 'тестов'))}"


def _answers_text(count):
    return f"{count} {plural_ru(count, ('ответ', 'ответа', 'ответов'))}"


class ManageCard(QFrame):
    """Карточка одного действия в окне управления."""

    def __init__(self, badge, title, description, action_text, action_style,
                 accent, soft, parent=None):
        super().__init__(parent)
        self.setObjectName('Card')
        add_shadow(self, blur=18, y_offset=4, alpha=16)

        layout = QHBoxLayout(self)
        layout.setContentsMargins(18, 15, 18, 15)
        layout.setSpacing(14)

        icon = QLabel()
        icon.setFixedSize(48, 48)
        icon.setAlignment(Qt.AlignmentFlag.AlignCenter)
        if isinstance(badge, str):
            icon.setText(badge)
            icon.setStyleSheet(
                f"background-color: {soft}; color: {accent};"
                "border-radius: 14px; font-size: 11px; font-weight: 700;"
            )
        else:
            icon.setPixmap(badge.pixmap(24, 24))
            icon.setStyleSheet(
                f"background-color: {soft}; border-radius: 14px;"
            )
        layout.addWidget(icon, 0, Qt.AlignmentFlag.AlignTop)

        body = QVBoxLayout()
        body.setSpacing(4)
        heading = QLabel(title)
        heading.setStyleSheet(
            "font-size: 13px; font-weight: 700; color: #0F172A;"
        )
        self.description_label = QLabel(description)
        self.description_label.setWordWrap(True)
        self.description_label.setStyleSheet(
            "font-size: 11px; color: #64748B;"
        )
        body.addWidget(heading)
        body.addWidget(self.description_label)
        body.addStretch()
        layout.addLayout(body, 1)

        self.button = QPushButton(action_text)
        self.button.setObjectName(action_style)
        self.button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.button.setMinimumHeight(42)
        layout.addWidget(
            self.button, 0, Qt.AlignmentFlag.AlignVCenter
        )


class SettingStepper(QWidget):
    """Поле числа с крупными кнопками «−» и «+»."""

    def __init__(self, title, tooltip='', parent=None):
        super().__init__(parent)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(6)

        label = QLabel(title)
        label.setObjectName('StepperLabel')
        layout.addWidget(label)

        frame = QFrame()
        frame.setObjectName('Stepper')
        row = QHBoxLayout(frame)
        row.setContentsMargins(4, 4, 4, 4)
        row.setSpacing(2)

        self.minus_button = QPushButton()
        self.minus_button.setObjectName('StepperButton')
        self.minus_button.setFixedSize(38, 40)
        self.minus_button.setIcon(minus_icon('#475569', 20))
        self.minus_button.setIconSize(QSize(20, 20))
        self.minus_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.minus_button.setAutoRepeat(True)
        self.minus_button.setAutoRepeatDelay(350)
        self.minus_button.setAutoRepeatInterval(90)
        self.minus_button.setToolTip("Уменьшить")
        row.addWidget(self.minus_button)

        self.spin = QSpinBox()
        self.spin.setObjectName('StepperInput')
        self.spin.setButtonSymbols(QSpinBox.ButtonSymbols.NoButtons)
        self.spin.setKeyboardTracking(False)
        self.spin.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.spin.setMinimumHeight(40)
        self.spin.setMinimumWidth(76)
        self.spin.setToolTip(tooltip)
        row.addWidget(self.spin, 1)

        self.plus_button = QPushButton()
        self.plus_button.setObjectName('StepperButton')
        self.plus_button.setFixedSize(38, 40)
        self.plus_button.setIcon(plus_icon('#475569', 20))
        self.plus_button.setIconSize(QSize(20, 20))
        self.plus_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.plus_button.setAutoRepeat(True)
        self.plus_button.setAutoRepeatDelay(350)
        self.plus_button.setAutoRepeatInterval(90)
        self.plus_button.setToolTip("Увеличить")
        row.addWidget(self.plus_button)

        layout.addWidget(frame)

        self.minus_button.clicked.connect(self.spin.stepDown)
        self.plus_button.clicked.connect(self.spin.stepUp)
        self.spin.valueChanged.connect(self.sync_buttons)
        self.sync_buttons()

    def sync_buttons(self, _value=None):
        """Кнопки «−» и «+» активны только в пределах диапазона."""
        self.minus_button.setEnabled(
            self.spin.value() > self.spin.minimum()
        )
        self.plus_button.setEnabled(
            self.spin.value() < self.spin.maximum()
        )


class ManageDialog(QDialog):
    """Отдельное меню управления базой вопросов и прогрессом."""

    questions_changed = pyqtSignal()
    settings_changed = pyqtSignal()
    data_dir_changed = pyqtSignal()
    progress_cleared = pyqtSignal()
    progress_exported = pyqtSignal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        apply_theme()
        self.setWindowTitle("Управление · Охрана труда")
        self.setModal(True)
        self.setMinimumWidth(760)
        self.setMaximumWidth(820)
        self._fade_done = False
        self._build_ui()
        screen = self.screen()
        if screen is not None:
            available = screen.availableGeometry()
            max_height = max(500, available.height() - 50)
            self.setMaximumHeight(max_height)
            self.resize(
                800,
                min(920, max(560, available.height() - 80)),
            )
        self.refresh_state(reset_settings=True)

    # ------------------------------------------------------------------
    # Интерфейс
    # ------------------------------------------------------------------
    def _build_ui(self):
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)

        self._scroll = QScrollArea()
        self._scroll.setWidgetResizable(True)
        self._scroll.setFrameShape(QFrame.Shape.NoFrame)
        self._scroll.setHorizontalScrollBarPolicy(
            Qt.ScrollBarPolicy.ScrollBarAlwaysOff
        )
        self._scroll.viewport().setStyleSheet(
            f"background-color: {COLORS['bg']};"
        )
        outer.addWidget(self._scroll, 1)

        self._content = QWidget()
        self._scroll.setWidget(self._content)
        layout = QVBoxLayout(self._content)
        layout.setContentsMargins(26, 22, 26, 10)
        layout.setSpacing(13)

        overline = QLabel("УПРАВЛЕНИЕ")
        overline.setObjectName('Overline')
        layout.addWidget(overline)

        title = QLabel("Данные и прогресс")
        title.setObjectName('PageTitle')
        layout.addWidget(title)

        subtitle = QLabel(
            "Настройте параметры теста, загрузите новую базу вопросов, "
            "сохраните историю в отдельный файл или начните статистику заново."
        )
        subtitle.setWordWrap(True)
        subtitle.setObjectName('PageSubtitle')
        layout.addWidget(subtitle)

        layout.addSpacing(2)
        layout.addWidget(self._build_summary())
        layout.addSpacing(2)
        layout.addWidget(self._build_data_dir_card())

        self.import_card = ManageCard(
            make_icon('database', COLORS['primary'], 24), "База вопросов",
            "Формат: вопросы и варианты ответов через «;», правильные "
            "варианты начинаются с «_». Перед заменой текущая база "
            "сохраняется в резервную копию.",
            "Импортировать из CSV…", 'SecondaryButton',
            COLORS['primary'], COLORS['primary_soft']
        )
        self.import_card.button.clicked.connect(self.import_questions)
        layout.addWidget(self.import_card)

        layout.addWidget(self._build_settings_card())

        self.export_card = ManageCard(
            make_icon('archive', COLORS['green'], 24), "Экспорт прогресса",
            "История тестов и статистика сохраняются в один ZIP-архив. "
            "Архив можно хранить как резервную копию или перенести "
            "на другой компьютер.",
            "Сохранить прогресс…", 'SecondaryButton',
            COLORS['green'], COLORS['green_soft']
        )
        self.export_card.button.clicked.connect(self.export_progress)
        layout.addWidget(self.export_card)

        self.clear_card = ManageCard(
            make_icon('warning', COLORS['red'], 24), "Очистка данных",
            "Удаляет всю историю прохождений и статистику. "
            "Действие необратимо — при необходимости сначала сохраните "
            "прогресс в ZIP-архив.",
            "Очистить историю…", 'DangerButton',
            COLORS['red'], COLORS['red_soft']
        )
        self.clear_card.button.clicked.connect(self.clear_progress)
        layout.addWidget(self.clear_card)

        layout.addStretch()

        footer_widget = QWidget()
        footer_outer = QVBoxLayout(footer_widget)
        footer_outer.setContentsMargins(26, 8, 26, 20)
        footer_outer.setSpacing(0)

        footer = QHBoxLayout()
        footer.setSpacing(10)
        note = QLabel("Данные хранятся отдельно от программы")
        note.setStyleSheet(
            f"font-size: 10.5px; color: {COLORS['subtle']};"
        )
        footer.addWidget(note)
        footer.addStretch()

        self.btn_close = QPushButton("Закрыть")
        self.btn_close.setObjectName('GhostButton')
        self.btn_close.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_close.setFixedHeight(42)
        self.btn_close.setMinimumWidth(112)
        self.btn_close.clicked.connect(self.accept)
        footer.addWidget(self.btn_close)
        footer_outer.addLayout(footer)
        outer.addWidget(footer_widget)

    def _build_summary(self):
        card = QFrame()
        card.setObjectName('Card')
        add_shadow(card, blur=18, y_offset=4, alpha=16)

        layout = QHBoxLayout(card)
        layout.setContentsMargins(18, 12, 18, 12)
        layout.setSpacing(18)

        base_block = QVBoxLayout()
        base_block.setSpacing(1)
        base_title = QLabel("Текущая база")
        base_title.setStyleSheet(
            f"font-size: 10.5px; color: {COLORS['subtle']};"
        )
        self.lbl_db_value = QLabel("—")
        self.lbl_db_value.setStyleSheet(
            "font-size: 16.5px; font-weight: 700; color: #0F172A;"
        )
        base_block.addWidget(base_title)
        base_block.addWidget(self.lbl_db_value)
        layout.addLayout(base_block, 1)

        divider = QFrame()
        divider.setFixedWidth(1)
        divider.setStyleSheet(
            f"background-color: {COLORS['border']}; border: none;"
        )
        layout.addWidget(divider)

        history_block = QVBoxLayout()
        history_block.setSpacing(1)
        history_title = QLabel("История")
        history_title.setStyleSheet(
            f"font-size: 10.5px; color: {COLORS['subtle']};"
        )
        self.lbl_history_value = QLabel("—")
        self.lbl_history_value.setStyleSheet(
            "font-size: 16.5px; font-weight: 700; color: #0F172A;"
        )
        history_block.addWidget(history_title)
        history_block.addWidget(self.lbl_history_value)
        layout.addLayout(history_block, 1)

        return card

    def _build_data_dir_card(self):
        card = QFrame()
        card.setObjectName('Card')
        add_shadow(card, blur=18, y_offset=4, alpha=16)

        layout = QHBoxLayout(card)
        layout.setContentsMargins(18, 13, 18, 13)
        layout.setSpacing(14)

        icon = QLabel()
        icon.setFixedSize(48, 48)
        icon.setAlignment(Qt.AlignmentFlag.AlignCenter)
        icon.setStyleSheet(
            f"background-color: {COLORS['primary_soft']};"
            "border-radius: 14px;"
        )
        icon.setPixmap(
            make_icon('folder', COLORS['primary'], 24).pixmap(24, 24)
        )
        layout.addWidget(icon, 0, Qt.AlignmentFlag.AlignTop)

        body = QVBoxLayout()
        body.setSpacing(3)
        heading = QLabel("Папка данных")
        heading.setStyleSheet(
            "font-size: 13px; font-weight: 700; color: #0F172A;"
        )
        self.lbl_data_dir = QLabel("—")
        self.lbl_data_dir.setWordWrap(True)
        self.lbl_data_dir.setTextInteractionFlags(
            Qt.TextInteractionFlag.TextSelectableByMouse
        )
        self.lbl_data_dir.setStyleSheet(
            "font-size: 11px; color: #475569; font-weight: 600;"
        )
        hint = QLabel(
            "Здесь хранятся база вопросов, результаты, статистика "
            "и настройки."
        )
        hint.setWordWrap(True)
        hint.setStyleSheet(
            f"font-size: 10.5px; color: {COLORS['subtle']};"
        )
        body.addWidget(heading)
        body.addWidget(self.lbl_data_dir)
        body.addWidget(hint)
        layout.addLayout(body, 1)

        buttons = QHBoxLayout()
        buttons.setSpacing(8)

        self.btn_choose_dir = QPushButton("Выбрать папку…")
        self.btn_choose_dir.setObjectName('SecondaryButton')
        self.btn_choose_dir.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_choose_dir.setFixedHeight(38)
        self.btn_choose_dir.clicked.connect(self.choose_data_dir)
        buttons.addWidget(self.btn_choose_dir)

        self.btn_default_dir = QPushButton("По умолчанию")
        self.btn_default_dir.setObjectName('GhostButton')
        self.btn_default_dir.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_default_dir.setFixedHeight(38)
        self.btn_default_dir.setToolTip(
            "Вернуть папку «Документы\\Тестирование»"
        )
        self.btn_default_dir.clicked.connect(self.use_default_data_dir)
        buttons.addWidget(self.btn_default_dir)

        layout.addLayout(buttons)
        return card

    def _build_settings_card(self):
        card = QFrame()
        card.setObjectName('Card')
        add_shadow(card, blur=18, y_offset=4, alpha=16)

        layout = QVBoxLayout(card)
        layout.setContentsMargins(18, 16, 18, 16)
        layout.setSpacing(13)

        top = QHBoxLayout()
        top.setSpacing(14)

        icon = QLabel()
        icon.setFixedSize(48, 48)
        icon.setAlignment(Qt.AlignmentFlag.AlignCenter)
        icon.setStyleSheet(
            f"background-color: {COLORS['indigo_soft']};"
            "border-radius: 14px;"
        )
        icon.setPixmap(
            gear_icon(COLORS['indigo'], 24).pixmap(24, 24)
        )
        top.addWidget(icon, 0, Qt.AlignmentFlag.AlignTop)

        body = QVBoxLayout()
        body.setSpacing(4)
        heading = QLabel("Параметры теста")
        heading.setStyleSheet(
            "font-size: 13px; font-weight: 700; color: #0F172A;"
        )
        description = QLabel(
            "Сколько вопросов задавать за один тест и сколько правильных "
            "ответов нужно для успешной сдачи."
        )
        description.setWordWrap(True)
        description.setStyleSheet("font-size: 11px; color: #64748B;")
        body.addWidget(heading)
        body.addWidget(description)

        preview_row = QHBoxLayout()
        preview_row.setSpacing(9)
        self.lbl_settings_preview = QLabel()
        self.lbl_settings_preview.setStyleSheet(
            "font-size: 11.5px; color: #475569; font-weight: 600;"
        )
        preview_row.addWidget(self.lbl_settings_preview)
        self.lbl_settings_status = QLabel("")
        self.lbl_settings_status.setStyleSheet(
            f"font-size: 11px; color: {COLORS['green_dark']};"
            "font-weight: 600;"
        )
        preview_row.addWidget(self.lbl_settings_status)
        preview_row.addStretch()
        body.addLayout(preview_row)
        top.addLayout(body, 1)
        layout.addLayout(top)

        controls = QHBoxLayout()
        controls.setSpacing(12)

        self.questions_stepper = SettingStepper(
            "Вопросов в тесте",
            "Количество вопросов в одном тесте. "
            "Порог пересчитывается автоматически."
        )
        self.spin_questions = self.questions_stepper.spin
        self.spin_questions.setRange(1, 1)
        controls.addWidget(self.questions_stepper, 1)

        self.threshold_stepper = SettingStepper(
            "Порог прохождения",
            "Сколько баллов нужно для успешного прохождения"
        )
        self.spin_threshold = self.threshold_stepper.spin
        self.spin_threshold.setRange(1, 1)
        controls.addWidget(self.threshold_stepper, 1)

        self.btn_save_settings = QPushButton("Сохранить")
        self.btn_save_settings.setObjectName('PrimaryButton')
        self.btn_save_settings.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_save_settings.setFixedHeight(44)
        self.btn_save_settings.setMinimumWidth(138)
        controls.addWidget(
            self.btn_save_settings, 0, Qt.AlignmentFlag.AlignBottom
        )
        layout.addLayout(controls)

        self._settings_status_timer = QTimer(self)
        self._settings_status_timer.setSingleShot(True)
        self._settings_status_timer.timeout.connect(
            lambda: self.lbl_settings_status.setText("")
        )
        self._last_question_count = 1

        self.spin_questions.valueChanged.connect(
            self._on_settings_questions_changed
        )
        self.spin_threshold.valueChanged.connect(
            self._on_settings_threshold_changed
        )
        self.btn_save_settings.clicked.connect(self.save_test_settings)
        return card

    # ------------------------------------------------------------------
    # Состояние
    # ------------------------------------------------------------------
    def _current_answers(self, results, stats):
        if stats:
            try:
                return int(stats.get('total_answers', 0))
            except (TypeError, ValueError):
                pass
        return sum(len(result['details']) for result in results)

    def _data_file_names(self):
        return [
            config.QUESTIONS_FILENAME,
            os.path.splitext(config.QUESTIONS_FILENAME)[0]
            + config.QUESTIONS_NAME_SUFFIX,
            'results.csv',
            'statistic.csv',
            config.SETTINGS_FILENAME,
        ]

    def _folder_has_data(self, folder):
        return any(
            os.path.exists(os.path.join(folder, name))
            for name in self._data_file_names()
        )

    def _source_data_files(self):
        paths = [
            config.QUESTIONS_FILE,
            config.questions_name_path(),
            config.RESULTS_FILE,
            config.STATISTIC_FILE,
            config.settings_path(),
        ]
        return [
            path for path in paths
            if path and os.path.isfile(path)
        ]

    def _refresh_data_dir_view(self):
        current = os.path.normcase(os.path.abspath(config.DATA_DIR))
        default = os.path.normcase(
            os.path.abspath(config.default_data_dir())
        )
        self.lbl_data_dir.setText(config.DATA_DIR)
        self.lbl_data_dir.setToolTip(config.DATA_DIR)
        self.btn_default_dir.setEnabled(current != default)

    def refresh_state(self, reset_settings=False):
        self._refresh_data_dir_view()
        questions = DataManager.load_questions()
        results = DataManager.get_all_results()
        stats = DataManager.get_statistics()
        answers = self._current_answers(results, stats)

        self.lbl_db_value.setText(_questions_text(len(questions)))
        self.lbl_history_value.setText(
            f"{_tests_text(len(results))} · {_answers_text(answers)}"
        )

        if reset_settings:
            self._refresh_settings_controls(len(questions))
        else:
            self.spin_questions.setMaximum(max(1, len(questions)))

        has_data = bool(results) or answers > 0
        self.export_card.button.setEnabled(has_data)
        self.clear_card.button.setEnabled(has_data)

        if has_data:
            self.export_card.button.setToolTip(
                f"Будет сохранено: {_tests_text(len(results))}, "
                f"{_answers_text(answers)}"
            )
            self.clear_card.button.setToolTip(
                "Удалить историю и статистику без возможности отмены"
            )
        else:
            self.export_card.button.setToolTip("Пока нет данных для экспорта")
            self.clear_card.button.setToolTip("История уже пуста")

    # ------------------------------------------------------------------
    # Папка данных
    # ------------------------------------------------------------------
    def choose_data_dir(self):
        path = QFileDialog.getExistingDirectory(
            self, "Выберите папку для данных", config.DATA_DIR
        )
        if path:
            self.change_data_dir(path)

    def use_default_data_dir(self):
        self.change_data_dir(config.default_data_dir())

    def change_data_dir(self, path):
        """Переключает папку данных, сохраняя текущие файлы."""
        if not path:
            return False

        target = os.path.abspath(os.path.expanduser(path))
        current = os.path.abspath(config.DATA_DIR)
        if os.path.normcase(target) == os.path.normcase(current):
            self.refresh_state()
            return False

        try:
            os.makedirs(target, exist_ok=True)
        except OSError as error:
            self._show_error(
                "Не удалось выбрать папку",
                f"Не удалось создать папку:\n{target}\n\n{error}"
            )
            return False

        source_files = self._source_data_files()
        target_has_data = self._folder_has_data(target)

        if target_has_data:
            if not self._ask(
                "В папке уже есть данные",
                f"В выбранной папке уже есть файлы программы:\n{target}",
                "Будут использованы данные из этой папки. Текущие данные "
                "останутся в прежней папке и не будут изменены.",
                "Использовать эту папку",
                icon=QMessageBox.Icon.Warning,
            ):
                return False
        else:
            if not self._ask(
                "Сменить папку данных",
                f"Выбрана папка:\n{target}",
                "База вопросов, результаты, статистика и настройки будут "
                "скопированы в неё. В прежней папке файлы останутся как "
                "резервная копия.",
                "Скопировать и перейти",
            ):
                return False

            copied = []
            try:
                for source in source_files:
                    destination = os.path.join(
                        target, os.path.basename(source)
                    )
                    if os.path.exists(destination):
                        continue
                    shutil.copy2(source, destination)
                    copied.append(destination)
            except OSError as error:
                for destination in copied:
                    try:
                        os.remove(destination)
                    except OSError:
                        pass
                self._show_error(
                    "Не удалось скопировать данные",
                    f"Не удалось скопировать файлы в папку:\n{target}\n\n"
                    f"{error}"
                )
                return False

        try:
            config.set_data_dir(target, persist=True)
        except OSError as error:
            config.set_data_dir(current)
            self._show_error(
                "Не удалось сохранить выбор папки",
                f"Не удалось запомнить новую папку:\n{target}\n\n{error}"
            )
            return False

        try:
            DataManager.init_files()
        except OSError as error:
            config.set_data_dir(current)
            try:
                config.save_data_dir_location(current)
            except OSError:
                pass
            self._show_error(
                "Не удалось подготовить данные",
                f"Не удалось создать файлы в папке:\n{target}\n\n{error}"
            )
            return False

        config.load_settings()
        try:
            question_count = len(DataManager.load_questions())
        except (OSError, ValueError):
            question_count = 0
        if question_count:
            try:
                config.normalize_settings(question_count)
            except OSError:
                pass

        self.refresh_state(reset_settings=True)
        self.data_dir_changed.emit()
        return True

    # ------------------------------------------------------------------
    # Параметры теста
    # ------------------------------------------------------------------
    def _refresh_settings_controls(self, question_count=None):
        if question_count is None:
            question_count = len(DataManager.load_questions())
        max_questions = max(1, question_count)

        total = max(1, min(config.TOTAL_QUESTIONS, max_questions))
        threshold = max(1, min(config.PASS_THRESHOLD, total))

        self.spin_questions.blockSignals(True)
        self.spin_threshold.blockSignals(True)
        self.spin_questions.setMaximum(max_questions)
        self.spin_questions.setValue(total)
        self.spin_threshold.setMaximum(total)
        self.spin_threshold.setValue(threshold)
        self.spin_questions.blockSignals(False)
        self.spin_threshold.blockSignals(False)
        self.questions_stepper.sync_buttons()
        self.threshold_stepper.sync_buttons()

        self._last_question_count = total
        self.lbl_settings_status.setText("")
        self._update_settings_preview()

    def _update_settings_preview(self):
        total = self.spin_questions.value()
        threshold = self.spin_threshold.value()
        percent = threshold / total * 100 if total else 0
        self.lbl_settings_preview.setText(
            f"Порог: {threshold} из {total} · {percent:.0f}%"
        )

        changed = (
            total != config.TOTAL_QUESTIONS
            or threshold != config.PASS_THRESHOLD
        )
        self.btn_save_settings.setEnabled(changed)

    def _on_settings_questions_changed(self, value):
        old_value = max(1, self._last_question_count)
        ratio = self.spin_threshold.value() / old_value
        new_threshold = max(1, min(value, round(value * ratio)))

        self.spin_threshold.blockSignals(True)
        self.spin_threshold.setMaximum(value)
        self.spin_threshold.setValue(new_threshold)
        self.spin_threshold.blockSignals(False)
        self.threshold_stepper.sync_buttons()

        self._last_question_count = value
        self.lbl_settings_status.setText("")
        self._update_settings_preview()

    def _on_settings_threshold_changed(self, value):
        self.lbl_settings_status.setText("")
        self._update_settings_preview()

    def save_test_settings(self):
        total = self.spin_questions.value()
        threshold = self.spin_threshold.value()
        try:
            config.save_settings(total, threshold)
        except OSError as error:
            self._show_error(
                "Не удалось сохранить настройки", str(error)
            )
            return

        self._last_question_count = total
        self._update_settings_preview()
        self.lbl_settings_status.setText("✓ Сохранено")
        self._settings_status_timer.start(2500)
        self.settings_changed.emit()

    # ------------------------------------------------------------------
    # Импорт вопросов
    # ------------------------------------------------------------------
    def _choose_import_file(self):
        start_dir = config.DATA_DIR
        if config.QUESTIONS_FILE:
            start_dir = os.path.dirname(config.QUESTIONS_FILE) or start_dir

        path, _ = QFileDialog.getOpenFileName(
            self, "Выберите базу вопросов", start_dir,
            "CSV-файлы (*.csv);;Все файлы (*.*)"
        )
        return path

    def import_questions(self):
        source_path = self._choose_import_file()
        if not source_path:
            return

        try:
            questions = DataManager.parse_questions_file(source_path)
        except (OSError, ValueError) as error:
            self._show_error(
                "Не удалось прочитать файл",
                f"{error}\n\nФайл: {source_path}"
            )
            return

        if not questions:
            self._show_error(
                "Нет корректных вопросов",
                "В выбранном файле не найдено ни одного вопроса "
                "с вариантами ответов и правильным ответом.\n\n"
                "Проверьте, что варианты разделены символом «;», "
                "а правильные отмечены знаком «_» в начале."
            )
            return

        results = DataManager.get_all_results()
        informative = (
            "Текущая база вопросов будет заменена. "
            "Её копия сохранится в папке данных."
        )
        if results:
            informative += (
                f"\n\nВ истории уже есть {_tests_text(len(results))}. "
                "Их номера относятся к старой базе, поэтому после замены "
                "часть статистики может стать неточной. Рекомендуем сначала "
                "сохранить прогресс, а затем очистить историю."
            )

        if not self._ask(
            "Импорт вопросов",
            f"Найдено {_questions_text(len(questions))}. Заменить базу?",
            informative,
            "Заменить",
            icon=QMessageBox.Icon.Warning,
            destructive=True,
        ):
            return

        try:
            result = DataManager.import_questions(source_path)
        except (OSError, ValueError) as error:
            self._show_error(
                "Не удалось заменить базу",
                f"{error}\n\nФайл: {source_path}"
            )
            return

        adjusted = False
        try:
            adjusted = config.normalize_settings(result['count'])
        except OSError:
            adjusted = False

        self.refresh_state(reset_settings=True)
        self.questions_changed.emit()

        message = (
            f"База обновлена: {_questions_text(result['count'])}.\n\n"
            f"Файл: {result['path']}"
        )
        if adjusted:
            message += (
                "\n\nПараметры теста скорректированы под новую базу: "
                f"{config.PASS_THRESHOLD} из {config.TOTAL_QUESTIONS}."
            )
        if result.get('backup'):
            message += f"\n\nРезервная копия старой базы:\n{result['backup']}"
        self._show_info("База вопросов обновлена", message)

    # ------------------------------------------------------------------
    # Экспорт прогресса
    # ------------------------------------------------------------------
    def _choose_export_file(self):
        stamp = datetime.now().strftime('%Y-%m-%d_%H-%M')
        default_name = f"Прогресс_охрана_труда_{stamp}.zip"
        default_path = os.path.join(config.DATA_DIR, default_name)

        path, _ = QFileDialog.getSaveFileName(
            self, "Сохранить прогресс", default_path,
            "ZIP-архив (*.zip);;Все файлы (*.*)"
        )
        if path and not path.lower().endswith('.zip'):
            path += '.zip'
        return path

    def export_progress(self):
        file_path = self._choose_export_file()
        if not file_path:
            return

        try:
            DataManager.export_progress(file_path)
        except OSError as error:
            self._show_error(
                "Не удалось сохранить прогресс",
                f"{error}\n\nФайл: {file_path}"
            )
            return

        results = DataManager.get_all_results()
        stats = DataManager.get_statistics()
        answers = self._current_answers(results, stats)
        try:
            size_kb = os.path.getsize(file_path) / 1024
            size_text = (
                f"{size_kb:.1f} КБ" if size_kb < 1024
                else f"{size_kb / 1024:.1f} МБ"
            )
        except OSError:
            size_text = "—"

        self.progress_exported.emit(file_path)
        self._show_info(
            "Прогресс сохранён",
            f"История и статистика упакованы в архив.\n\n"
            f"Файл: {file_path}\n"
            f"Размер: {size_text}\n"
            f"Тестов: {len(results)} · Ответов: {answers}"
        )

    # ------------------------------------------------------------------
    # Очистка
    # ------------------------------------------------------------------
    def clear_progress(self):
        results = DataManager.get_all_results()
        stats = DataManager.get_statistics()
        answers = self._current_answers(results, stats)

        if not results and not answers:
            self._show_info(
                "Очистка данных",
                "История прохождений и статистика уже пусты."
            )
            self.refresh_state()
            return

        if not self._ask(
            "Очистка истории",
            "Удалить всю историю прохождений и статистику?",
            f"Будет удалено: {_tests_text(len(results))}, "
            f"{_answers_text(answers)}.\n\n"
            "Это действие нельзя отменить. Если прогресс ещё нужен, "
            "сначала сохраните его в ZIP-архив.",
            "Удалить",
            icon=QMessageBox.Icon.Warning,
            destructive=True,
        ):
            return

        try:
            DataManager.clear_progress()
        except OSError as error:
            self._show_error(
                "Не удалось очистить данные", str(error)
            )
            return

        self.refresh_state()
        self.progress_cleared.emit()
        self._show_info(
            "История очищена",
            "История прохождений и статистика удалены. "
            "Можно начинать заново."
        )

    # ------------------------------------------------------------------
    # Диалоги и анимация
    # ------------------------------------------------------------------
    def _ask(self, title, text, informative, ok_text,
             icon=QMessageBox.Icon.Question, destructive=False):
        box = QMessageBox(self)
        box.setWindowTitle(title)
        box.setIcon(icon)
        box.setText(text)
        if informative:
            box.setInformativeText(informative)
        box.setStandardButtons(
            QMessageBox.StandardButton.Yes |
            QMessageBox.StandardButton.Cancel
        )
        yes_button = box.button(QMessageBox.StandardButton.Yes)
        cancel_button = box.button(QMessageBox.StandardButton.Cancel)
        yes_button.setText(ok_text)
        cancel_button.setText("Отмена")
        box.setDefaultButton(
            cancel_button if destructive else yes_button
        )
        return box.exec() == QMessageBox.StandardButton.Yes

    def _show_error(self, title, text):
        QMessageBox.critical(self, title, text)

    def _show_info(self, title, text):
        QMessageBox.information(self, title, text)

    def showEvent(self, event):
        super().showEvent(event)
        if not self._fade_done:
            self._fade_done = True
            fade_in(self._content, duration=240, start=0.35)
