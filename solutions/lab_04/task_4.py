from dataclasses import dataclass
from typing import Iterator


@dataclass(frozen=True, order=True)
class Submission:
    """Модель одной попытки сдачи лабораторной работы."""

    student_id: str
    laboratory_id: str
    attempt: int
    score: float
    comment: str = ""

    def __post_init__(self) -> None:
        if not self.student_id or not self.student_id.strip():
            raise ValueError("Идентификатор студента не может быть пустым.")
        if not self.laboratory_id or not self.laboratory_id.strip():
            raise ValueError("Идентификатор лабораторной работы не может быть пустым.")
        if self.attempt <= 0:
            raise ValueError("Номер попытки должен быть положительным числом.")
        if not (0.0 <= self.score <= 100.0):
            raise ValueError("Оценка (score) должна находиться в диапазоне от 0 до 100.")


class Student:
    """Модель студента, владеющая его попытками сдачи работ."""

    def __init__(self, student_id: str, name: str) -> None:
        if not self.is_valid_id(student_id):
            raise ValueError(f"Некорректный идентификатор студента: {student_id!r}")
        if not name or not name.strip():
            raise ValueError("Имя студента не может быть пустым.")
        self.student_id = student_id.strip()
        self.name = name.strip()
        self._submissions: list[Submission] = []

    @staticmethod
    def is_valid_id(student_id: str) -> bool:
        """Проверяет корректность формата идентификатора студента."""
        cleaned = student_id.strip()
        return len(cleaned) >= 3 and all(ch.isalnum() or ch in "-_" for ch in cleaned)

    @classmethod
    def from_full_name(cls, student_id: str, full_name: str) -> "Student":
        """Альтернативный конструктор, нормализующий полное имя."""
        normalized = " ".join(part.capitalize() for part in full_name.split())
        return cls(student_id=student_id, name=normalized)

    def add_submission(self, submission: Submission) -> None:
        """Добавляет работу в список сдач студента."""
        if submission.student_id != self.student_id:
            raise ValueError("Идентификатор студента в работе не совпадает с текущим студентом.")
        self._submissions.append(submission)

    @property
    def submissions(self) -> tuple[Submission, ...]:
        """Возвращает защищенную от изменений копию списка сдач."""
        return tuple(self._submissions)

    @property
    def average_score(self) -> float:
        """Вычисляет средний балл по лучшим попыткам каждой лабораторной работы."""
        if not self._submissions:
            return 0.0
        lab_ids = {sub.laboratory_id for sub in self._submissions}
        best_scores = [
            score for lab in lab_ids if (score := self.best_score(lab)) is not None
        ]
        return sum(best_scores) / len(best_scores)

    def best_score(self, laboratory_id: str) -> float | None:
        """Возвращает максимальный балл студента по указанной лабораторной работе."""
        scores = [
            sub.score for sub in self._submissions if sub.laboratory_id == laboratory_id
        ]
        return max(scores) if scores else None

    def sorted_submissions(self) -> list[Submission]:
        """Возвращает новый список работ, отсортированный по попытке и баллу."""
        return sorted(self._submissions, key=lambda s: (s.attempt, s.score))

    def __len__(self) -> int:
        return len(self._submissions)

    def __iter__(self) -> Iterator[Submission]:
        return iter(self._submissions)

    def __str__(self) -> str:
        return f"Студент {self.name} (ID: {self.student_id}, средний балл: {self.average_score:.1f})"

    def __repr__(self) -> str:
        return f"Student(student_id={self.student_id!r}, name={self.name!r})"


class Course:
    """Учебный курс, управляющий студентами и приемом лабораторных работ."""

    def __init__(self, title: str) -> None:
        if not title or not title.strip():
            raise ValueError("Название курса не может быть пустым.")
        self.title = title.strip()
        self._students: dict[str, Student] = {}

    def add_student(self, student: Student) -> None:
        """Регистрирует студента на курсе."""
        if student.student_id in self._students:
            raise ValueError(f"Студент с ID {student.student_id!r} уже зарегистрирован.")
        self._students[student.student_id] = student

    def get_student(self, student_id: str) -> Student:
        """Возвращает объект студента по его идентификатору."""
        if student_id not in self._students:
            raise KeyError(f"Студент с ID {student_id!r} не найден на курсе.")
        return self._students[student_id]

    def submit(self, submission: Submission) -> None:
        """Регистрирует сдачу работы соответствующего студента."""
        student = self.get_student(submission.student_id)
        student.add_submission(submission)

    def top_students(self, limit: int = 3) -> list[Student]:
        """Возвращает список лучших студентов курса по среднему баллу."""
        return sorted(
            self._students.values(), key=lambda st: st.average_score, reverse=True
        )[:limit]

    def __contains__(self, student_id: object) -> bool:
        return isinstance(student_id, str) and student_id in self._students

    def __len__(self) -> int:
        return len(self._students)

    def __iter__(self) -> Iterator[Student]:
        return iter(self._students.values())


if __name__ == "__main__":
    course = Course("Программирование на Python")

    s1 = Student.from_full_name("st_01", "иванов алексей")
    s2 = Student("st_02", "Смирнова Мария")
    s3 = Student("st_03", "Петров Дмитрий")

    course.add_student(s1)
    course.add_student(s2)
    course.add_student(s3)

    sub1 = Submission("st_01", "lab_01", attempt=2, score=90.0, comment="Исправлено")
    sub2 = Submission("st_01", "lab_01", attempt=1, score=72.0, comment="Доработать")
    sub3 = Submission("st_02", "lab_01", attempt=1, score=98.0, comment="Отлично")
    sub4 = Submission("st_03", "lab_01", attempt=1, score=84.0)

    course.submit(sub1)
    course.submit(sub2)
    course.submit(sub3)
    course.submit(sub4)

    print("Количество студентов на курсе:", len(course))
    print("'st_01' in course:", "st_01" in course)
    print("Попыток у st_01:", len(s1))
    print("Лучший балл st_01 по lab_01:", s1.best_score("lab_01"))
    print("Отсортированные сдачи st_01:", s1.sorted_submissions())
    print("Исходный порядок сдач st_01:", s1.submissions)

    print("\nТоп студентов курса:")
    for st in course.top_students(limit=3):
        print(" -", st)
