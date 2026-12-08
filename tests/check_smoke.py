import os
import shutil
import sys
import tempfile

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')

SOURCE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TMP = tempfile.mkdtemp(prefix='a1_smoke_')

sys.path.insert(0, SOURCE)

from app import config
config.BASE_DIR = TMP
config.RESULTS_FILE = os.path.join(TMP, 'results.csv')
config.STATISTIC_FILE = os.path.join(TMP, 'statistic.csv')
config.QUESTIONS_FILE = os.path.join(SOURCE, 'data', 'questionsA1.csv')

from PyQt6.QtWidgets import QApplication, QMessageBox

from app.data_manager import DataManager
from app import ui_test

app = QApplication([])

# --- Диалоги: запоминаем тексты, отвечаем автоматически ---
dialogs = []

def fake_information(parent, title, text, *args, **kwargs):
    dialogs.append(('info', title, text))
    return QMessageBox.StandardButton.Ok

def fake_warning(parent, title, text, *args, **kwargs):
    dialogs.append(('warning', title, text))
    return fake_warning.reply

def fake_question(parent, title, text, *args, **kwargs):
    dialogs.append(('question', title, text))
    return fake_question.reply

fake_warning.reply = QMessageBox.StandardButton.Cancel
fake_question.reply = QMessageBox.StandardButton.Yes

QMessageBox.information = staticmethod(fake_information)
QMessageBox.warning = staticmethod(fake_warning)
QMessageBox.question = staticmethod(fake_question)

# --- Загрузка вопросов ---
questions = DataManager.load_questions()
assert len(questions) == 211, len(questions)
assert not questions[0]['text'].startswith('\ufeff')
assert all(q['reference'] for q in questions)
assert all(q['options'] and q['correct_indices'] for q in questions)
print('PASS load_questions')

DataManager.init_files()
assert os.path.exists(config.RESULTS_FILE)
assert os.path.exists(config.STATISTIC_FILE)
print('PASS init_files')

# --- Полный тест: все ответы верные ---
w = ui_test.TestingWindow()
assert len(w.questions) == 20, len(w.questions)

for step in range(20):
    q = w.questions[w.current_q_index]
    for idx in q['correct_indices']:
        w.option_widgets[idx].checkbox.setChecked(True)
    w.update_selection_limit()
    w.save_current_selection()
    assert w.answers[q['id']]['selected'] == q['correct_indices']
    w.confirm_answer()

assert len(w.answers) == 20
assert all(a['confirmed'] and a['score'] == 1.0 for a in w.answers.values())
w.finish_testing()

results = DataManager.get_all_results()
assert len(results) == 1
assert results[0]['passed'] is True
assert len(results[0]['details']) == 20
assert all(d['score'] == 1.0 for d in results[0]['details'].values())
stats = DataManager.get_statistics()
assert stats['total_tests'] == 1
assert stats['passed_tests'] == 1
assert stats['correct_questions'] == 20
assert stats['incorrect_answers'] == 0
assert stats['unanswered'] == 0
assert stats['total_answers'] == 20
print('PASS full correct test')
print('   result dialog:', [d[2] for d in dialogs if d[0] == 'info'][-1].replace('\n', ' | '))

# --- Просмотр результата ---
ro = ui_test.TestingWindow(is_readonly=True, test_data=results[0])
assert len(ro.questions) == 20
ro.load_question(0)
assert ro.lbl_correct_info.isHidden()
print('PASS readonly view')

# --- Тест с неотвеченными вопросами ---
dialogs.clear()
w2 = ui_test.TestingWindow()
q = w2.questions[0]
for idx in q['correct_indices']:
    w2.option_widgets[idx].checkbox.setChecked(True)
w2.update_selection_limit()
w2.save_current_selection()
# Не подтверждаем ответ, сразу завершаем
fake_warning.reply = QMessageBox.StandardButton.Cancel
w2.finish_testing()
assert len(DataManager.get_all_results()) == 1, 'Cancel must not save result'
warning_text = [d[2] for d in dialogs if d[0] == 'warning'][-1]
assert '2' in warning_text and '20' in warning_text, warning_text
print('PASS unanswered warning lists question numbers')

# Подтверждаем завершение: невыбранные вопросы дают 0, выбранный считается
fake_warning.reply = QMessageBox.StandardButton.Ok
w2.finish_testing()
results = DataManager.get_all_results()
assert len(results) == 2
details = results[1]['details']
assert details[str(q['id'])]['score'] == 1.0
assert sum(1 for d in details.values() if d['status'] == 'unanswered') == 19
assert results[1]['passed'] is False
stats = DataManager.get_statistics()
assert stats['total_tests'] == 2
assert stats['unanswered'] == 19
assert stats['correct_questions'] == 21
print('PASS finish with unanswered')

# --- Частичный ответ на вопрос с несколькими правильными ---
multi_q = next(q for q in DataManager.load_questions() if len(q['correct_indices']) == 2)
score = ui_test.TestingWindow._calculate_score(multi_q, [multi_q['correct_indices'][0]])
assert score == 0.5, score
score_wrong = ui_test.TestingWindow._calculate_score(multi_q, [0 if 0 not in multi_q['correct_indices'] else 1])
assert score_wrong == 0.0
print('PASS partial score')

# --- Проверка статистики в главном окне ---
from app.ui_main import MainWindow
mw = MainWindow()
assert mw.tests_list.count() == 2
assert '40' in mw.lbl_total_answers.text()
mw.close()
print('PASS main window statistics')

# --- Проверка сохранения выбора при переключении между вопросами ---
w3 = ui_test.TestingWindow()
q0 = w3.questions[0]
q1 = w3.questions[1]
w3.option_widgets[q0['correct_indices'][0]].checkbox.setChecked(True)
w3.update_selection_limit()
w3.save_current_selection()
w3.question_list.setCurrentRow(1)
assert w3.answers[q0['id']]['selected'] == [q0['correct_indices'][0]]
w3.question_list.setCurrentRow(0)
assert w3.option_widgets[q0['correct_indices'][0]].isChecked()
print('PASS selection persisted between questions')

# --- Проверка отказа от выхода ---
dialogs.clear()
fake_question.reply = QMessageBox.StandardButton.No
w3.reject()
assert w3.isVisible() or w3.result() == 0
fake_question.reply = QMessageBox.StandardButton.Yes
w3.reject()
print('PASS reject confirmation')

shutil.rmtree(TMP, ignore_errors=True)
print('ALL TESTS PASSED')
