import os
import shutil
import sys
import tempfile

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')

SOURCE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TMP = tempfile.mkdtemp(prefix='a1_new_features_')
sys.path.insert(0, SOURCE)

from app import config
config.BASE_DIR = TMP
config.RESULTS_FILE = os.path.join(TMP, 'results.csv')
config.STATISTIC_FILE = os.path.join(TMP, 'statistic.csv')
config.QUESTIONS_FILE = os.path.join(SOURCE, 'data', 'questionsA1.csv')

from PyQt6.QtWidgets import QApplication, QMessageBox

from app.data_manager import DataManager
from app import ui_main
from app.ui_main import MainWindow
from app.ui_test import TestingWindow

app = QApplication([])
DataManager.init_files()
questions = DataManager.load_questions()
assert len(questions) == 211

# --- Два теста с ошибками в конкретных вопросах ---
def make_details(correct_count, wrong_ids):
    details = {}
    for index, question in enumerate(questions[:20]):
        qid = question['id']
        if qid in wrong_ids:
            wrong = 0 if 0 not in question['correct_indices'] else 1
            details[str(qid)] = {
                'selected': [wrong], 'score': 0.0,
                'status': 'incorrect', 'confirmed': True
            }
        elif index < correct_count:
            details[str(qid)] = {
                'selected': question['correct_indices'], 'score': 1.0,
                'status': 'correct', 'confirmed': True
            }
        else:
            details[str(qid)] = {
                'selected': [], 'score': 0.0,
                'status': 'unanswered', 'confirmed': True
            }
    return details

# Вопросы 1 и 2 ошибочны в двух тестах, вопрос 3 — в одном.
wrong_first = {questions[0]['id'], questions[1]['id']}
DataManager.save_test_result(False, make_details(10, wrong_first), '10:00')
wrong_second = {
    questions[0]['id'], questions[1]['id'], questions[2]['id']
}
DataManager.save_test_result(True, make_details(19, wrong_second), '08:00')

perf = DataManager.get_question_performance()
assert perf[questions[0]['id']]['wrong'] == 2
assert perf[questions[1]['id']]['wrong'] == 2
assert perf[questions[2]['id']]['wrong'] == 1

difficult = DataManager.get_difficult_question_stats()
assert len(difficult) == 3, [d['question']['id'] for d in difficult]
assert difficult[0]['wrong'] == 2
assert difficult[1]['wrong'] == 2
assert difficult[2]['wrong'] == 1
assert {d['question']['id'] for d in difficult[:2]} == wrong_first
print('PASS difficult ranking')

limited = DataManager.get_difficult_questions(limit=2)
assert len(limited) == 2
assert {q['id'] for q in limited} == wrong_first
print('PASS difficult questions limit')

# --- Главное окно ---
mw = MainWindow()
assert mw.tests_list.count() == 2
assert mw.btn_mistakes_quick.isEnabled()
assert '3' in mw.btn_mistakes_quick.text()
assert '3' in mw.lbl_difficult_count.text()
assert '2' in mw.lbl_total_tests.text()
mw.close()
print('PASS main window difficult stats')

# --- Окно работы над ошибками ---
mistakes = limited[:2]
w = TestingWindow(mw, questions=mistakes, mode='mistakes')
assert len(w.questions) == 2
assert w.pass_threshold == 2  # ceil(2 * 18 / 20) = 2
assert 'Работа над ошибками' in w.windowTitle()
assert w.btn_finish.text() == 'Завершить тестирование'
print('PASS mistakes window')

# Отвечаем правильно на оба вопроса и завершаем
QMessageBox.question = staticmethod(
    lambda *a, **k: QMessageBox.StandardButton.Yes
)
QMessageBox.warning = staticmethod(
    lambda *a, **k: QMessageBox.StandardButton.Ok
)
QMessageBox.information = staticmethod(
    lambda *a, **k: QMessageBox.StandardButton.Ok
)

# --- Запуск работы над ошибками из главного окна ---
captured = {}

class _FakeTestingWindow:
    def __init__(self, parent=None, is_readonly=False, test_data=None,
                 questions=None, mode='standard'):
        captured['questions'] = questions
        captured['mode'] = mode

    def exec(self):
        return 0

original_window = ui_main.TestingWindow
ui_main.TestingWindow = _FakeTestingWindow
try:
    flow_window = MainWindow()
    flow_window.start_mistakes_test()
    flow_window.close()
finally:
    ui_main.TestingWindow = original_window

assert captured['mode'] == 'mistakes'
assert len(captured['questions']) == 3
print('PASS start mistakes from main window')

# --- Отмена закрытия теста не останавливает таймер ---
w3 = TestingWindow(questions=questions[:1])
w3.show()
app.processEvents()
assert w3._timer.isActive()
original_question = QMessageBox.question
QMessageBox.question = staticmethod(
    lambda *a, **k: QMessageBox.StandardButton.No
)
w3.close()
app.processEvents()
assert w3.isVisible()
assert w3._timer.isActive()
QMessageBox.question = staticmethod(
    lambda *a, **k: QMessageBox.StandardButton.Yes
)
w3.close()
app.processEvents()
assert not w3.isVisible()
QMessageBox.question = original_question
print('PASS close cancellation keeps timer')

for _ in range(2):
    q = w.questions[w.current_q_index]
    for idx in q['correct_indices']:
        w.option_widgets[idx].checkbox.setChecked(True)
    w.update_selection_limit()
    w.save_current_selection()
    w.confirm_answer()
w.finish_testing()

results = DataManager.get_all_results()
assert len(results) == 3
assert len(results[-1]['details']) == 2
assert results[-1]['passed'] is True
assert results[-1]['score'] == 2.0
print('PASS mistakes test completion')

# --- Состояния карточек вариантов ---
w2 = TestingWindow(questions=questions[:1])
card = w2.option_widgets[questions[0]['correct_indices'][0]]
card.checkbox.setChecked(True)
app.processEvents()
assert card.property('selected') is True
assert card.badge.text() == '✓'
card.set_state(selected=True, correct=True, enabled=False)
assert card.property('correct') is True
assert card.property('wrong') is False
assert card.property('missed') is False
card.set_state(selected=False, correct=True, enabled=False)
assert card.property('correct') is True
assert card.property('missed') is True
print('PASS option visual states')

# --- Статистика пересчитана ---
stats = DataManager.get_statistics()
assert stats['total_tests'] == 3
assert stats['total_answers'] == 42
print('PASS stats after mistakes test')

shutil.rmtree(TMP, ignore_errors=True)
print('ALL NEW FEATURE TESTS PASSED')
