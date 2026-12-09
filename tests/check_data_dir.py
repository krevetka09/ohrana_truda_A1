"""Проверка папки данных: расположение, перенос и смена через «Управление»."""

import json
import os
import shutil
import sys
import tempfile

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')

SOURCE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TMP = tempfile.mkdtemp(prefix='a1_data_dir_')
sys.path.insert(0, SOURCE)

# Не трогаем настоящий файл расположения в AppData.
os.environ['A1_LOCATION_FILE'] = os.path.join(
    TMP, 'appdata', 'location.json'
)

from app import config
config.set_data_dir(os.path.join(TMP, 'data1'))

from PyQt6.QtWidgets import QApplication

from app.data_manager import DataManager
from app.ui_manage import ManageDialog

app = QApplication([])


def same_path(left, right):
    return os.path.normcase(os.path.abspath(left)) == os.path.normcase(
        os.path.abspath(right)
    )


# --- Папка по умолчанию ---
default = config.default_data_dir()
assert os.path.isabs(default)
assert os.path.basename(default) == 'Тестирование', default
print('PASS default data directory')

# --- Папка создаётся при необходимости ---
data1 = config.DATA_DIR
assert not os.path.exists(data1)
config.ensure_data_dir()
assert os.path.isdir(data1)
print('PASS data directory creation')

# --- Выбор папки запоминается ---
config.save_data_dir_location(data1)
assert same_path(config.load_saved_data_dir(), data1)
with open(config.LOCATION_FILE, 'r', encoding='utf-8') as file:
    saved = json.load(file)
assert same_path(saved['data_dir'], data1)
print('PASS data directory persistence')

# --- Перенос данных старой версии ---
legacy = os.path.join(TMP, 'legacy')
migrated = os.path.join(TMP, 'migrated')
os.makedirs(legacy)
legacy_files = {
    'results.csv': 'old results',
    'statistic.csv': 'old statistics',
    'questionsA1.csv': 'old questions',
    'questionsA1.name.txt': 'Старая база',
    'settings.json': '{"total_questions": 9, "pass_threshold": 8}',
}
for name, content in legacy_files.items():
    with open(os.path.join(legacy, name), 'w', encoding='utf-8') as file:
        file.write(content)

copied = config.migrate_legacy_data(
    destination=migrated, source_dir=legacy
)
assert set(copied) == set(legacy_files), copied
assert config.migrate_legacy_data(
    destination=migrated, source_dir=legacy
) == []
for name, content in legacy_files.items():
    with open(os.path.join(migrated, name), 'r', encoding='utf-8') as file:
        assert file.read() == content
    assert os.path.exists(os.path.join(legacy, name)), name
print('PASS legacy data migration')

# --- Смена папки через окно управления ---
source_dir = os.path.join(TMP, 'source_data')
config.set_data_dir(source_dir)
config.LOCATION_FILE = os.path.join(TMP, 'appdata', 'location.json')
DataManager.init_files()
shutil.copy2(
    os.path.join(SOURCE, 'data', 'questionsA1.csv'),
    config.QUESTIONS_FILE,
)
with open(config.questions_name_path(), 'w', encoding='utf-8') as file:
    file.write('Тестовая база\n')
config.save_settings(15, 12)
DataManager.save_test_result(
    True,
    {
        '1': {
            'selected': [0], 'score': 1.0,
            'status': 'correct', 'confirmed': True
        }
    },
    '00:30',
)

dialog = ManageDialog()
dialog._ask = lambda *args, **kwargs: True
dialog._show_error = lambda title, text: (_ for _ in ()).throw(
    AssertionError(f'{title}: {text}')
)
dialog._show_info = lambda title, text: None
assert same_path(dialog.lbl_data_dir.text(), source_dir)
assert dialog.btn_default_dir.isEnabled()

target_dir = os.path.join(TMP, 'target_data')
assert dialog.change_data_dir(target_dir)
assert same_path(config.DATA_DIR, target_dir)
assert same_path(config.RESULTS_FILE, os.path.join(target_dir, 'results.csv'))
assert same_path(
    config.QUESTIONS_FILE, os.path.join(target_dir, 'questionsA1.csv')
)
assert same_path(
    config.settings_path(), os.path.join(target_dir, 'settings.json')
)
assert same_path(config.load_saved_data_dir(), target_dir)
for name in (
    'results.csv', 'statistic.csv', 'questionsA1.csv',
    'questionsA1.name.txt', 'settings.json',
):
    assert os.path.exists(os.path.join(target_dir, name)), name
    assert os.path.exists(os.path.join(source_dir, name)), name
assert len(DataManager.load_questions()) == 211
assert len(DataManager.get_all_results()) == 1
assert (config.TOTAL_QUESTIONS, config.PASS_THRESHOLD) == (15, 12)
assert dialog.lbl_data_dir.text() == target_dir
print('PASS switch data directory with copy')

# --- Папка с готовыми данными используется без перезаписи ---
existing_dir = os.path.join(TMP, 'existing_data')
os.makedirs(existing_dir)
existing_results = os.path.join(existing_dir, 'results.csv')
with open(existing_results, 'w', encoding='utf-8', newline='') as file:
    file.write('test_id;date;passed;details;duration\n')

assert dialog.change_data_dir(existing_dir)
assert same_path(config.DATA_DIR, existing_dir)
assert same_path(config.load_saved_data_dir(), existing_dir)
with open(existing_results, 'r', encoding='utf-8') as file:
    assert file.read().startswith('test_id;date;passed')
assert os.path.exists(os.path.join(target_dir, 'results.csv'))
assert DataManager.get_all_results() == []
print('PASS existing data directory')

# --- Параметры подстраиваются под базу из выбранной папки ---
small_dir = os.path.join(TMP, 'small_data')
os.makedirs(small_dir)
with open(
    os.path.join(small_dir, 'questionsA1.csv'),
    'w', encoding='utf-8', newline='',
) as file:
    file.write('Один вопрос?;_Верный;Неверный;__Норматив\n')

assert dialog.change_data_dir(small_dir)
assert (config.TOTAL_QUESTIONS, config.PASS_THRESHOLD) == (1, 1)
assert os.path.exists(config.settings_path())
print('PASS settings normalized for selected base')

# --- Кнопка «По умолчанию» возвращает стандартную папку ---
default_target = os.path.join(TMP, 'default_target')
original_default = config.default_data_dir
config.default_data_dir = lambda: default_target
try:
    assert dialog.use_default_data_dir() is None
    assert same_path(config.DATA_DIR, default_target)
    assert same_path(config.load_saved_data_dir(), default_target)
    assert os.path.isdir(default_target)
    assert not dialog.btn_default_dir.isEnabled()
finally:
    config.default_data_dir = original_default
print('PASS default directory button')

# --- Первый запуск: миграция и запись файла расположения ---
legacy_startup = os.path.join(TMP, 'legacy_startup')
os.makedirs(legacy_startup)
for name in ('results.csv', 'statistic.csv', 'questionsA1.csv'):
    with open(os.path.join(legacy_startup, name), 'w', encoding='utf-8') as file:
        file.write(name)

startup_dir = os.path.join(TMP, 'startup_data')
config.set_data_dir(startup_dir)
config.LOCATION_FILE = os.path.join(TMP, 'startup_appdata', 'location.json')
config._LOCATION_READY = False
original_base = config.BASE_DIR
config.BASE_DIR = legacy_startup
try:
    result = config.initialize_data_dir()
finally:
    config.BASE_DIR = original_base

assert same_path(result, startup_dir)
for name in ('results.csv', 'statistic.csv', 'questionsA1.csv'):
    assert os.path.exists(os.path.join(startup_dir, name)), name
    assert os.path.exists(os.path.join(legacy_startup, name)), name
assert same_path(config.load_saved_data_dir(), startup_dir)
print('PASS first launch migration')

# --- Папка восстанавливается перед сохранением ---
recreate_dir = os.path.join(TMP, 'recreate')
config.set_data_dir(recreate_dir)
DataManager.init_files()
shutil.rmtree(recreate_dir)
assert not os.path.exists(recreate_dir)
DataManager.save_test_result(True, {}, '00:05')
assert os.path.isdir(recreate_dir)
assert os.path.exists(config.RESULTS_FILE)
assert os.path.exists(config.STATISTIC_FILE)
shutil.rmtree(recreate_dir)
config.save_settings(3, 2)
assert os.path.isdir(recreate_dir)
assert os.path.exists(config.settings_path())
print('PASS directory recreated before saving')

dialog.close()
shutil.rmtree(TMP, ignore_errors=True)
print('ALL DATA DIRECTORY TESTS PASSED')
