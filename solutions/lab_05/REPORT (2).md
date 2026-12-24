# Отчет по лабораторной работе № 5. Итоговое консольное приложение «CourseTracker»

## 1. Диаграмма классов

```text
CourseTrackerCLI ──> StateStorage
       │
       ▼
CourseTrackerService ──> CourseState
                            ├── students: dict[str, Student]
                            ├── labs: dict[str, LaboratoryWork]
                            └── submissions: list[Submission]
```

## 2. Диаграмма зависимостей модулей

```text
course_tracker/__main__.py
  └── course_tracker/cli.py
        ├── course_tracker/service.py
        │     ├── course_tracker/models.py
        │     │     └── course_tracker/exceptions.py
        │     ├── course_tracker/exceptions.py
        │     └── course_tracker/utils.py
        ├── course_tracker/storage.py
        │     ├── course_tracker/service.py
        │     └── course_tracker/exceptions.py
        ├── course_tracker/utils.py
        └── course_tracker/exceptions.py
```

## 3. Обоснование выбора коллекций

- `dict[str, Student]` и `dict[str, LaboratoryWork]` обеспечивают проверку уникальности идентификатора и доступ по ключу за `O(1)` в среднем.
- `list[Submission]` сохраняет хронологический порядок попыток для определения следующего номера попытки и последовательного обхода истории.
- `frozenset[str]` для множества тегов лабораторной работы гарантирует отсутствие повторов, неизменяемость после нормализации и проверку принадлежности за `O(1)`.
- `list[CourseState]` используется как стек отмены (`undo`): добавление и извлечение последнего снимка выполняются за `O(1)`.

## 4. Псевдокод и сложность двух алгоритмов

### 4.1. Построение рейтинга с учетом одинаковых результатов (`top_students`)

```text
scored = []
for student in students.values():
    best = get_best_score(student.student_id)
    scored.append((student, best))

sort scored by (-best, lower(student.full_name), student.student_id)

ranked = []
last_score = None
current_rank = 0
for idx, (student, score) in enumerate(scored, start=1):
    if last_score is None or score != last_score:
        current_rank = idx
        last_score = score
    if current_rank > limit and len(ranked) >= limit:
        break
    ranked.append((current_rank, student, score))
return ranked
```

Для `S` студентов и `M` попыток временная сложность составляет `O(S * M + S log S)`, пространственная сложность — `O(S)`. При совпадении лучшего результата студенты получают одинаковое место `current_rank` и включаются в выдачу вместе.

### 4.2. Поиск лабораторных работ (`search_labs`)

```text
needle = lower(strip(query))
result = []
for lab in labs.values():
    if (
        needle in lower(lab.title)
        or needle in lower(lab.description)
        or any(needle in tag for tag in lab.tags)
    ):
        result.append(lab)
return result
```

Для `L` лабораторных работ временная сложность равна `O(L * K)`, где `K` — суммарная длина названия, описания и нормализованных тегов одной работы.

## 5. Схема ссылок текущего состояния и снимка

```text
service._state ───────────> CourseState #2 (новые dict/list и отдельные копии сущностей)
service._undo_stack[-1] ──> CourseState #1 (независимый copy.deepcopy до последнего изменения)
service._manual_snapshot ─> CourseState #0 (независимый copy.deepcopy по snapshot create)
```

Поскольку `CourseState.clone()` вызывает `copy.deepcopy(self)`, изменение полей `Student.active`, `Submission.status`, словарей или списка попыток в текущем состоянии не затрагивает сохраненные снимки и стек отмены.

## 6. Сравнение памяти списка и генератора

- Вариант со списком (`list(service.iter_report_rows())`) сразу создает в памяти все словари строк отчета и внешний контейнер `list`, поэтому расход памяти растет как `O(S)` от числа студентов.
- Вариант с генератором (`service.iter_report_rows()`) хранит только объект генератора с кадром выполнения (`sys.getsizeof(gen)` имеет постоянный размер) и выдает по одной строке за итерацию.
- Команда `memory profile` измеряет оба режима на текущем состоянии через `sys.getsizeof()` и `tracemalloc.get_traced_memory()`.

## 7. Иерархия исключений

```text
Exception
└── CourseTrackerError
    ├── ValidationError
    ├── EntityNotFoundError
    ├── DuplicateEntityError
    └── StorageError
```

- `ValidationError` — нарушение инвариантов моделей, параметров сортировки, рейтинга и неизвестная команда CLI.
- `EntityNotFoundError` — обращение к несуществующему студенту, работе, попытке, снимку или пустому стеку `undo`.
- `DuplicateEntityError` — повторная регистрация студента или лабораторной работы с занятым идентификатором.
- `StorageError` — ошибки чтения/записи `data/state.json`, отсутствующие CSV-файлы и сбои экспорта.

## 8. Атомарное сохранение и транзакция

- **Атомарное сохранение (`StateStorage.save_atomic`)**: сериализует состояние в JSON, создает временный файл в том же каталоге через `tempfile.mkstemp()`, записывает данные, вызывает `flush()` и `os.fsync()`, после чего заменяет целевой файл вызовом `os.replace()`. При ошибке временный файл удаляется, а прежний `data/state.json` остается целым.
- **Транзакция (`CourseTrackerService.transaction`)**: перед мутацией сохраняет `backup = self._state.clone()`. При любом исключении внутри блока `with self.transaction():` восстанавливает `self._state = backup` и пробрасывает ошибку дальше; при успешном завершении помещает `backup` в `self._undo_stack` для команды `undo`.

## 9. Таблица тестовых сценариев

| № | Сценарий | Файл | Проверка | Ожидаемый результат |
| --- | --- | --- | --- | --- |
| 1 | Создание корректного студента | `tests/test_models.py` | `test_student_is_created` | Поля `student_id`, `full_name`, `group` и `active=True` заданы верно |
| 2 | Пустой ID, пробел в ID, пустое имя | `tests/test_models.py` | `test_student_rejects_empty_id_or_name` | Выбрасывается `ValidationError` |
| 3 | Создание лабораторной с тегами | `tests/test_models.py` | `test_lab_is_created_with_normalized_unique_tags` | Теги приведены к нижнему регистру и дедуплицированы в `frozenset` |
| 4 | Балл вне допустимого диапазона | `tests/test_models.py` | `test_submission_rejects_out_of_range_score` | При `101` и `-1` выбрасывается `ValidationError` |
| 5 | Повторная регистрация ID студента | `tests/test_services.py` | `test_duplicate_student_id_is_rejected` | Выбрасывается `DuplicateEntityError` |
| 6 | Несколько попыток и лучший балл | `tests/test_services.py` | `test_multiple_attempts_and_best_score` | Назначены попытки `1` и `2`, лучший балл равен `91.0` |
| 7 | Расчет среднего балла студента | `tests/test_services.py` | `test_student_average_score` | Средний балл равен `85.0` (`pytest.approx`) |
| 8 | Несданные работы и обход курса | `tests/test_services.py` | `test_missing_labs_and_independent_iteration` | Принятая работа исключена из несданных, работают `in`, `len` и итерация |

## 10. Два найденных и исправленных дефекта

1. **Принятие логического значения вместо номера попытки**: в Python `bool` наследуется от `int`, поэтому `isinstance(True, int)` возвращает `True`. В `Submission.__post_init__` добавлена явная проверка `not isinstance(self.attempt, bool)`.
2. **Частичное изменение состояния при ошибке внутри операции**: при возникновении исключения в середине изменяющей операции коллекции состояния могли остаться обновленными. Все мутации обернуты в контекстный менеджер `transaction()`, откатывающий состояние к глубокой копии.

## 11. Вывод

В приложении **CourseTracker** объединены все основные разделы курса: модели предметной области на базе `@dataclass(slots=True)` с проверкой инвариантов, подбор коллекций (`dict`, `list`, `frozenset`), пользовательские итераторы и генераторы, глубокое копирование снимков состояния, иерархия исключений предметной области, контекстный менеджер транзакций, декоратор логирования, атомарная запись JSON, устойчивый к ошибкам импорт и экспорт CSV/JSON, профилирование памяти через `sys.getsizeof()` и `tracemalloc`, интерактивный CLI с `shlex.split()` и модульные тесты на `pytest`.
