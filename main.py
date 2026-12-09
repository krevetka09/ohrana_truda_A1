import sys

from PyQt6.QtCore import QLibraryInfo, QLocale, QTranslator
from PyQt6.QtWidgets import QApplication, QMessageBox

from app import config
from app.data_manager import DataManager
from app.icons import app_icon
from app.styles import apply_theme
from app.ui_main import MainWindow


def _set_app_user_model_id():
    """Идентификатор для панели задач Windows (иконка и ярлык)."""
    if sys.platform != 'win32':
        return
    try:
        import ctypes
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(
            config.APP_USER_MODEL_ID
        )
    except (AttributeError, OSError):
        pass


def main():
    app = QApplication(sys.argv)
    app.setApplicationName("Тестирование по охране труда (А1)")
    app.setOrganizationName("Охрана труда А1")
    app.setWindowIcon(app_icon())
    _set_app_user_model_id()
    apply_theme(app)

    translator = QTranslator()
    translations_path = QLibraryInfo.path(
        QLibraryInfo.LibraryPath.TranslationsPath
    )
    locale = QLocale(QLocale.Language.Russian, QLocale.Country.Russia)
    if translator.load(locale, 'qtbase', '_', translations_path):
        app.installTranslator(translator)
        app.translator = translator

    try:
        config.initialize_data_dir()
    except OSError as error:
        QMessageBox.critical(
            None, "Ошибка",
            "Не удалось создать папку данных:\n"
            f"{error}\n\n"
            f"Папка: {config.DATA_DIR}"
        )
        return 1

    try:
        DataManager.init_files()
    except OSError as error:
        QMessageBox.critical(
            None, "Ошибка",
            "Не удалось подготовить файлы результатов:\n"
            f"{error}\n\n"
            f"Папка: {config.DATA_DIR}"
        )
        return 1

    config.load_settings()
    try:
        questions_count = len(DataManager.load_questions())
    except (OSError, ValueError):
        questions_count = 0
    if questions_count:
        try:
            config.normalize_settings(questions_count)
        except OSError:
            pass

    window = MainWindow()
    window.show()
    return app.exec()


if __name__ == '__main__':
    sys.exit(main())
