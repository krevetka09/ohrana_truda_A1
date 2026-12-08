"""Тесты настройки количества вопросов и порога прохождения."""

import json
import math
import os
import shutil
import sys
import tempfile

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')

SOURCE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TMP = tempfile.mkdtemp(prefix='a1_settings_')
sys.path.insert(0, SOURCE)

from app import config
config.BASE_DIR = TMP
config.RESULTS_FILE = os.path.join(TMP, 'results.csv')
config.STATISTIC_FILE = os.path.join(TMP, 'statistic.csv')
config.QUESTIONS_FILE = os.path.join(TMP, 'questionsA1.csv')
shutil.copy2(
    os.path.join(SOURCE, 'data', 'questionsA1.csv'), config.QUESTIONS_FILE
)

from PyQt6.QtCore import Qt
from PyQt6.QtTest import QTest
from PyQt6.QtWidgets import QApplication, QMessageBox

from app.data_manager import DataManager
from app.ui_main import MainWindow
from app.ui_manage import ManageDialog
from app.ui_test import TestingWindow

app = QApplication([])
DataManager.init_files()

assert (config.TOTAL_QUESTIONS, config.PASS_THRESHOLD) == (20, 18)
print('PASS defaults')

# --- Сохранение и загрузка settings.json ---
settings_file = config.settings_path()
payload = config.save_settings(30, 27)
assert os.path.exists(settings_file)
with open(settings_file, 'r', encoding='utf-8') as file:
    saved = json.load(file)
assert saved == {'total_questions': 30, 'pass_threshold': 27}, saved
assert (config.TOTAL_QUESTIONS, config.PASS_THRESHOLD) == (30, 27)
print('PASS save settings')

config.TOTAL_QUESTIONS = 20
config.PASS_THRESHOLD = 18
loaded = config.load_settings()
assert loaded == {'total_questions': 30, 'pass_threshold': 27}
assert (config.TOTAL_QUESTIONS, config.PASS_THRESHOLD) == (30, 27)
print('PASS load settings')

# --- Приведение к размеру базы ---
assert config.normalize_settings(21) is True
assert (config.TOTAL_QUESTIONS, config.PASS_THRESHOLD) == (21, 19)
assert config.normalize_settings(21) is False
assert config.normalize_settings(0) is False
print('PASS normalize settings')

# --- Окно управления: пересчёт порога при смене количества ---
config.save_settings(20, 18)
dialog = ManageDialog()
assert dialog.spin_questions.value() == 20
assert dialog.spin_threshold.value() == 18
assert dialog.spin_threshold.maximum() == 20
assert dialog.spin_questions.keyboardTracking() is False
assert dialog.spin_threshold.keyboardTracking() is False

# Ввод с клавиатуры не должен пересчитывать порог на промежуточных цифрах.
line = dialog.spin_questions.lineEdit()
line.selectAll()
QTest.keyClicks(line, "30")
assert dialog.spin_questions.value() == 20, dialog.spin_questions.value()
dialog.spin_questions.interpretText()
assert dialog.spin_questions.value() == 30, dialog.spin_questions.value()
assert dialog.spin_threshold.value() == 27, dialog.spin_threshold.value()
assert '27 из 30' in dialog.lbl_settings_preview.text()
dialog.spin_questions.setValue(20)
assert dialog.spin_threshold.value() == 18, dialog.spin_threshold.value()

dialog.spin_questions.setValue(40)
assert dialog.spin_threshold.value() == 36, dialog.spin_threshold.value()
assert dialog.spin_threshold.maximum() == 40

dialog.spin_questions.setValue(10)
assert dialog.spin_threshold.value() == 9, dialog.spin_threshold.value()
dialog.spin_threshold.setValue(8)
assert dialog.btn_save_settings.isEnabled()
print('PASS threshold scales with question count')

saved_signals = []
dialog.settings_changed.connect(lambda: saved_signals.append(True))
dialog.save_test_settings()
assert saved_signals == [True]
assert (config.TOTAL_QUESTIONS, config.PASS_THRESHOLD) == (10, 8)
assert not dialog.btn_save_settings.isEnabled()
with open(settings_file, 'r', encoding='utf-8') as file:
    saved = json.load(file)
assert saved == {'total_questions': 10, 'pass_threshold': 8}, saved
print('PASS save from management dialog')

# --- Главное окно показывает новые параметры ---
window = MainWindow()
assert '10' in window.lbl_subtitle.text()
assert '8 из 10' in window.lbl_subtitle.text()
assert '8 / 10' in window.lbl_threshold.text()
assert '10 случайных вопросов' in window.lbl_quick_description.text()
window.close()
print('PASS main window reflects settings')

# --- Тест использует настроенные параметры ---
test_window = TestingWindow()
assert len(test_window.questions) == 10
assert test_window.pass_threshold == 8
assert TestingWindow._threshold_for(5) == math.ceil(5 * 8 / 10)
test_window.close()
print('PASS test uses configured count and threshold')

# --- Прохождение теста с настроенным порогом ---
QMessageBox.information = staticmethod(
    lambda *args, **kwargs: QMessageBox.StandardButton.Ok
)
QMessageBox.warning = staticmethod(
    lambda *args, **kwargs: QMessageBox.StandardButton.Ok
)
QMessageBox.question = staticmethod(
    lambda *args, **kwargs: QMessageBox.StandardButton.Yes
)


def pass_test(correct_count):
    window = TestingWindow()
    assert len(window.questions) == 10
    for step in range(10):
        question = window.questions[window.current_q_index]
        if step < correct_count:
            indices = question['correct_indices']
        else:
            indices = [
                index for index in range(len(question['options']))
                if index not in question['correct_indices']
            ][:1]
        for index in indices:
            window.option_widgets[index].checkbox.setChecked(True)
        window.update_selection_limit()
        window.save_current_selection()
        window.confirm_answer()
    window.finish_testing()


pass_test(8)
results = DataManager.get_all_results()
assert results[-1]['passed'] is True
assert results[-1]['score'] == 8

config.save_settings(10, 10)
pass_test(8)
results = DataManager.get_all_results()
assert results[-1]['passed'] is False
assert results[-1]['score'] == 8
config.save_settings(10, 8)
print('PASS passing depends on configured threshold')

# --- Импорт маленькой базы корректирует параметры ---
small_path = os.path.join(TMP, 'small.csv')
with open(small_path, 'w', encoding='utf-8', newline='') as file:
    for index in range(3):
        file.write(f'Вопрос {index + 1}?;_Верный;Неверный;__Норматив\n')

config.save_settings(10, 8)
dialog2 = ManageDialog()
infos = []
dialog2._choose_import_file = lambda: small_path
dialog2._ask = lambda *args, **kwargs: True
dialog2._show_info = lambda title, text: infos.append(text)
dialog2.import_questions()
assert (config.TOTAL_QUESTIONS, config.PASS_THRESHOLD) == (3, 3)
assert dialog2.spin_questions.value() == 3
assert dialog2.spin_threshold.value() == 3
assert 'скорректированы' in infos[-1]
print('PASS import normalizes settings')

dialog.close()
dialog2.close()
shutil.rmtree(TMP, ignore_errors=True)
print('ALL SETTINGS TESTS PASSED')
