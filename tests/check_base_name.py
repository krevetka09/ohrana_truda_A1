"""Проверка названия загруженной базы в заголовке главного окна."""

import os
import shutil
import sys
import tempfile

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')

SOURCE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TMP = tempfile.mkdtemp(prefix='a1_base_name_')
sys.path.insert(0, SOURCE)

from app import config
config.set_data_dir(TMP)
config.LOCATION_FILE = os.path.join(TMP, 'location.json')

from PyQt6.QtWidgets import QApplication

from app.data_manager import DataManager
from app.ui_main import MainWindow

app = QApplication([])
DataManager.init_files()

# --- По умолчанию база не загружена ---
window = MainWindow()
assert window.lbl_title.full_text() == 'Загрузите базу вопросов'
assert window.lbl_subtitle.text() == (
    'Импортируйте CSV-файл через «Управление»'
)
assert window.lbl_threshold.isHidden()
assert not window.btn_start.isEnabled()
window.close()
print('PASS no base at startup')

# --- Сохранённая база: полное имя CSV без расширения ---
shutil.copy2(
    os.path.join(SOURCE, 'data', 'questionsA1.csv'), config.QUESTIONS_FILE
)
window = MainWindow()
assert window.lbl_title.full_text() == (
    "Тестирование по базе вопросов 'questionsA1'"
), window.lbl_title.full_text()
assert window.lbl_subtitle.text().startswith('211 вопросов')
assert window.btn_start.isEnabled()
window.close()
print('PASS saved base title')

# --- Импорт: имя берётся из выбранного файла и сохраняется ---
custom_path = os.path.join(TMP, 'Пожарная_безопасность.csv')
with open(custom_path, 'w', encoding='utf-8', newline='') as file:
    file.write('Проверочный вопрос?;_Верный;Неверный;__Норматив\n')

result = DataManager.import_questions(custom_path)
assert result['name'] == 'Пожарная_безопасность', result
name_path = config.questions_name_path()
assert os.path.exists(name_path)
with open(name_path, 'r', encoding='utf-8') as file:
    assert file.read().strip() == 'Пожарная_безопасность'

config.normalize_settings(1)
window = MainWindow()
assert window.lbl_title.full_text() == (
    "Тестирование по базе вопросов 'Пожарная_безопасность'"
), window.lbl_title.full_text()
assert window.lbl_subtitle.text().startswith('1 вопрос')
assert 'порог 1 из 1' in window.lbl_subtitle.text()
window.close()
print('PASS imported base title')

# --- База удалена: снова призыв загрузить базу ---
os.remove(config.QUESTIONS_FILE)
window = MainWindow()
assert window.lbl_title.full_text() == 'Загрузите базу вопросов'
assert window.lbl_subtitle.text() == (
    'Импортируйте CSV-файл через «Управление»'
)
assert window.lbl_threshold.isHidden()
assert not window.btn_start.isEnabled()
window.close()
print('PASS missing base title')

shutil.rmtree(TMP, ignore_errors=True)
print('ALL BASE NAME TESTS PASSED')
