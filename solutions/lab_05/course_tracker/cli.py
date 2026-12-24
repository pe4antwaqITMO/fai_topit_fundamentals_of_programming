from __future__ import annotations

import shlex
import tracemalloc
from pathlib import Path

from course_tracker.exceptions import CourseTrackerError, ValidationError
from course_tracker.service import CourseTrackerService
from course_tracker.storage import (
    StateStorage,
    export_csv,
    export_json,
    import_students_csv,
    import_submissions_csv,
)
from course_tracker.utils import configure_logging

HELP_TEXT = """Доступные команды:
  help
  exit
  student add <id> "<ФИО>" <группа>
  student list [id|name|group]
  student show <id>
  student deactivate <id>
  student activate <id>
  student search <запрос>
  lab add <id> "<название>" <макс_балл> <YYYY-MM-DD> [тег1,тег2] ["описание"]
  lab list
  lab show <id>
  lab search <запрос>
  submit <student_id> <lab_id> <балл> ["комментарий"]
  submission accept <student_id> <lab_id> <попытка>
  submission reject <student_id> <lab_id> <попытка> ["комментарий"]
  history <student_id>
  report student <student_id>
  report group
  report lab <lab_id>
  report missing
  top <N>
  import students <путь.csv>
  import submissions <путь.csv>
  export json <путь.json>
  export csv <путь.csv>
  save
  snapshot create
  snapshot restore
  undo
  memory
  memory profile"""


class CourseTrackerCLI:
    def __init__(self, state_path: Path = Path("data/state.json")) -> None:
        configure_logging()
        self.storage = StateStorage(state_path)
        self.service = CourseTrackerService()

    def run(self) -> None:
        tracemalloc.start()
        try:
            self.service.replace_state(self.storage.load())
        except CourseTrackerError as exc:
            print(f"Предупреждение: {exc}")

        print("CourseTracker 1.0")
        print("Введите help для просмотра команд.\n")

        while True:
            try:
                raw_line = input("course-tracker> ").strip()
            except (EOFError, KeyboardInterrupt):
                print()
                self._save_and_exit()
                break

            if not raw_line:
                continue

            try:
                tokens = shlex.split(raw_line)
            except ValueError as exc:
                print(f"Ошибка синтаксиса: {exc}")
                continue

            if tokens == ["exit"]:
                self._save_and_exit()
                break

            try:
                self.dispatch(tokens)
            except (CourseTrackerError, ValueError) as exc:
                print(f"Ошибка: {exc}")

    def _save_and_exit(self) -> None:
        try:
            self.storage.save_atomic(self.service.state)
        except CourseTrackerError as exc:
            print(f"Ошибка сохранения: {exc}")
        print("Работа завершена.")

    def dispatch(self, tokens: list[str]) -> None:
        match tokens:
            case ["help"]:
                print(HELP_TEXT)
            case ["save"]:
                self.storage.save_atomic(self.service.state)
                print("Данные сохранены.")
            case ["undo"]:
                self.service.undo()
                print("Последнее изменение отменено.")
            case ["snapshot", "create"]:
                self.service.create_snapshot()
                print("Снимок состояния создан.")
            case ["snapshot", "restore"]:
                self.service.restore_snapshot()
                print("Состояние восстановлено из снимка.")
            case ["student", "add", student_id, full_name, group]:
                self.service.add_student(student_id, full_name, group)
                print(f"Студент {student_id} добавлен.")
            case ["student", "list", *rest]:
                sort_by = rest[0] if rest else "id"
                for s in self.service.list_students(sort_by):
                    state_label = "активен" if s.active else "деактивирован"
                    print(f"{s.student_id} | {s.full_name} | {s.group} | {state_label}")
            case ["student", "show", student_id]:
                s = self.service.get_student(student_id)
                print(f"{s.student_id}: {s.full_name}, группа {s.group}, дата {s.registered_at}, активен={s.active}")
            case ["student", "deactivate", student_id]:
                self.service.set_student_active(student_id, False)
                print(f"Студент {student_id} деактивирован.")
            case ["student", "activate", student_id]:
                self.service.set_student_active(student_id, True)
                print(f"Студент {student_id} активирован.")
            case ["student", "search", query]:
                for s in self.service.search_students(query):
                    print(f"{s.student_id} | {s.full_name} | {s.group}")
            case ["lab", "add", lab_id, title, max_score, due_date, *rest]:
                tags = rest[0] if len(rest) >= 1 else ""
                description = rest[1] if len(rest) >= 2 else ""
                self.service.add_lab(lab_id, title, float(max_score), due_date, tags, description)
                print(f"Лабораторная работа {lab_id} добавлена.")
            case ["lab", "list"]:
                for lab in self.service.list_labs():
                    tags_text = ",".join(sorted(lab.tags))
                    print(f"{lab.laboratory_id} | {lab.title} | макс: {lab.max_score:g} | до {lab.due_date} | [{tags_text}]")
            case ["lab", "show", lab_id]:
                lab = self.service.get_lab(lab_id)
                print(
                    f"{lab.laboratory_id}: {lab.title} (макс {lab.max_score:g}, до {lab.due_date})\n"
                    f"Описание: {lab.description or '-'}\nТеги: {', '.join(sorted(lab.tags)) or '-'}"
                )
            case ["lab", "search", query]:
                for lab in self.service.search_labs(query):
                    print(f"{lab.laboratory_id} | {lab.title}")
            case ["submit", student_id, lab_id, score, *rest]:
                comment = rest[0] if rest else ""
                sub = self.service.submit(student_id, lab_id, float(score), comment)
                print(f"Сохранена попытка № {sub.attempt}.")
            case ["submission", "accept", student_id, lab_id, attempt]:
                self.service.update_submission_status(student_id, lab_id, int(attempt), "accepted")
                print("Попытка принята.")
            case ["submission", "reject", student_id, lab_id, attempt, *rest]:
                comment = rest[0] if rest else None
                self.service.update_submission_status(student_id, lab_id, int(attempt), "rejected", comment)
                print("Попытка отклонена.")
            case ["history", student_id]:
                for sub in self.service.iter_history(student_id):
                    print(
                        f"#{sub.attempt} | {sub.laboratory_id} | {sub.score:g}/{sub.max_score:g} | "
                        f"{sub.status} | {sub.submitted_at.isoformat(timespec='seconds')} | {sub.comment}"
                    )
            case ["report", "student", student_id]:
                rep = self.service.student_report(student_id)
                student = rep["student"]
                print(student.full_name)
                print(f"Выполнено работ: {rep['completed']}/{rep['total_labs']}")
                print(f"Лучший результат: {rep['best_score']:.2f}/100")
                print(f"Средний результат: {rep['average_score']:.2f} (попыток: {rep['attempts']})")
                if rep["missing_labs"]:
                    print(f"Несданные работы: {', '.join(rep['missing_labs'])}")
            case ["report", "group"]:
                for group_name, info in self.service.group_report().items():
                    print(
                        f"{group_name}: студентов={info['students']}, "
                        f"попыток={info['attempts']}, средний={info['average_score']:.2f}"
                    )
            case ["report", "lab", lab_id]:
                rep = self.service.lab_report(lab_id)
                lab = rep["lab"]
                print(
                    f"{lab.laboratory_id} ({lab.title}): попыток={rep['attempts']}, "
                    f"лучший={rep['best_score']:.2f}, средний={rep['average_score']:.2f}"
                )
                for bucket, count in rep["distribution"].items():
                    print(f"  {bucket}: {count}")
            case ["report", "missing"]:
                missing = self.service.missing_report()
                if not missing:
                    print("Несданных работ нет.")
                for student_id, labs in missing.items():
                    print(f"{student_id}: {', '.join(labs)}")
            case ["top", count]:
                for rank, student, score in self.service.top_students(int(count)):
                    print(f"{rank}. {student.student_id} ({student.full_name}) — {score:.2f}")
            case ["import", "students", path]:
                accepted, errors = import_students_csv(self.service, Path(path))
                print(f"Принято: {accepted}, отклонено: {len(errors)}")
                for err in errors:
                    print(f"  {err}")
            case ["import", "submissions", path]:
                accepted, errors = import_submissions_csv(self.service, Path(path))
                print(f"Принято: {accepted}, отклонено: {len(errors)}")
                for err in errors:
                    print(f"  {err}")
            case ["export", "json", path]:
                export_json(self.service, Path(path))
                print(f"Отчет экспортирован в {path}.")
            case ["export", "csv", path]:
                export_csv(self.service, Path(path))
                print(f"Отчет экспортирован в {path}.")
            case ["memory"]:
                info = self.service.memory_stats(detailed=False)
                print(f"Студенты: {info['students']}")
                print(f"Работы: {info['labs']}")
                print(f"Попытки: {info['submissions']}")
                print(
                    f"Коллекции (getsizeof): dict(students)={info['students_dict_bytes']} Б, "
                    f"dict(labs)={info['labs_dict_bytes']} Б, list(submissions)={info['submissions_list_bytes']} Б"
                )
                print(f"Текущая память: {info['current_bytes']} Б")
                print(f"Пиковая память: {info['peak_bytes']} Б")
            case ["memory", "profile"]:
                info = self.service.memory_stats(detailed=True)
                print(
                    f"Список: контейнер={info['list_container_bytes']} Б, пик={info['list_peak_bytes']} Б\n"
                    f"Генератор: объект={info['generator_object_bytes']} Б, пик={info['generator_peak_bytes']} Б"
                )
            case _:
                raise ValidationError(f"Неизвестная команда: {' '.join(tokens)}. Введите help.")
