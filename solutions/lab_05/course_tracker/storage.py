from __future__ import annotations

import csv
import json
import os
import tempfile
from pathlib import Path

from course_tracker.exceptions import CourseTrackerError, StorageError
from course_tracker.service import CourseState, CourseTrackerService


class StateStorage:
    def __init__(self, state_path: Path = Path("data/state.json")) -> None:
        self.state_path = state_path

    def load(self) -> CourseState:
        if not self.state_path.exists():
            return CourseState()
        try:
            raw = self.state_path.read_text(encoding="utf-8")
            payload = json.loads(raw)
            if not isinstance(payload, dict):
                raise StorageError("Корневой элемент файла состояния должен быть объектом JSON.")
            return CourseState.from_dict(payload)
        except (OSError, ValueError, KeyError, TypeError, CourseTrackerError) as exc:
            raise StorageError(f"Не удалось загрузить состояние из {self.state_path}: {exc}") from exc

    def save_atomic(self, state: CourseState) -> None:
        self.state_path.parent.mkdir(parents=True, exist_ok=True)
        payload = json.dumps(state.to_dict(), ensure_ascii=False, indent=2)
        fd, tmp_name = tempfile.mkstemp(dir=self.state_path.parent, prefix=".state_", suffix=".tmp")
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as tmp_file:
                tmp_file.write(payload)
                tmp_file.flush()
                os.fsync(tmp_file.fileno())
            os.replace(tmp_name, self.state_path)
        except OSError as exc:
            if os.path.exists(tmp_name):
                os.unlink(tmp_name)
            raise StorageError(f"Ошибка атомарного сохранения: {exc}") from exc


def import_students_csv(service: CourseTrackerService, csv_path: Path) -> tuple[int, list[str]]:
    if not csv_path.exists():
        raise StorageError(f"Файл не найден: {csv_path}")
    accepted = 0
    errors: list[str] = []
    with csv_path.open("r", encoding="utf-8", newline="") as handle:
        reader = csv.DictReader(handle)
        for line_no, row in enumerate(reader, start=2):
            try:
                active_raw = str(row.get("active", "true")).strip().lower()
                active = active_raw not in {"false", "0", "no", "нет"}
                service.add_student(
                    student_id=str(row.get("student_id", "")).strip(),
                    full_name=str(row.get("full_name", "")).strip(),
                    group=str(row.get("group", "")).strip(),
                    registered_at=row.get("registered_at") or None,
                    active=active,
                )
                accepted += 1
            except (CourseTrackerError, ValueError, TypeError) as exc:
                errors.append(f"Строка {line_no}: {exc}")
    return accepted, errors


def import_submissions_csv(service: CourseTrackerService, csv_path: Path) -> tuple[int, list[str]]:
    if not csv_path.exists():
        raise StorageError(f"Файл не найден: {csv_path}")
    accepted = 0
    errors: list[str] = []
    with csv_path.open("r", encoding="utf-8", newline="") as handle:
        reader = csv.DictReader(handle)
        for line_no, row in enumerate(reader, start=2):
            try:
                service.submit(
                    student_id=str(row.get("student_id", "")).strip(),
                    laboratory_id=str(row.get("laboratory_id", "")).strip(),
                    score=float(row.get("score", "")),
                    comment=str(row.get("comment", "")),
                    status=str(row.get("status", "") or "submitted").strip(),
                    submitted_at=row.get("submitted_at") or None,
                )
                accepted += 1
            except (CourseTrackerError, ValueError, TypeError) as exc:
                errors.append(f"Строка {line_no}: {exc}")
    return accepted, errors


def export_json(service: CourseTrackerService, out_path: Path) -> None:
    out_path.parent.mkdir(parents=True, exist_ok=True)
    report = {
        "rows": list(service.iter_report_rows()),
        "groups": service.group_report(),
        "missing": service.missing_report(),
    }
    try:
        out_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    except OSError as exc:
        raise StorageError(f"Ошибка экспорта JSON: {exc}") from exc


def export_csv(service: CourseTrackerService, out_path: Path) -> None:
    out_path.parent.mkdir(parents=True, exist_ok=True)
    rows = list(service.iter_report_rows())
    fieldnames = [
        "student_id",
        "full_name",
        "group",
        "active",
        "attempts",
        "completed_labs",
        "total_labs",
        "best_score",
        "average_score",
    ]
    try:
        with out_path.open("w", encoding="utf-8", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=fieldnames)
            writer.writeheader()
            writer.writerows(rows)
    except OSError as exc:
        raise StorageError(f"Ошибка экспорта CSV: {exc}") from exc
