import pytest

from course_tracker.exceptions import DuplicateEntityError
from course_tracker.service import CourseTrackerService


def test_duplicate_student_id_is_rejected():
    service = CourseTrackerService()
    service.add_student("s001", "Анна Смирнова", "P3120")

    with pytest.raises(DuplicateEntityError):
        service.add_student("s001", "Иван Петров", "P3120")


def test_multiple_attempts_and_best_score():
    service = CourseTrackerService()
    service.add_student("s001", "Анна Смирнова", "P3120")
    service.add_lab("lab_01", "Базовые типы", 100, "2026-10-15", ["python"])

    first = service.submit("s001", "lab_01", 72.5, "Первая")
    second = service.submit("s001", "lab_01", 91.0, "Вторая")

    assert first.attempt == 1
    assert second.attempt == 2
    assert service.get_best_score("s001", "lab_01") == pytest.approx(91.0)


def test_student_average_score():
    service = CourseTrackerService()
    service.add_student("s001", "Анна Смирнова", "P3120")
    service.add_lab("lab_01", "Базовые типы", 100, "2026-10-15", ["python"])

    service.submit("s001", "lab_01", 80.0)
    service.submit("s001", "lab_01", 90.0)

    assert service.get_average_score("s001") == pytest.approx(85.0)


def test_missing_labs_and_independent_iteration():
    service = CourseTrackerService()
    service.add_student("s001", "Анна Смирнова", "P3120")
    service.add_lab("lab_01", "Базовые типы", 100, "2026-10-15", ["python"])
    service.add_lab("lab_02", "Коллекции", 100, "2026-10-22", ["python"])

    service.submit("s001", "lab_01", 88.0)
    service.update_submission_status("s001", "lab_01", 1, "accepted")

    missing = service.get_missing_labs("s001")
    assert [lab.laboratory_id for lab in missing] == ["lab_02"]
    assert "s001" in service
    assert len(service) == 1
    assert [s.student_id for s in service] == ["s001"]
