import os
import shutil
import sys
import tempfile

os.environ['QT_QPA_PLATFORM'] = 'offscreen'

SOURCE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TMP = tempfile.mkdtemp(prefix='a1_plural_test_')
sys.path.insert(0, SOURCE)

from app import config
config.BASE_DIR = TMP
config.RESULTS_FILE = os.path.join(TMP, 'results.csv')
config.STATISTIC_FILE = os.path.join(TMP, 'statistic.csv')
config.QUESTIONS_FILE = os.path.join(TMP, 'questionsA1.csv')
shutil.copy2(os.path.join(SOURCE, 'data', 'questionsA1.csv'), config.QUESTIONS_FILE)

from PyQt6.QtWidgets import QApplication

from app.data_manager import DataManager
from app.ui_main import MainWindow

app = QApplication([])
DataManager.init_files()

for total, expected in (
    (1, '1 случайный вопрос из базы.'),
    (2, '2 случайных вопроса из базы.'),
    (5, '5 случайных вопросов из базы.'),
    (11, '11 случайных вопросов из базы.'),
    (21, '21 случайный вопрос из базы.'),
    (22, '22 случайных вопроса из базы.'),
    (30, '30 случайных вопросов из базы.'),
):
    config.TOTAL_QUESTIONS = total
    config.PASS_THRESHOLD = max(1, total - 2)
    window = MainWindow()
    text = window.lbl_quick_description.text()
    assert expected in text, (total, text)
    window.close()
    print('PASS', total, text)

shutil.rmtree(TMP, ignore_errors=True)
print('ALL PLURAL TESTS PASSED')
