import csv
import io
import json
import os
import random
import shutil
import zipfile
from datetime import datetime

from . import config


class DataManager:
    RESULTS_HEADER = ['test_id', 'date', 'passed', 'details', 'duration']
    STATS_HEADER = ['metric', 'value']
    BASE_STATS = [
        'total_tests', 'passed_tests', 'total_answers', 'correct_answers_sum',
        'correct_questions', 'partial_answers', 'incorrect_answers', 'unanswered'
    ]

    @staticmethod
    def init_files():
        config.ensure_data_dir()
        if not os.path.exists(config.RESULTS_FILE):
            with open(config.RESULTS_FILE, 'w', newline='', encoding='utf-8') as f:
                writer = csv.writer(f, delimiter=';')
                writer.writerow(DataManager.RESULTS_HEADER)

        if not os.path.exists(config.STATISTIC_FILE):
            with open(config.STATISTIC_FILE, 'w', newline='', encoding='utf-8') as f:
                writer = csv.writer(f, delimiter=';')
                writer.writerow(DataManager.STATS_HEADER)

        # Статистика всегда пересчитывается по результатам, поэтому она
        # остаётся корректной даже после ручного редактирования results.csv.
        if DataManager.get_all_results():
            DataManager.recalculate_statistics()

    @staticmethod
    def parse_questions_file(path):
        """Читает и проверяет CSV-файл с вопросами, не меняя настройки."""
        questions = []
        if not path or not os.path.exists(path):
            return questions

        try:
            with open(path, 'rb') as f:
                raw = f.read()
        except OSError:
            raise

        text = None
        for encoding in ('utf-8-sig', 'cp1251'):
            try:
                text = raw.decode(encoding)
                break
            except UnicodeDecodeError:
                continue
        if text is None:
            raise ValueError(
                "Не удалось прочитать файл: неизвестная кодировка. "
                "Сохраните CSV в UTF-8."
            )

        reader = csv.reader(io.StringIO(text), delimiter=';')
        for row in reader:
            if not row:
                continue

            q_text = row[0].strip()
            if not q_text:
                continue

            options = []
            correct_indices = []
            reference = ''

            for field in row[1:]:
                field = field.strip()
                if not field:
                    continue

                # Ссылка на нормативный акт: __текст
                if field.startswith('__'):
                    reference = field[2:].strip()
                # Правильный ответ: _текст
                elif field.startswith('_'):
                    correct_indices.append(len(options))
                    options.append(field[1:].strip())
                else:
                    options.append(field)

            # Вопрос без вариантов или без правильного ответа бесполезен
            if len(options) < 2 or not correct_indices:
                continue

            questions.append({
                'id': len(questions) + 1,
                'text': q_text,
                'options': options,
                'correct_indices': correct_indices,
                'reference': reference
            })

        return questions

    @staticmethod
    def load_questions():
        return DataManager.parse_questions_file(config.QUESTIONS_FILE)

    @staticmethod
    def questions_name_from_path(path):
        """Полное имя CSV-файла без расширения."""
        return os.path.splitext(os.path.basename(path or ''))[0]

    @staticmethod
    def get_questions_name():
        """Название текущей базы: из sidecar-файла или по имени CSV."""
        path = config.QUESTIONS_FILE
        if not path or not os.path.exists(path):
            return ''

        name_path = config.questions_name_path()
        if name_path:
            try:
                with open(name_path, 'r', encoding='utf-8-sig') as file:
                    name = file.readline().strip()
                if name:
                    return name
            except OSError:
                pass

        return DataManager.questions_name_from_path(path)

    @staticmethod
    def _save_questions_name(target_path, source_path):
        """Запоминает имя импортированного файла для заголовка окна."""
        name = DataManager.questions_name_from_path(source_path)
        name_path = (
            os.path.splitext(target_path)[0] + config.QUESTIONS_NAME_SUFFIX
        )
        try:
            with open(name_path, 'w', encoding='utf-8') as file:
                file.write(name + '\n')
        except OSError:
            pass
        return name

    @staticmethod
    def import_questions(source_path):
        """Проверяет CSV и делает его текущей базой вопросов.

        Старая внешняя база сохраняется рядом в виде резервной копии.
        Возвращает словарь с количеством вопросов, путём и путём копии.
        """
        questions = DataManager.parse_questions_file(source_path)
        if not questions:
            raise ValueError(
                "В выбранном файле не найдено ни одного корректного вопроса."
            )

        target_path = config.questions_target_path()
        source_abs = os.path.abspath(source_path)
        target_abs = os.path.abspath(target_path)
        target_dir = os.path.dirname(target_abs)
        config.ensure_data_dir(target_dir)
        backup_path = None

        if source_abs != target_abs:
            if os.path.exists(target_abs):
                stamp = datetime.now().strftime('%Y%m%d_%H%M%S')
                backup_path = os.path.join(
                    target_dir,
                    f'questionsA1_backup_{stamp}.csv'
                )
                counter = 1
                while os.path.exists(backup_path):
                    backup_path = os.path.join(
                        target_dir,
                        f'questionsA1_backup_{stamp}_{counter}.csv'
                    )
                    counter += 1
                shutil.copy2(target_abs, backup_path)

            tmp_target = target_abs + '.tmp'
            try:
                shutil.copy2(source_abs, tmp_target)
                os.replace(tmp_target, target_abs)
            finally:
                if os.path.exists(tmp_target):
                    try:
                        os.remove(tmp_target)
                    except OSError:
                        pass

        config.QUESTIONS_FILE = target_abs
        name = DataManager._save_questions_name(target_abs, source_path)
        return {
            'count': len(questions),
            'path': target_abs,
            'backup': backup_path,
            'name': name
        }

    @staticmethod
    def clear_progress():
        """Очищает историю прохождений и статистику."""
        config.ensure_data_dir()
        with open(
            config.RESULTS_FILE, 'w', newline='', encoding='utf-8'
        ) as f:
            writer = csv.writer(f, delimiter=';')
            writer.writerow(DataManager.RESULTS_HEADER)

        empty_stats = {key: 0 for key in DataManager.BASE_STATS}
        DataManager._write_statistics(empty_stats)

    @staticmethod
    def export_progress(file_path):
        """Сохраняет историю и статистику в один ZIP-архив."""
        DataManager.init_files()
        results = DataManager.get_all_results()
        stats = DataManager.get_statistics()

        manifest = "\n".join([
            "Прогресс тестирования по охране труда (А1)",
            f"Дата экспорта: {datetime.now():%d.%m.%Y %H:%M}",
            f"Пройдено тестов: {len(results)}",
            f"Ответов: {int(stats.get('total_answers', 0))}",
            "",
            "results.csv — история прохождений",
            "statistic.csv — статистика",
        ])

        tmp_path = file_path + '.part'
        try:
            with zipfile.ZipFile(
                tmp_path, 'w', zipfile.ZIP_DEFLATED
            ) as archive:
                for path in (
                    config.RESULTS_FILE, config.STATISTIC_FILE
                ):
                    if os.path.exists(path):
                        archive.write(path, arcname=os.path.basename(path))
                archive.writestr('manifest.txt', manifest)
            os.replace(tmp_path, file_path)
        finally:
            if os.path.exists(tmp_path):
                try:
                    os.remove(tmp_path)
                except OSError:
                    pass

        return file_path

    @staticmethod
    def save_test_result(passed, details, duration='00:00'):
        config.ensure_data_dir()
        tests = DataManager.get_all_results()
        test_id = max((t['test_id'] for t in tests), default=0) + 1
        date_str = datetime.now().strftime('%d.%m.%y %H:%M')

        with open(config.RESULTS_FILE, 'a', newline='', encoding='utf-8') as f:
            writer = csv.writer(f, delimiter=';')
            writer.writerow([
                test_id,
                date_str,
                int(passed),
                json.dumps(details, ensure_ascii=False),
                duration
            ])

        DataManager.recalculate_statistics()

    @staticmethod
    def get_all_results():
        results = []
        if not os.path.exists(config.RESULTS_FILE):
            return results

        with open(config.RESULTS_FILE, 'r', encoding='utf-8-sig', newline='') as f:
            reader = csv.reader(f, delimiter=';')
            next(reader, None)
            for row in reader:
                if len(row) < 4:
                    continue

                try:
                    test_id = int(row[0])
                    passed = bool(int(row[2]))
                    details = json.loads(row[3])
                except (TypeError, ValueError, json.JSONDecodeError):
                    continue

                if not isinstance(details, dict):
                    continue

                score_sum = 0.0
                for answer in details.values():
                    if isinstance(answer, dict):
                        score_sum += DataManager._score_of(answer)

                max_score = len(details)
                results.append({
                    'test_id': test_id,
                    'date': row[1],
                    'passed': passed,
                    'details': details,
                    'duration': row[4] if len(row) > 4 else 'Неизвестно',
                    'score': round(score_sum, 2),
                    'max_score': max_score,
                    'percent': round(score_sum / max_score * 100, 1)
                    if max_score else 0.0
                })

        return results

    @staticmethod
    def _score_of(data):
        """Достаёт балл из записи ответа, поддерживая старый формат results.csv."""
        status = str(data.get('status', ''))
        try:
            return float(data.get('score', 1.0 if status == 'correct' else 0.0))
        except (TypeError, ValueError):
            return 0.0

    @staticmethod
    def _is_unanswered(data):
        selected = data.get('selected')
        return (
            str(data.get('status', '')) == 'unanswered'
            or selected in (None, '', -1)
            or selected == []
        )

    @staticmethod
    def recalculate_statistics():
        stats = {
            'total_tests': 0,
            'passed_tests': 0,
            'total_answers': 0,
            'correct_answers_sum': 0.0,
            'correct_questions': 0,
            'partial_answers': 0,
            'incorrect_answers': 0,
            'unanswered': 0
        }

        for result in DataManager.get_all_results():
            stats['total_tests'] += 1
            if result['passed']:
                stats['passed_tests'] += 1

            for q_id_str, data in result['details'].items():
                if not isinstance(data, dict):
                    continue

                stats['total_answers'] += 1

                if DataManager._is_unanswered(data):
                    stats['unanswered'] += 1
                    continue

                score = DataManager._score_of(data)
                stats['correct_answers_sum'] = round(
                    stats['correct_answers_sum'] + score, 2
                )

                if score >= 1.0:
                    stats['correct_questions'] += 1
                elif score > 0:
                    stats['partial_answers'] += 1
                    wrong_key = f'wrong_q_{q_id_str}'
                    stats[wrong_key] = stats.get(wrong_key, 0) + 1
                else:
                    stats['incorrect_answers'] += 1
                    wrong_key = f'wrong_q_{q_id_str}'
                    stats[wrong_key] = stats.get(wrong_key, 0) + 1

        DataManager._write_statistics(stats)

    @staticmethod
    def _write_statistics(stats):
        config.ensure_data_dir()
        rows = [(key, stats[key]) for key in DataManager.BASE_STATS if key in stats]

        wrong_keys = [key for key in stats if key.startswith('wrong_q_')]
        wrong_keys.sort(
            key=lambda key: int(key.rsplit('_', 1)[1])
            if key.rsplit('_', 1)[1].isdigit() else 0
        )
        rows.extend((key, stats[key]) for key in wrong_keys)

        tmp_file = config.STATISTIC_FILE + '.tmp'
        with open(tmp_file, 'w', newline='', encoding='utf-8') as f:
            writer = csv.writer(f, delimiter=';')
            writer.writerow(DataManager.STATS_HEADER)
            writer.writerows(rows)

        os.replace(tmp_file, config.STATISTIC_FILE)

    @staticmethod
    def update_statistics(passed=None, details=None):
        # Оставлено для совместимости со старым кодом
        DataManager.recalculate_statistics()

    @staticmethod
    def get_statistics():
        stats = {}
        if not os.path.exists(config.STATISTIC_FILE):
            return stats

        with open(config.STATISTIC_FILE, 'r', encoding='utf-8-sig', newline='') as f:
            reader = csv.DictReader(f, delimiter=';')
            for row in reader:
                metric = (row.get('metric') or '').strip()
                if not metric:
                    continue
                try:
                    stats[metric] = float(row.get('value') or 0)
                except (TypeError, ValueError):
                    stats[metric] = 0.0

        return stats

    @staticmethod
    def get_uniform_questions():
        questions_pool = DataManager.load_questions()
        if len(questions_pool) < config.TOTAL_QUESTIONS:
            random.shuffle(questions_pool)
            return questions_pool

        results = DataManager.get_all_results()
        q_usage = {q['id']: 0 for q in questions_pool}

        for res in results:
            for q_id_str in res['details'].keys():
                try:
                    q_id = int(q_id_str)
                except (TypeError, ValueError):
                    continue
                if q_id in q_usage:
                    q_usage[q_id] += 1

        pool = [(q, q_usage[q['id']]) for q in questions_pool]
        random.shuffle(pool)
        pool.sort(key=lambda item: item[1])

        selected = [item[0] for item in pool[:config.TOTAL_QUESTIONS]]
        random.shuffle(selected)
        return selected

    @staticmethod
    def get_question_performance():
        """Статистика по каждому вопросу: сколько раз задавался и сколько ошибок."""
        performance = {}
        for result in DataManager.get_all_results():
            for q_id_str, data in result['details'].items():
                if not isinstance(data, dict):
                    continue
                try:
                    q_id = int(q_id_str)
                except (TypeError, ValueError):
                    continue

                entry = performance.setdefault(q_id, {
                    'asked': 0,
                    'wrong': 0,
                    'unanswered': 0,
                    'score_sum': 0.0
                })
                entry['asked'] += 1

                unanswered = DataManager._is_unanswered(data)
                if unanswered:
                    entry['unanswered'] += 1

                score = DataManager._score_of(data)
                entry['score_sum'] = round(entry['score_sum'] + score, 2)
                # Неотвеченный вопрос не считаем ошибкой в знаниях:
                # он мог быть пропущен по времени или случайно.
                if score < 1.0 and not unanswered:
                    entry['wrong'] += 1

        for entry in performance.values():
            entry['accuracy'] = (
                round(entry['score_sum'] / entry['asked'], 3)
                if entry['asked'] else 0.0
            )

        return performance

    @staticmethod
    def get_difficult_question_stats(limit=None):
        """Вопросы с наибольшим числом ошибок.

        Возвращает список словарей с вопросом и статистикой, отсортированный
        по количеству ошибок (сначала самые проблемные).
        """
        questions_by_id = {
            question['id']: question
            for question in DataManager.load_questions()
        }
        performance = DataManager.get_question_performance()

        items = []
        for q_id, entry in performance.items():
            question = questions_by_id.get(q_id)
            if question is None or entry['wrong'] <= 0:
                continue
            items.append({
                'question': question,
                'asked': entry['asked'],
                'wrong': entry['wrong'],
                'unanswered': entry['unanswered'],
                'accuracy': entry['accuracy']
            })

        items.sort(key=lambda item: (
            -item['wrong'],
            item['accuracy'],
            -item['asked'],
            item['question']['id']
        ))

        if limit is not None:
            items = items[:limit]
        return items

    @staticmethod
    def get_difficult_questions(limit=None):
        """Вопросы для режима «Работа над ошибками»."""
        if limit is None:
            limit = config.TOTAL_QUESTIONS
        return [
            item['question']
            for item in DataManager.get_difficult_question_stats(limit=limit)
        ]
