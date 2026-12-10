from abc import ABC, abstractmethod
from collections import Counter
from datetime import datetime
from typing import Callable, Iterable, Iterator, overload, Any


class CourseEvent(ABC):
    """Абстрактное базовое событие учебного курса."""

    def __init__(self, timestamp: datetime | None = None) -> None:
        self.timestamp: datetime = timestamp or datetime.now()

    @property
    @abstractmethod
    def student_id(self) -> str:
        """Идентификатор студента, связанного с событием."""

    @abstractmethod
    def describe(self) -> str:
        """Возвращает текстовое описание события."""


class SubmissionEvent(CourseEvent):
    """Событие сдачи лабораторной работы."""

    def __init__(
        self,
        student_id: str,
        laboratory_id: str,
        attempt: int,
        score: float,
        timestamp: datetime | None = None,
    ) -> None:
        super().__init__(timestamp)
        self._student_id = student_id
        self.laboratory_id = laboratory_id
        self.attempt = attempt
        self.score = score

    @property
    def student_id(self) -> str:
        return self._student_id

    def describe(self) -> str:
        ts = self.timestamp.strftime("%Y-%m-%d %H:%M")
        return (
            f"[{ts}] Сдача {self.laboratory_id} студентом {self.student_id} "
            f"(попытка №{self.attempt}): {self.score} б."
        )


class AttendanceEvent(CourseEvent):
    """Событие посещения учебного занятия."""

    def __init__(
        self,
        student_id: str,
        topic: str,
        present: bool = True,
        timestamp: datetime | None = None,
    ) -> None:
        super().__init__(timestamp)
        self._student_id = student_id
        self.topic = topic
        self.present = present

    @property
    def student_id(self) -> str:
        return self._student_id

    def describe(self) -> str:
        ts = self.timestamp.strftime("%Y-%m-%d %H:%M")
        status = "присутствовал" if self.present else "отсутствовал"
        return f"[{ts}] Посещение ({self.topic}): {self.student_id} — {status}"


class CommentEvent(CourseEvent):
    """Событие текстовой обратной связи от преподавателя."""

    def __init__(
        self,
        student_id: str,
        author: str,
        text: str,
        timestamp: datetime | None = None,
    ) -> None:
        super().__init__(timestamp)
        self._student_id = student_id
        self.author = author
        self.text = text

    @property
    def student_id(self) -> str:
        return self._student_id

    def describe(self) -> str:
        ts = self.timestamp.strftime("%Y-%m-%d %H:%M")
        return f"[{ts}] Комментарий для {self.student_id} от {self.author}: «{self.text}»"


class DeadlineEvent(CourseEvent):
    """Событие фиксации или переноса дедлайна лабораторной работы."""

    def __init__(
        self,
        student_id: str,
        laboratory_id: str,
        due_date: str,
        timestamp: datetime | None = None,
    ) -> None:
        super().__init__(timestamp)
        self._student_id = student_id
        self.laboratory_id = laboratory_id
        self.due_date = due_date

    @property
    def student_id(self) -> str:
        return self._student_id

    def describe(self) -> str:
        ts = self.timestamp.strftime("%Y-%m-%d %H:%M")
        return f"[{ts}] Дедлайн по {self.laboratory_id} для {self.student_id}: до {self.due_date}"


class CourseJournal:
    """Хронологический журнал событий учебного курса."""

    def __init__(self, events: Iterable[CourseEvent] | None = None) -> None:
        self._events: list[CourseEvent] = list(events) if events else []

    def add_event(self, event: CourseEvent) -> None:
        """Добавляет новое событие в конец журнала."""
        self._events.append(event)

    def __len__(self) -> int:
        return len(self._events)

    def __iter__(self) -> Iterator[CourseEvent]:
        return iter(self._events)

    @overload
    def __getitem__(self, index: int) -> CourseEvent: ...

    @overload
    def __getitem__(self, index: slice) -> "CourseJournal": ...

    def __getitem__(self, index: int | slice) -> "CourseEvent | CourseJournal":
        if isinstance(index, slice):
            return CourseJournal(self._events[index])
        return self._events[index]

    def events_for_student(self, student_id: str) -> Iterator[CourseEvent]:
        """Лениво выдает все события указанного студента."""
        for event in self._events:
            if event.student_id == student_id:
                yield event

    def events_by_type(self, event_type: type[CourseEvent]) -> Iterator[CourseEvent]:
        """Лениво выдает события заданного класса."""
        for event in self._events:
            if isinstance(event, event_type):
                yield event

    def summary(self) -> dict[str, Any]:
        """Возвращает агрегированную статистику без раскрытия внутреннего списка."""
        type_counts = Counter(type(ev).__name__ for ev in self._events)
        unique_students = {ev.student_id for ev in self._events}
        return {
            "total_events": len(self._events),
            "unique_students": len(unique_students),
            "by_type": dict(type_counts),
        }

    def __str__(self) -> str:
        return f"CourseJournal (событий: {len(self._events)})"

    def __repr__(self) -> str:
        return f"CourseJournal(events={self._events!r})"


def render_timeline(events: Iterable[CourseEvent]) -> str:
    """Формирует временную шкалу, вызывая describe() у каждого события."""
    return "\n".join(event.describe() for event in events)


class ScoreView:
    """Ленивое многократно итерируемое представление оценок из событий сдачи."""

    def __init__(self, events: Iterable[CourseEvent]) -> None:
        self._events = events

    def __iter__(self) -> Iterator[float]:
        for event in self._events:
            if isinstance(event, SubmissionEvent):
                yield event.score


class FilteredJournalView:
    """Ленивое многократно итерируемое представление отфильтрованных событий."""

    def __init__(
        self,
        events: Iterable[CourseEvent],
        predicate: Callable[[CourseEvent], bool],
    ) -> None:
        self._events = events
        self._predicate = predicate

    def __iter__(self) -> Iterator[CourseEvent]:
        for event in self._events:
            if self._predicate(event):
                yield event


def is_high_score_submission(event: CourseEvent) -> bool:
    """Именованный предикат: сдача работы на 90 баллов и выше."""
    return isinstance(event, SubmissionEvent) and event.score >= 90.0


if __name__ == "__main__":
    journal = CourseJournal()
    base_time = datetime(2026, 12, 10, 10, 0)

    events_data: list[CourseEvent] = [
        AttendanceEvent("st_01", "Итераторы и генераторы", True, base_time),
        AttendanceEvent("st_02", "Итераторы и генераторы", True, base_time),
        AttendanceEvent("st_03", "Итераторы и генераторы", False, base_time),
        SubmissionEvent("st_01", "lab_04", attempt=1, score=75.0, timestamp=base_time),
        CommentEvent("st_01", "Преподаватель", "Добавьте обработку StopIteration", base_time),
        SubmissionEvent("st_01", "lab_04", attempt=2, score=95.0, timestamp=base_time),
        SubmissionEvent("st_02", "lab_04", attempt=1, score=92.0, timestamp=base_time),
        DeadlineEvent("st_03", "lab_04", "2026-12-15", base_time),
        SubmissionEvent("st_03", "lab_04", attempt=1, score=84.0, timestamp=base_time),
        CommentEvent("st_02", "Преподаватель", "Отличная архитектура классов", base_time),
    ]

    for ev in events_data:
        journal.add_event(ev)

    print(journal, "| Сводка:", journal.summary())

    print("\nСобытия студента st_01:")
    print(render_timeline(journal.events_for_student("st_01")))

    print("\nТолько события сдачи работ:")
    print(render_timeline(journal.events_by_type(SubmissionEvent)))

    print("\nСрез журнала [3:6]:")
    sliced = journal[3:6]
    print(render_timeline(sliced))

    scores = ScoreView(journal)
    score_list = list(scores)
    print("\nСтатистика ScoreView (1-й обход):", score_list)
    print(
        f"Повторный обход ScoreView: среднее = {sum(scores) / len(score_list):.2f}, "
        f"максимум = {max(scores)}"
    )

    high_scores_view = FilteredJournalView(journal, is_high_score_submission)
    print("\nФильтрация (именованная функция — балл >= 90):")
    print(render_timeline(high_scores_view))
    print("Повторный обход представления (число записей):", len(list(high_scores_view)))

    st03_view = FilteredJournalView(journal, lambda e: e.student_id == "st_03")
    print("\nФильтрация (lambda — события st_03):")
    print(render_timeline(st03_view))
