import json
import math
import os
import shutil
import sys

# Параметры тестирования по умолчанию.
# Значения могут быть переопределены в settings.json в папке данных.
TOTAL_QUESTIONS = 20
PASS_THRESHOLD = 18

QUESTIONS_FILENAME = 'questionsA1.csv'
QUESTIONS_NAME_SUFFIX = '.name.txt'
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


def _documents_dir():
    """Папка «Документы» текущего пользователя."""
    try:
        from PyQt6.QtCore import QStandardPaths
        path = QStandardPaths.writableLocation(
            QStandardPaths.StandardLocation.DocumentsLocation
        )
    except Exception:
        path = ''
    if not path:
        path = os.path.join(os.path.expanduser('~'), 'Documents')
    return path


def default_data_dir():
    """Папка данных по умолчанию: «Документы\\Тестирование»."""
    return os.path.abspath(os.path.join(_documents_dir(), 'Тестирование'))


def _default_location_path():
    """Файл, в котором запоминается выбранная папка данных."""
    override = os.environ.get('A1_LOCATION_FILE', '').strip()
    if override:
        return os.path.abspath(os.path.expanduser(override))

    appdata = os.environ.get('APPDATA', '').strip()
    if not appdata:
        appdata = os.path.join(os.path.expanduser('~'), '.config')
    return os.path.join(appdata, 'OhranaTrudaA1', 'location.json')


LOCATION_FILE = _default_location_path()


def load_saved_data_dir():
    """Читает сохранённую папку данных. Возвращает '' при отсутствии."""
    try:
        with open(LOCATION_FILE, 'r', encoding='utf-8-sig') as file:
            data = json.load(file)
    except (OSError, ValueError, TypeError):
        return ''
    if not isinstance(data, dict):
        return ''
    path = data.get('data_dir')
    if not isinstance(path, str) or not path.strip():
        return ''
    return os.path.abspath(os.path.expanduser(path.strip()))


_ENV_DATA_DIR = os.environ.get('A1_DATA_DIR', '').strip()
_SAVED_DATA_DIR = load_saved_data_dir()
DATA_DIR = (
    os.path.abspath(os.path.expanduser(_ENV_DATA_DIR))
    if _ENV_DATA_DIR else (_SAVED_DATA_DIR or default_data_dir())
)
_LOCATION_READY = bool(_ENV_DATA_DIR or _SAVED_DATA_DIR)

RESULTS_FILE = ''
STATISTIC_FILE = ''
QUESTIONS_FILE = ''


def _refresh_data_paths():
    """Пересчитывает пути к пользовательским файлам."""
    global RESULTS_FILE, STATISTIC_FILE, QUESTIONS_FILE
    RESULTS_FILE = os.path.join(DATA_DIR, 'results.csv')
    STATISTIC_FILE = os.path.join(DATA_DIR, 'statistic.csv')
    # База не встраивается в программу: используется только файл
    # пользователя в папке данных.
    QUESTIONS_FILE = os.path.join(DATA_DIR, QUESTIONS_FILENAME)


_refresh_data_paths()


def set_data_dir(path, persist=False):
    """Переключает папку данных и при необходимости запоминает выбор."""
    global DATA_DIR
    DATA_DIR = os.path.abspath(os.path.expanduser(os.fspath(path)))
    _refresh_data_paths()
    if persist:
        save_data_dir_location(DATA_DIR)
    return DATA_DIR


def ensure_data_dir(path=None):
    """Создаёт папку данных, если её ещё нет."""
    target = os.path.abspath(path or DATA_DIR)
    os.makedirs(target, exist_ok=True)
    return target


def save_data_dir_location(path=None):
    """Сохраняет выбранную папку данных в файл настроек расположения."""
    target = os.path.abspath(path or DATA_DIR)
    payload = {'data_dir': target}
    location = LOCATION_FILE
    parent = os.path.dirname(location)
    if parent:
        os.makedirs(parent, exist_ok=True)

    tmp_path = location + '.tmp'
    try:
        with open(tmp_path, 'w', encoding='utf-8') as file:
            json.dump(payload, file, ensure_ascii=False, indent=2)
            file.write('\n')
        os.replace(tmp_path, location)
    finally:
        if os.path.exists(tmp_path):
            try:
                os.remove(tmp_path)
            except OSError:
                pass
    return target


def migrate_legacy_data(destination=None, source_dir=None):
    """Копирует данные старой версии рядом с exe в папку данных.

    Файлы в исходной папке не изменяются и остаются резервной копией.
    """
    target_dir = os.path.abspath(destination or DATA_DIR)
    legacy_dir = os.path.abspath(source_dir or BASE_DIR)
    if target_dir == legacy_dir:
        return []
    os.makedirs(target_dir, exist_ok=True)

    names = [
        QUESTIONS_FILENAME,
        os.path.splitext(QUESTIONS_FILENAME)[0] + QUESTIONS_NAME_SUFFIX,
        'results.csv',
        'statistic.csv',
        SETTINGS_FILENAME,
    ]
    copied = []
    for name in names:
        source = os.path.join(legacy_dir, name)
        target = os.path.join(target_dir, name)
        if os.path.exists(source) and not os.path.exists(target):
            shutil.copy2(source, target)
            copied.append(name)
    return copied


def initialize_data_dir():
    """Готовит папку данных при запуске и переносит старые файлы."""
    global _LOCATION_READY
    try:
        ensure_data_dir(DATA_DIR)
    except OSError:
        fallback = default_data_dir()
        if os.path.abspath(fallback) == os.path.abspath(DATA_DIR):
            raise
        set_data_dir(fallback)
        ensure_data_dir(DATA_DIR)
        save_data_dir_location(DATA_DIR)
        _LOCATION_READY = True

    if not _LOCATION_READY:
        migrate_legacy_data()
        try:
            save_data_dir_location(DATA_DIR)
            _LOCATION_READY = True
        except OSError:
            pass
    return DATA_DIR


def questions_target_path():
    """Куда сохранять базу вопросов после импорта."""
    return os.path.join(DATA_DIR, QUESTIONS_FILENAME)


def questions_name_path():
    """Путь к файлу с отображаемым названием текущей базы вопросов."""
    if not QUESTIONS_FILE:
        return ''
    return os.path.splitext(QUESTIONS_FILE)[0] + QUESTIONS_NAME_SUFFIX


def settings_path():
    """Путь к файлу настроек в папке данных."""
    return os.path.join(DATA_DIR, SETTINGS_FILENAME)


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
    ensure_data_dir()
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
