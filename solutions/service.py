from __future__ import annotations

import copy
import sys
import tracemalloc
from contextlib import contextmanager
from dataclasses import dataclass, field
from datetime import date, datetime
from typing import Iterator

from course_tracker.exceptions import (
    DuplicateEntityError,
    EntityNotFoundError,
    ValidationError,
)
from course_tracker.models import LaboratoryWork, Student, Submission
from course_tracker.utils import log_operation


@dataclass
class CourseState:
    students: dict[str, Student] = field(default_factory=dict)
    labs: dict[str, LaboratoryWork] = field(default_factory=dict)
    submissions: list[Submission] = field(default_factory=list)

    def clone(self) -> CourseState:
        return copy.deepcopy(self)

    def to_dict(self) -> dict[str, object]:
        return {
            "students": [item.to_dict() for item in self.students.values()],
            "labs": [item.to_dict() for item in self.labs.values()],
            "submissions": [item.to_dict() for item in self.submissions],
        }

    @classmethod
    def from_dict(cls, data: dict[str, object]) -> CourseState:
        students_raw = data.get("students", [])
        labs_raw = data.get("labs", [])
        subs_raw = data.get("submissions", [])
        state = cls()
        if isinstance(students_raw, list):
            for entry in students_raw:
                student = Student.from_dict(entry)
                state.students[student.student_id] = student
        if isinstance(labs_raw, list):
            for entry in labs_raw:
                lab = LaboratoryWork.from_dict(entry)
                state.labs[lab.laboratory_id] = lab
        if isinstance(subs_raw, list):
            for entry in subs_raw:
                sub = Submission.from_dict(entry)
                state.submissions.append(sub)
        return state


class CourseTrackerService:
    def __init__(self, state: CourseState | None = None) -> None:
        self._state = state.clone() if state is not None else CourseState()
        self._manual_snapshot: CourseState | None = None
        self._undo_stack: list[CourseState] = []

    def __len__(self) -> int:
        return len(self._state.students)

    def __contains__(self, student_id: object) -> bool:
        return isinstance(student_id, str) and student_id in self._state.students

    def __iter__(self) -> Iterator[Student]:
        return iter(self._state.students.values())

    @property
    def state(self) -> CourseState:
        return self._state

    def replace_state(self, new_state: CourseState) -> None:
        self._state = new_state.clone()

    @contextmanager
    def transaction(self) -> Iterator[None]:
        backup = self._state.clone()
        try:
            yield
        except Exception:
            self._state = backup
            raise
        else:
            self._undo_stack.append(backup)

    def create_snapshot(self) -> None:
        self._manual_snapshot = self._state.clone()

    def restore_snapshot(self) -> None:
        if self._manual_snapshot is None:
            raise EntityNotFoundError("Снимок состояния еще не создан.")
        self._undo_stack.append(self._state.clone())
        self._state = self._manual_snapshot.clone()

    def undo(self) -> None:
        if not self._undo_stack:
            raise EntityNotFoundError("Нет действий для отмены.")
        self._state = self._undo_stack.pop()

    @log_operation
    def add_student(
        self,
        student_id: str,
        full_name: str,
        group: str,
        registered_at: date | str | None = None,
        active: bool = True,
    ) -> Student:
        with self.transaction():
            if student_id in self._state.students:
                raise DuplicateEntityError(f"Студент с идентификатором '{student_id}' уже существует.")
            student = Student(
                student_id=student_id,
                full_name=full_name,
                group=group,
                registered_at=date.today() if registered_at is None else registered_at,
                active=active,
            )
            self._state.students[student.student_id] = student
            return student

    def get_student(self, student_id: str) -> Student:
        if student_id not in self._state.students:
            raise EntityNotFoundError(f"Студент '{student_id}' не найден.")
        return self._state.students[student_id]

    def list_students(self, sort_by: str = "id") -> list[Student]:
        key_map = {
            "id": lambda s: s.student_id.lower(),
            "name": lambda s: s.full_name.lower(),
            "group": lambda s: (s.group.lower(), s.full_name.lower()),
        }
        if sort_by not in key_map:
            raise ValidationError("Допустимая сортировка: id, name, group.")
        return sorted(self._state.students.values(), key=key_map[sort_by])

    def search_students(self, query: str) -> list[Student]:
        needle = query.strip().lower()
        return [
            student
            for student in self._state.students.values()
            if needle in student.student_id.lower()
            or needle in student.full_name.lower()
            or needle in student.group.lower()
        ]

    @log_operation
    def set_student_active(self, student_id: str, active: bool) -> Student:
        with self.transaction():
            student = self.get_student(student_id)
            student.active = active
            return student

    @log_operation
    def add_lab(
        self,
        laboratory_id: str,
        title: str,
        max_score: float,
        due_date: date | str,
        tags: list[str] | frozenset[str] | str = (),
        description: str = "",
    ) -> LaboratoryWork:
        with self.transaction():
            if laboratory_id in self._state.labs:
                raise DuplicateEntityError(f"Лабораторная работа '{laboratory_id}' уже существует.")
            lab = LaboratoryWork(
                laboratory_id=laboratory_id,
                title=title,
                description=description,
                max_score=max_score,
                due_date=due_date,
                tags=tags,
            )
            self._state.labs[lab.laboratory_id] = lab
            return lab

    def get_lab(self, laboratory_id: str) -> LaboratoryWork:
        if laboratory_id not in self._state.labs:
            raise EntityNotFoundError(f"Лабораторная работа '{laboratory_id}' не найдена.")
        return self._state.labs[laboratory_id]

    def list_labs(self) -> list[LaboratoryWork]:
        return sorted(self._state.labs.values(), key=lambda lab: lab.laboratory_id.lower())

    def search_labs(self, query: str) -> list[LaboratoryWork]:
        needle = query.strip().lower()
        return [
            lab
            for lab in self._state.labs.values()
            if needle in lab.title.lower()
            or needle in lab.description.lower()
            or any(needle in tag for tag in lab.tags)
        ]

    @log_operation
    def submit(
        self,
        student_id: str,
        laboratory_id: str,
        score: float,
        comment: str = "",
        status: str = "submitted",
        submitted_at: datetime | str | None = None,
    ) -> Submission:
        with self.transaction():
            if student_id not in self._state.students:
                raise EntityNotFoundError(f"Студент '{student_id}' не найден.")
            lab = self.get_lab(laboratory_id)
            next_attempt = 1 + sum(
                1
                for item in self._state.submissions
                if item.student_id == student_id and item.laboratory_id == laboratory_id
            )
            submission = Submission(
                student_id=student_id,
                laboratory_id=laboratory_id,
                attempt=next_attempt,
                score=score,
                submitted_at=datetime.now() if submitted_at is None else submitted_at,
                comment=comment,
                status=status,
                max_score=lab.max_score,
            )
            self._state.submissions.append(submission)
            return submission

    @log_operation
    def update_submission_status(
        self,
        student_id: str,
        laboratory_id: str,
        attempt: int,
        status: str,
        comment: str | None = None,
    ) -> Submission:
        with self.transaction():
            for item in self._state.submissions:
                if (
                    item.student_id == student_id
                    and item.laboratory_id == laboratory_id
                    and item.attempt == attempt
                ):
                    if status not in {"submitted", "accepted", "rejected"}:
                        raise ValidationError(f"Недопустимый статус: {status}")
                    item.status = status
                    if comment is not None:
                        item.comment = comment.strip()
                    return item
            raise EntityNotFoundError(
                f"Попытка № {attempt} для студента '{student_id}' и работы '{laboratory_id}' не найдена."
            )

    def iter_history(self, student_id: str) -> Iterator[Submission]:
        self.get_student(student_id)
        for item in self._state.submissions:
            if item.student_id == student_id:
                yield item

    def get_history(self, student_id: str) -> list[Submission]:
        return list(self.iter_history(student_id))

    def get_best_score(self, student_id: str, laboratory_id: str | None = None) -> float:
        items = [
            sub.score
            for sub in self.iter_history(student_id)
            if laboratory_id is None or sub.laboratory_id == laboratory_id
        ]
        return max(items) if items else 0.0

    def get_average_score(self, student_id: str) -> float:
        items = [sub.score for sub in self.iter_history(student_id)]
        return sum(items) / len(items) if items else 0.0

    def get_missing_labs(self, student_id: str) -> list[LaboratoryWork]:
        completed = {
            sub.laboratory_id
            for sub in self.iter_history(student_id)
            if sub.status == "accepted"
        }
        return [
            lab
            for lab in self.list_labs()
            if lab.laboratory_id not in completed
        ]

    def iter_report_rows(self) -> Iterator[dict[str, object]]:
        total_labs = len(self._state.labs)
        for student in self.list_students():
            history = list(self.iter_history(student.student_id))
            accepted_labs = {sub.laboratory_id for sub in history if sub.status == "accepted"}
            best = max((sub.score for sub in history), default=0.0)
            avg = sum(sub.score for sub in history) / len(history) if history else 0.0
            yield {
                "student_id": student.student_id,
                "full_name": student.full_name,
                "group": student.group,
                "active": student.active,
                "attempts": len(history),
                "completed_labs": len(accepted_labs),
                "total_labs": total_labs,
                "best_score": round(best, 2),
                "average_score": round(avg, 2),
            }

    def student_report(self, student_id: str) -> dict[str, object]:
        student = self.get_student(student_id)
        history = self.get_history(student_id)
        accepted = {sub.laboratory_id for sub in history if sub.status == "accepted"}
        missing = [lab.laboratory_id for lab in self.get_missing_labs(student_id)]
        return {
            "student": student,
            "attempts": len(history),
            "completed": len(accepted),
            "total_labs": len(self._state.labs),
            "best_score": self.get_best_score(student_id),
            "average_score": self.get_average_score(student_id),
            "missing_labs": missing,
        }

    def group_report(self) -> dict[str, dict[str, object]]:
        groups: dict[str, list[Student]] = {}
        for student in self.list_students():
            groups.setdefault(student.group, []).append(student)
        summary: dict[str, dict[str, object]] = {}
        for group_name, members in sorted(groups.items()):
            avgs = [self.get_average_score(m.student_id) for m in members]
            attempts = sum(len(self.get_history(m.student_id)) for m in members)
            summary[group_name] = {
                "students": len(members),
                "attempts": attempts,
                "average_score": sum(avgs) / len(avgs) if avgs else 0.0,
            }
        return summary

    def lab_report(self, laboratory_id: str) -> dict[str, object]:
        lab = self.get_lab(laboratory_id)
        subs = [sub for sub in self._state.submissions if sub.laboratory_id == laboratory_id]
        buckets = {"0-59%": 0, "60-74%": 0, "75-89%": 0, "90-100%": 0}
        for sub in subs:
            pct = (sub.score / lab.max_score) * 100.0
            if pct < 60:
                buckets["0-59%"] += 1
            elif pct < 75:
                buckets["60-74%"] += 1
            elif pct < 90:
                buckets["75-89%"] += 1
            else:
                buckets["90-100%"] += 1
        scores = [sub.score for sub in subs]
        return {
            "lab": lab,
            "attempts": len(subs),
            "best_score": max(scores) if scores else 0.0,
            "average_score": sum(scores) / len(scores) if scores else 0.0,
            "distribution": buckets,
        }

    def missing_report(self) -> dict[str, list[str]]:
        result: dict[str, list[str]] = {}
        for student in self.list_students():
            missing = [lab.laboratory_id for lab in self.get_missing_labs(student.student_id)]
            if missing:
                result[student.student_id] = missing
        return result

    def top_students(self, limit: int) -> list[tuple[int, Student, float]]:
        if limit <= 0:
            raise ValidationError("Размер рейтинга должен быть положительным.")
        scored = [
            (student, self.get_best_score(student.student_id))
            for student in self._state.students.values()
        ]
        scored.sort(key=lambda pair: (-pair[1], pair[0].full_name.lower(), pair[0].student_id))
        ranked: list[tuple[int, Student, float]] = []
        last_score: float | None = None
        current_rank = 0
        for idx, (student, score) in enumerate(scored, start=1):
            if last_score is None or score != last_score:
                current_rank = idx
                last_score = score
            if current_rank > limit and len(ranked) >= limit:
                break
            ranked.append((current_rank, student, score))
        return ranked

    def memory_stats(self, detailed: bool = False) -> dict[str, object]:
        was_tracing = tracemalloc.is_tracing()
        if not was_tracing:
            tracemalloc.start()
        current_mem, peak_mem = tracemalloc.get_traced_memory()
        stats: dict[str, object] = {
            "students": len(self._state.students),
            "labs": len(self._state.labs),
            "submissions": len(self._state.submissions),
            "students_dict_bytes": sys.getsizeof(self._state.students),
            "labs_dict_bytes": sys.getsizeof(self._state.labs),
            "submissions_list_bytes": sys.getsizeof(self._state.submissions),
            "current_bytes": current_mem,
            "peak_bytes": peak_mem,
        }
        if detailed:
            tracemalloc.reset_peak()
            rows_list = list(self.iter_report_rows())
            _, list_peak = tracemalloc.get_traced_memory()
            list_container_bytes = sys.getsizeof(rows_list)
            del rows_list

            tracemalloc.reset_peak()
            gen = self.iter_report_rows()
            gen_bytes = sys.getsizeof(gen)
            for _ in gen:
                pass
            _, gen_peak = tracemalloc.get_traced_memory()

            stats["list_container_bytes"] = list_container_bytes
            stats["list_peak_bytes"] = list_peak
            stats["generator_object_bytes"] = gen_bytes
            stats["generator_peak_bytes"] = gen_peak
        return stats
