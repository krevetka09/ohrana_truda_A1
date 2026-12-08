import json
import math
import os
import sys

# Параметры тестирования по умолчанию.
# Значения могут быть переопределены в settings.json рядом с программой.
TOTAL_QUESTIONS = 20
PASS_THRESHOLD = 18

QUESTIONS_FILENAME = 'questionsA1.csv'
SETTINGS_FILENAME = 'settings.json'
ICON_FILENAME = 'app_icon.ico'
SVG_ICON_FILENAME = 'tests_icon.svg'
APP_USER_MODEL_ID = 'ohrana.truda.a1.tester'


def _application_dir():
    """Папка с программой: корень проекта или папка с exe-файлом."""
    if getattr(sys, 'frozen', False):
        return os.path.dirname(os.path.abspath(sys.executable))
    package_dir = os.path.dirname(os.path.abspath(__file__))
    return os.path.dirname(package_dir)


BASE_DIR = _application_dir()


def _find_file(filename, subdirs=('',)):
    """Ищет файл рядом с программой и во встроенных ресурсах exe."""
    roots = [BASE_DIR]
    bundle_dir = getattr(sys, '_MEIPASS', None)
    if bundle_dir:
        roots.append(bundle_dir)

    for root in roots:
        for subdir in subdirs:
            path = os.path.join(root, subdir, filename) if subdir else (
                os.path.join(root, filename)
            )
            if os.path.exists(path):
                return path

    fallback_dir = subdirs[-1] if subdirs else ''
    return os.path.join(BASE_DIR, fallback_dir, filename) if fallback_dir else (
        os.path.join(BASE_DIR, filename)
    )


def icon_path():
    """Путь к иконке приложения (ICO)."""
    return _find_file(ICON_FILENAME, ('', 'assets'))


def svg_icon_path():
    """Путь к исходной SVG-иконке."""
    return _find_file(SVG_ICON_FILENAME, ('', 'assets'))


def questions_target_path():
    """Куда сохранять базу вопросов после импорта."""
    if getattr(sys, 'frozen', False):
        return os.path.join(BASE_DIR, QUESTIONS_FILENAME)
    return QUESTIONS_FILE


RESULTS_FILE = os.path.join(BASE_DIR, 'results.csv')
STATISTIC_FILE = os.path.join(BASE_DIR, 'statistic.csv')
QUESTIONS_FILE = _find_file(QUESTIONS_FILENAME, ('', 'data'))


def settings_path():
    """Путь к файлу настроек рядом с программой."""
    return os.path.join(BASE_DIR, SETTINGS_FILENAME)


def _positive_int(value, default):
    try:
        number = int(value)
    except (TypeError, ValueError):
        return default
    return number if number > 0 else default


def _fit_settings(total_questions, pass_threshold):
    total = max(1, _positive_int(total_questions, TOTAL_QUESTIONS))
    threshold = _positive_int(pass_threshold, PASS_THRESHOLD)
    threshold = max(1, min(threshold, total))
    return total, threshold


def load_settings():
    """Читает settings.json и применяет параметры к модулю.

    Ошибки чтения и некорректные значения не мешают запуску: используются
    значения по умолчанию.
    """
    path = settings_path()
    data = {}
    try:
        with open(path, 'r', encoding='utf-8-sig') as file:
            loaded = json.load(file)
        if isinstance(loaded, dict):
            data = loaded
    except (OSError, ValueError, TypeError):
        data = {}

    total, threshold = _fit_settings(
        data.get('total_questions', TOTAL_QUESTIONS),
        data.get('pass_threshold', PASS_THRESHOLD)
    )
    globals()['TOTAL_QUESTIONS'] = total
    globals()['PASS_THRESHOLD'] = threshold
    return {
        'total_questions': total,
        'pass_threshold': threshold
    }


def save_settings(total_questions, pass_threshold):
    """Сохраняет параметры теста и сразу применяет их в приложении."""
    total, threshold = _fit_settings(total_questions, pass_threshold)
    path = settings_path()
    tmp_path = path + '.tmp'
    payload = {
        'total_questions': total,
        'pass_threshold': threshold
    }

    try:
        with open(tmp_path, 'w', encoding='utf-8') as file:
            json.dump(payload, file, ensure_ascii=False, indent=2)
            file.write('\n')
        os.replace(tmp_path, path)
    finally:
        if os.path.exists(tmp_path):
            try:
                os.remove(tmp_path)
            except OSError:
                pass

    globals()['TOTAL_QUESTIONS'] = total
    globals()['PASS_THRESHOLD'] = threshold
    return payload


def normalize_settings(question_count):
    """Приводит параметры в соответствие с размером базы вопросов.

    Если вопросам в базе меньше, чем настроено, количество вопросов
    уменьшается, а порог пересчитывается с сохранением доли.
    """
    try:
        available = int(question_count)
    except (TypeError, ValueError):
        return False
    if available <= 0:
        return False

    total, threshold = _fit_settings(TOTAL_QUESTIONS, PASS_THRESHOLD)
    if total > available:
        ratio = threshold / total
        total = available
        threshold = max(1, min(total, math.ceil(total * ratio)))

    if total == TOTAL_QUESTIONS and threshold == PASS_THRESHOLD:
        return False

    save_settings(total, threshold)
    return True


# Цветовая схема
COLOR_CORRECT = "#32CD32"     # Зеленый
COLOR_INCORRECT = "#DC143C"   # Красный
COLOR_UNANSWERED = "#FFD700"  # Желтый
COLOR_PARTIAL = "#FFF176"     # Светло-желтый (частично верный ответ)
