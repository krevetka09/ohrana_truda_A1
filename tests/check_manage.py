"""Тесты управления данными: импорт, экспорт и очистка."""

import os
import shutil
import sys
import tempfile
import zipfile

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')

SOURCE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TMP = tempfile.mkdtemp(prefix='a1_manage_')
sys.path.insert(0, SOURCE)

from app import config
config.set_data_dir(TMP)
config.LOCATION_FILE = os.path.join(TMP, 'location.json')
shutil.copy2(
    os.path.join(SOURCE, 'data', 'questionsA1.csv'), config.QUESTIONS_FILE
)

from PyQt6.QtWidgets import QApplication, QMessageBox

from app.data_manager import DataManager
from app.ui_main import MainWindow
from app.ui_manage import ManageDialog

app = QApplication([])
DataManager.init_files()

assert len(DataManager.load_questions()) == 211
print('PASS initial database')

# --- Разбор файла в разных кодировках ---
small_path = os.path.join(TMP, 'small.csv')
small_rows = [
    'Вопрос первый?;_Верный;Неверный;__Норматив',
    'Вопрос второй?;Неверный;_Верный;__Норматив',
    'Вопрос третий?;_Верный;Тоже верный;__Норматив',
    'Сломанная строка без ответа;Просто вариант',
]
with open(small_path, 'w', encoding='utf-8', newline='') as f:
    f.write('\n'.join(small_rows))

parsed = DataManager.parse_questions_file(small_path)
assert len(parsed) == 3, len(parsed)
assert parsed[0]['correct_indices'] == [0]
assert parsed[2]['correct_indices'] == [0]
assert parsed[0]['reference'] == 'Норматив'
print('PASS parse and validate CSV')

cp_path = os.path.join(TMP, 'cp1251.csv')
with open(cp_path, 'w', encoding='cp1251', newline='') as f:
    f.write('Вопрос в cp1251?;_Да;Нет;__Норматив')
parsed_cp = DataManager.parse_questions_file(cp_path)
assert len(parsed_cp) == 1
assert parsed_cp[0]['text'].startswith('Вопрос')
print('PASS cp1251 import')

bad_path = os.path.join(TMP, 'bad.csv')
with open(bad_path, 'w', encoding='utf-8') as f:
    f.write('Нет правильного ответа;Вариант 1;Вариант 2')
try:
    DataManager.import_questions(bad_path)
except ValueError:
    pass
else:
    raise AssertionError('Bad CSV must be rejected')
print('PASS reject invalid CSV')

# --- Импорт через окно управления ---
base_path = config.QUESTIONS_FILE
original_copy = os.path.join(TMP, 'source_questions.csv')
shutil.copy2(os.path.join(SOURCE, 'data', 'questionsA1.csv'), original_copy)

initial_questions = DataManager.load_questions()
DataManager.save_test_result(
    False,
    {
        str(initial_questions[0]['id']): {
            'selected': [], 'score': 0.0,
            'status': 'unanswered', 'confirmed': True
        }
    },
    '01:00'
)

dialog = ManageDialog()
assert '211' in dialog.lbl_db_value.text()
assert '1 тест' in dialog.lbl_history_value.text()
assert '1 ответ' in dialog.lbl_history_value.text()
print('PASS manage dialog summary')

changes = []
dialog.questions_changed.connect(lambda: changes.append('questions'))
dialog._choose_import_file = lambda: small_path
dialog._ask = lambda *args, **kwargs: True
infos = []
dialog._show_info = lambda title, text: infos.append((title, text))
dialog.import_questions()

assert len(changes) == 1
assert config.QUESTIONS_FILE == base_path
assert len(DataManager.load_questions()) == 3
backups = [
    name for name in os.listdir(TMP)
    if name.startswith('questionsA1_backup_')
]
assert backups, 'Backup of previous database was not created'
assert '3' in infos[-1][1]
print('PASS dialog import with backup')

# Возвращаем большую базу для дальнейших проверок
DataManager.import_questions(original_copy)
assert len(DataManager.load_questions()) == 211
dialog.refresh_state()
print('PASS restore database')

# --- Экспорт прогресса ---
zip_path = os.path.join(TMP, 'progress.zip')
dialog._choose_export_file = lambda: zip_path
exported = []
dialog.progress_exported.connect(exported.append)
dialog.export_progress()

assert os.path.exists(zip_path)
assert exported == [zip_path]
with zipfile.ZipFile(zip_path) as archive:
    names = set(archive.namelist())
    assert {'results.csv', 'statistic.csv', 'manifest.txt'} <= names, names
    manifest = archive.read('manifest.txt').decode('utf-8')
    assert 'Прогресс тестирования' in manifest
    assert 'Пройдено тестов: 1' in manifest
assert zip_path + '.part' not in os.listdir(TMP)
print('PASS export progress ZIP')

# --- Очистка истории и статистики ---
cleared = []
dialog.progress_cleared.connect(lambda: cleared.append(True))
dialog._ask = lambda *args, **kwargs: True
dialog.clear_progress()

assert cleared == [True]
assert DataManager.get_all_results() == []
stats = DataManager.get_statistics()
assert stats['total_tests'] == 0
assert stats['total_answers'] == 0
assert not any(key.startswith('wrong_q_') for key in stats)
assert not dialog.export_card.button.isEnabled()
assert not dialog.clear_card.button.isEnabled()
print('PASS clear history and statistics')

# --- Отмена очистки ничего не удаляет ---
DataManager.save_test_result(True, {}, '00:10')
assert len(DataManager.get_all_results()) == 1
dialog._ask = lambda *args, **kwargs: False
dialog.clear_progress()
assert len(DataManager.get_all_results()) == 1
print('PASS cancel clear keeps data')

# --- Кнопка меню в главном окне ---
window = MainWindow()
assert window.btn_manage.text().strip().endswith('Управление')
assert window.lbl_title.full_text() == (
    f"Тестирование по базе вопросов "
    f"'{DataManager.get_questions_name()}'"
)
assert window.lbl_subtitle.text().startswith('211')
window.close()
print('PASS main window manage button')

dialog.close()
shutil.rmtree(TMP, ignore_errors=True)
print('ALL MANAGE TESTS PASSED')
