import os
import shutil
import sys
import tempfile

os.environ['QT_QPA_PLATFORM'] = 'offscreen'

SOURCE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TMP = tempfile.mkdtemp(prefix='a1_stepper_test_')
sys.path.insert(0, SOURCE)

from app import config
config.BASE_DIR = TMP
config.RESULTS_FILE = os.path.join(TMP, 'results.csv')
config.STATISTIC_FILE = os.path.join(TMP, 'statistic.csv')
config.QUESTIONS_FILE = os.path.join(TMP, 'questionsA1.csv')
shutil.copy2(os.path.join(SOURCE, 'data', 'questionsA1.csv'), config.QUESTIONS_FILE)

from PyQt6.QtWidgets import QApplication

from app.data_manager import DataManager
from app.ui_manage import ManageDialog

app = QApplication([])
DataManager.init_files()
config.save_settings(20, 18)

dialog = ManageDialog()
dialog.refresh_state(reset_settings=True)

assert dialog.spin_questions.value() == 20, dialog.spin_questions.value()
assert dialog.spin_threshold.value() == 18, dialog.spin_threshold.value()
assert dialog.questions_stepper.minus_button.isEnabled()
assert dialog.questions_stepper.plus_button.isEnabled()
assert dialog.threshold_stepper.minus_button.isEnabled()
assert dialog.threshold_stepper.plus_button.isEnabled()
print('PASS initial stepper state')

dialog.questions_stepper.minus_button.click()
assert dialog.spin_questions.value() == 19, dialog.spin_questions.value()
assert dialog.spin_threshold.value() == 17, dialog.spin_threshold.value()
print('PASS minus recalculates threshold')

dialog.questions_stepper.plus_button.click()
dialog.questions_stepper.plus_button.click()
assert dialog.spin_questions.value() == 21, dialog.spin_questions.value()
assert dialog.spin_threshold.value() == 19, dialog.spin_threshold.value()
print('PASS plus recalculates threshold')

dialog.spin_questions.setValue(dialog.spin_questions.maximum())
dialog.questions_stepper.sync_buttons()
assert not dialog.questions_stepper.plus_button.isEnabled()
assert dialog.questions_stepper.minus_button.isEnabled()
print('PASS plus disabled at maximum')

dialog.spin_questions.setValue(1)
dialog.questions_stepper.sync_buttons()
assert dialog.questions_stepper.minus_button.isEnabled() is False
assert dialog.questions_stepper.plus_button.isEnabled()
assert dialog.spin_threshold.value() == 1
assert dialog.threshold_stepper.minus_button.isEnabled() is False
print('PASS minus disabled at minimum')

dialog.spin_threshold.setValue(dialog.spin_threshold.maximum())
dialog.threshold_stepper.sync_buttons()
assert not dialog.threshold_stepper.plus_button.isEnabled()
print('PASS threshold plus disabled at maximum')

dialog.close()
shutil.rmtree(TMP, ignore_errors=True)
print('ALL STEPPER TESTS PASSED')
