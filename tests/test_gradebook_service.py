from decimal import Decimal

import pytest

from app.database import Base, engine, SessionLocal
from app.models import import_history  # noqa: F401
from app.models import gradebook as gradebook_models  # noqa: F401
from app.services.gradebook_service import (
    BulkScoreInput,
    build_score_grid,
    bulk_save_scores,
    compute_gradebook_results,
    create_assessment,
    create_gradebook,
    get_or_create_policy,
    list_recent_grade_events,
    save_score,
    update_grade_policy,
)
from app.services.school_setup_service import create_school_year, create_section, create_subject, create_term
from app.services.student_service import create_student


def setup_function():
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)


def create_gradebook_fixture(session):
    school_year = create_school_year(session, name="2026-2027", is_active=True)
    section = create_section(session, school_year_id=school_year.id, grade_level="Grade 6", name="Mabini")
    subject = create_subject(session, school_year_id=school_year.id, name="Mathematics", code="MATH")
    term = create_term(session, school_year_id=school_year.id, name="Quarter 1", order_index=1)
    student = create_student(session, section_id=section.id, lrn="123456789012", last_name="Santos", first_name="Ana")
    gradebook = create_gradebook(
        session,
        school_year_id=school_year.id,
        section_id=section.id,
        subject_id=subject.id,
        term_id=term.id,
    )
    return gradebook, student


def test_gradebook_and_assessment_can_be_created():
    with SessionLocal() as session:
        gradebook, _student = create_gradebook_fixture(session)
        assessment = create_assessment(
            session,
            gradebook_id=gradebook.id,
            title="Quiz 1",
            component="written_work",
            max_score=20,
            sort_order=1,
        )

    assert gradebook.id is not None
    assert assessment.title == "Quiz 1"
    assert assessment.max_score == Decimal("20.00")


def test_score_above_assessment_max_is_rejected():
    with SessionLocal() as session:
        gradebook, student = create_gradebook_fixture(session)
        assessment = create_assessment(
            session,
            gradebook_id=gradebook.id,
            title="Quiz 1",
            component="written_work",
            max_score=20,
        )

        with pytest.raises(ValueError, match="Score cannot exceed max score"):
            save_score(session, assessment_id=assessment.id, student_id=student.id, score=21)


def test_non_numeric_score_is_rejected_with_clear_message():
    with SessionLocal() as session:
        gradebook, student = create_gradebook_fixture(session)
        assessment = create_assessment(
            session,
            gradebook_id=gradebook.id,
            title="Quiz 1",
            component="written_work",
            max_score=20,
        )

        with pytest.raises(ValueError, match="Score must be numeric"):
            save_score(session, assessment_id=assessment.id, student_id=student.id, score="high")


def test_score_save_creates_audit_event_and_can_update_existing_score():
    with SessionLocal() as session:
        gradebook, student = create_gradebook_fixture(session)
        assessment = create_assessment(
            session,
            gradebook_id=gradebook.id,
            title="Quiz 1",
            component="written_work",
            max_score=20,
        )
        first_score = save_score(session, assessment_id=assessment.id, student_id=student.id, score=18)
        updated_score = save_score(session, assessment_id=assessment.id, student_id=student.id, score=19)
        events = session.query(gradebook_models.GradeEvent).order_by(gradebook_models.GradeEvent.id).all()

    assert first_score.id == updated_score.id
    assert updated_score.score == Decimal("19.00")
    assert [event.event_type for event in events] == ["score_saved", "score_saved"]
    assert events[0].message == "Quiz 1 score set to 18.00/20.00."
    assert events[-1].message == "Quiz 1 score changed from 18.00 to 19.00/20.00."


def test_score_grid_lists_active_students_assessments_and_existing_scores():
    with SessionLocal() as session:
        gradebook, student = create_gradebook_fixture(session)
        create_student(session, section_id=gradebook.section_id, lrn="999", last_name="Reyes", first_name="Ben")
        assessment = create_assessment(
            session,
            gradebook_id=gradebook.id,
            title="Quiz 1",
            component="written_work",
            max_score=20,
        )
        save_score(session, assessment_id=assessment.id, student_id=student.id, score=18)
        grid = build_score_grid(session, gradebook.id)

    assert [row.student.lrn for row in grid.rows] == ["999", "123456789012"]
    assert [column.title for column in grid.assessments] == ["Quiz 1"]
    assert grid.rows[1].scores[assessment.id].score == Decimal("18.00")
    assert grid.rows[0].scores[assessment.id] is None


def test_bulk_score_save_preserves_valid_cells_when_other_cells_are_invalid():
    with SessionLocal() as session:
        gradebook, student = create_gradebook_fixture(session)
        other_student = create_student(session, section_id=gradebook.section_id, lrn="999", last_name="Reyes", first_name="Ben")
        quiz = create_assessment(
            session,
            gradebook_id=gradebook.id,
            title="Quiz 1",
            component="written_work",
            max_score=20,
            sort_order=1,
        )
        activity = create_assessment(
            session,
            gradebook_id=gradebook.id,
            title="Activity 1",
            component="performance_task",
            max_score=10,
            sort_order=2,
        )
        student_id = student.id
        other_student_id = other_student.id
        quiz_id = quiz.id
        activity_id = activity.id

        result = bulk_save_scores(
            session,
            gradebook_id=gradebook.id,
            cells=[
                BulkScoreInput(row=0, col=0, student_id=student_id, assessment_id=quiz_id, score="18"),
                BulkScoreInput(row=0, col=1, student_id=student_id, assessment_id=activity_id, score="11"),
                BulkScoreInput(row=1, col=0, student_id=other_student_id, assessment_id=quiz_id, score="text"),
                BulkScoreInput(row=1, col=1, student_id=other_student_id, assessment_id=activity_id, score="8"),
            ],
        )
        scores = session.query(gradebook_models.Score).order_by(gradebook_models.Score.student_id, gradebook_models.Score.assessment_id).all()
        events = session.query(gradebook_models.GradeEvent).order_by(gradebook_models.GradeEvent.id).all()

    assert result.accepted == 2
    assert result.rejected == 2
    assert result.unchanged == 0
    assert [(error.row, error.col, error.message) for error in result.errors] == [
        (0, 1, "Score cannot exceed max score."),
        (1, 0, "Score must be numeric."),
    ]
    assert [(score.student_id, score.assessment_id, score.score) for score in scores] == [
        (student_id, quiz_id, Decimal("18.00")),
        (other_student_id, activity_id, Decimal("8.00")),
    ]
    assert [event.event_type for event in events] == ["score_saved", "score_saved", "bulk_paste"]
    assert events[-1].message == "Bulk paste completed: 2 saved, 0 unchanged, 2 rejected."


def test_default_policy_is_created_for_gradebook():
    with SessionLocal() as session:
        gradebook, _student = create_gradebook_fixture(session)
        policy = get_or_create_policy(session, gradebook.id)

    assert policy.name == "Default grade policy"
    assert policy.written_work_weight == Decimal("30.00")
    assert policy.performance_task_weight == Decimal("50.00")
    assert policy.quarterly_assessment_weight == Decimal("20.00")


def test_policy_weights_must_total_one_hundred():
    with SessionLocal() as session:
        gradebook, _student = create_gradebook_fixture(session)

        with pytest.raises(ValueError, match="Policy weights must total 100"):
            update_grade_policy(
                session,
                gradebook.id,
                name="Invalid policy",
                written_work_weight=30,
                performance_task_weight=30,
                quarterly_assessment_weight=30,
            )


def test_computed_grades_use_policy_weights_and_need_complete_scores():
    with SessionLocal() as session:
        gradebook, student = create_gradebook_fixture(session)
        other_student = create_student(session, section_id=gradebook.section_id, lrn="999", last_name="Reyes", first_name="Ben")
        quiz = create_assessment(session, gradebook_id=gradebook.id, title="Quiz 1", component="written_work", max_score=20)
        task = create_assessment(session, gradebook_id=gradebook.id, title="Task 1", component="performance_task", max_score=10)
        exam = create_assessment(session, gradebook_id=gradebook.id, title="Exam 1", component="quarterly_assessment", max_score=50)
        save_score(session, assessment_id=quiz.id, student_id=student.id, score=18)
        save_score(session, assessment_id=task.id, student_id=student.id, score=8)
        save_score(session, assessment_id=exam.id, student_id=student.id, score=45)
        save_score(session, assessment_id=quiz.id, student_id=other_student.id, score=20)
        results = compute_gradebook_results(session, gradebook.id)

    assert results.policy.name == "Default grade policy"
    assert results.by_student_id[student.id].term_grade == Decimal("85.00")
    assert results.by_student_id[student.id].status == "Computed"
    assert results.by_student_id[other_student.id].term_grade is None
    assert results.by_student_id[other_student.id].status == "Needs scores"


def test_policy_update_records_audit_event_and_recent_events_are_listed():
    with SessionLocal() as session:
        gradebook, _student = create_gradebook_fixture(session)
        update_grade_policy(
            session,
            gradebook.id,
            name="Math 30-50-20",
            written_work_weight=30,
            performance_task_weight=50,
            quarterly_assessment_weight=20,
        )
        events = list_recent_grade_events(session, gradebook.id)

    assert events[0].event_type == "policy_updated"
    assert events[0].message == "Policy updated to Math 30-50-20: WW 30.00%, PT 50.00%, QA 20.00%."
