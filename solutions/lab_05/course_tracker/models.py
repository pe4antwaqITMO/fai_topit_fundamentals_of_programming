from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime
from typing import Iterable

from course_tracker.exceptions import ValidationError

VALID_STATUSES = frozenset({"submitted", "accepted", "rejected"})


def normalize_tags(tags: Iterable[str]) -> frozenset[str]:
    cleaned: set[str] = set()
    for raw in tags:
        tag = raw.strip().lower()
        if not tag:
            raise ValidationError("Тег не может быть пустым.")
        cleaned.add(tag)
    return frozenset(cleaned)


@dataclass(slots=True)
class Student:
    student_id: str
    full_name: str
    group: str
    registered_at: date = field(default_factory=date.today)
    active: bool = True

    def __post_init__(self) -> None:
        if not isinstance(self.student_id, str) or not self.student_id or any(ch.isspace() for ch in self.student_id):
            raise ValidationError("Идентификатор студента не должен быть пустым или содержать пробелы.")
        if not isinstance(self.full_name, str) or not self.full_name.strip():
            raise ValidationError("Полное имя студента не может быть пустым.")
        if not isinstance(self.group, str) or not self.group.strip():
            raise ValidationError("Учебная группа не может быть пустой.")
        self.full_name = self.full_name.strip()
        self.group = self.group.strip()
        if isinstance(self.registered_at, str):
            try:
                self.registered_at = date.fromisoformat(self.registered_at)
            except ValueError as exc:
                raise ValidationError(f"Некорректная дата регистрации: {self.registered_at}") from exc

    def to_dict(self) -> dict[str, object]:
        return {
            "student_id": self.student_id,
            "full_name": self.full_name,
            "group": self.group,
            "registered_at": self.registered_at.isoformat(),
            "active": self.active,
        }

    @classmethod
    def from_dict(cls, data: dict[str, object]) -> Student:
        return cls(
            student_id=str(data["student_id"]),
            full_name=str(data["full_name"]),
            group=str(data["group"]),
            registered_at=date.fromisoformat(str(data["registered_at"])),
            active=bool(data.get("active", True)),
        )


@dataclass(slots=True)
class LaboratoryWork:
    laboratory_id: str
    title: str
    max_score: float
    due_date: date
    description: str = ""
    tags: frozenset[str] = field(default_factory=frozenset)

    def __post_init__(self) -> None:
        if not isinstance(self.laboratory_id, str) or not self.laboratory_id.strip() or any(
            ch.isspace() for ch in self.laboratory_id
        ):
            raise ValidationError("Идентификатор лабораторной работы не должен быть пустым или содержать пробелы.")
        if not isinstance(self.title, str) or not self.title.strip():
            raise ValidationError("Название лабораторной работы не может быть пустым.")
        try:
            score_value = float(self.max_score)
        except (TypeError, ValueError) as exc:
            raise ValidationError("Максимальный результат должен быть числом.") from exc
        if score_value <= 0:
            raise ValidationError("Максимальный результат должен быть положительным.")
        self.max_score = score_value
        self.title = self.title.strip()
        self.description = str(self.description).strip()
        if isinstance(self.due_date, str):
            try:
                self.due_date = date.fromisoformat(self.due_date)
            except ValueError as exc:
                raise ValidationError(f"Некорректная дата окончания приема: {self.due_date}") from exc
        if isinstance(self.tags, str):
            raw_tags = [item for item in self.tags.split(",") if item != ""]
            self.tags = normalize_tags(raw_tags)
        else:
            self.tags = normalize_tags(self.tags)

    def to_dict(self) -> dict[str, object]:
        return {
            "laboratory_id": self.laboratory_id,
            "title": self.title,
            "description": self.description,
            "max_score": self.max_score,
            "due_date": self.due_date.isoformat(),
            "tags": sorted(self.tags),
        }

    @classmethod
    def from_dict(cls, data: dict[str, object]) -> LaboratoryWork:
        raw_tags = data.get("tags", [])
        tags = normalize_tags(raw_tags if isinstance(raw_tags, list) else [])
        return cls(
            laboratory_id=str(data["laboratory_id"]),
            title=str(data["title"]),
            description=str(data.get("description", "")),
            max_score=float(data["max_score"]),
            due_date=date.fromisoformat(str(data["due_date"])),
            tags=tags,
        )


@dataclass(slots=True)
class Submission:
    student_id: str
    laboratory_id: str
    attempt: int
    score: float
    submitted_at: datetime = field(default_factory=datetime.now)
    comment: str = ""
    status: str = "submitted"
    max_score: float = 100.0

    def __post_init__(self) -> None:
        if not self.student_id or any(ch.isspace() for ch in self.student_id):
            raise ValidationError("Некорректный идентификатор студента в попытке.")
        if not self.laboratory_id or any(ch.isspace() for ch in self.laboratory_id):
            raise ValidationError("Некорректный идентификатор лабораторной работы в попытке.")
        if not isinstance(self.attempt, int) or isinstance(self.attempt, bool) or self.attempt <= 0:
            raise ValidationError("Номер попытки должен быть положительным целым числом.")
        try:
            max_val = float(self.max_score)
            score_val = float(self.score)
        except (TypeError, ValueError) as exc:
            raise ValidationError("Результат должен быть числом.") from exc
        if max_val <= 0:
            raise ValidationError("Максимальный балл должен быть положительным.")
        if score_val < 0 or score_val > max_val:
            raise ValidationError(f"Результат {score_val} вне допустимого диапазона [0, {max_val}].")
        self.max_score = max_val
        self.score = score_val
        if isinstance(self.submitted_at, str):
            try:
                self.submitted_at = datetime.fromisoformat(self.submitted_at)
            except ValueError as exc:
                raise ValidationError(f"Некорректное время сдачи: {self.submitted_at}") from exc
        if self.status not in VALID_STATUSES:
            raise ValidationError(f"Недопустимый статус попытки: {self.status}")
        self.comment = str(self.comment).strip()

    def to_dict(self) -> dict[str, object]:
        return {
            "student_id": self.student_id,
            "laboratory_id": self.laboratory_id,
            "attempt": self.attempt,
            "score": self.score,
            "submitted_at": self.submitted_at.isoformat(timespec="seconds"),
            "comment": self.comment,
            "status": self.status,
            "max_score": self.max_score,
        }

    @classmethod
    def from_dict(cls, data: dict[str, object]) -> Submission:
        return cls(
            student_id=str(data["student_id"]),
            laboratory_id=str(data["laboratory_id"]),
            attempt=int(data["attempt"]),
            score=float(data["score"]),
            submitted_at=datetime.fromisoformat(str(data["submitted_at"])),
            comment=str(data.get("comment", "")),
            status=str(data.get("status", "submitted")),
            max_score=float(data.get("max_score", 100.0)),
        )
