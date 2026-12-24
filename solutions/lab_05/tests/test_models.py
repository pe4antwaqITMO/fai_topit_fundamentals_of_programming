from datetime import date

import pytest

from course_tracker.exceptions import ValidationError
from course_tracker.models import LaboratoryWork, Student, Submission


def test_student_is_created():
    student = Student("s001", "Анна Смирнова", "P3120")

    assert student.student_id == "s001"
    assert student.full_name == "Анна Смирнова"
    assert student.group == "P3120"
    assert student.active is True


@pytest.mark.parametrize(
    ("student_id", "full_name"),
    [
        ("", "Анна Смирнова"),
        ("s 01", "Анна Смирнова"),
        ("s001", "   "),
    ],
)
def test_student_rejects_empty_id_or_name(student_id, full_name):
    with pytest.raises(ValidationError):
        Student(student_id, full_name, "P3120")


def test_lab_is_created_with_normalized_unique_tags():
    lab = LaboratoryWork(
        laboratory_id="lab_01",
        title="Базовые типы",
        max_score=100,
        due_date=date(2026, 10, 15),
        tags=["Python", "types", "python"],
    )

    assert lab.laboratory_id == "lab_01"
    assert lab.max_score == pytest.approx(100.0)
    assert lab.tags == frozenset({"python", "types"})


def test_submission_rejects_out_of_range_score():
    with pytest.raises(ValidationError):
        Submission(student_id="s001", laboratory_id="lab_01", attempt=1, score=101, max_score=100)

    with pytest.raises(ValidationError):
        Submission(student_id="s001", laboratory_id="lab_01", attempt=1, score=-1, max_score=100)
