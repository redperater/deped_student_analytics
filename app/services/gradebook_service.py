from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal, InvalidOperation

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.gradebook import Assessment, GradeEvent, GradePolicy, Gradebook, Score
from app.models.school_setup import SchoolYear, Section, Subject, Term
from app.models.student import Student
from app.services.student_service import clean_text


VALID_ASSESSMENT_COMPONENTS = {"written_work", "performance_task", "quarterly_assessment", "other"}


@dataclass
class ScoreGridRow:
    student: Student
    scores: dict[int, Score | None]


@dataclass
class ScoreGrid:
    gradebook: Gradebook
    assessments: list[Assessment]
    rows: list[ScoreGridRow]
    policy: GradePolicy | None = None
    computed_by_student_id: dict[int, ComputedGrade] | None = None


@dataclass
class ComputedGrade:
    student_id: int
    term_grade: Decimal | None
    status: str
    component_percentages: dict[str, Decimal | None]


@dataclass
class GradebookResults:
    policy: GradePolicy
    by_student_id: dict[int, ComputedGrade]


@dataclass
class BulkScoreInput:
    row: int
    col: int
    student_id: int
    assessment_id: int
    score: str


@dataclass
class BulkScoreError:
    row: int
    col: int
    student_id: int
    assessment_id: int
    message: str


@dataclass
class BulkScoreResult:
    accepted: int = 0
    rejected: int = 0
    unchanged: int = 0
    errors: list[BulkScoreError] | None = None

    def __post_init__(self) -> None:
        if self.errors is None:
            self.errors = []


def create_gradebook(
    session: Session,
    *,
    school_year_id: int,
    section_id: int,
    subject_id: int,
    term_id: int,
) -> Gradebook:
    school_year = session.get(SchoolYear, school_year_id)
    section = session.get(Section, section_id)
    subject = session.get(Subject, subject_id)
    term = session.get(Term, term_id)

    if school_year is None or school_year.is_archived:
        raise ValueError("School year was not found.")
    if section is None or section.is_archived:
        raise ValueError("Section was not found.")
    if subject is None or subject.is_archived:
        raise ValueError("Subject was not found.")
    if term is None or term.is_archived:
        raise ValueError("Term was not found.")
    if section.school_year_id != school_year_id or subject.school_year_id != school_year_id or term.school_year_id != school_year_id:
        raise ValueError("Gradebook setup must belong to the same school year.")

    gradebook = Gradebook(
        school_year_id=school_year_id,
        section_id=section_id,
        subject_id=subject_id,
        term_id=term_id,
        status="Open",
    )
    session.add(gradebook)
    session.commit()
    session.refresh(gradebook)
    get_or_create_policy(session, gradebook.id)
    return gradebook


def create_assessment(
    session: Session,
    *,
    gradebook_id: int,
    title: str,
    component: str,
    max_score: Decimal | float | int,
    sort_order: int = 1,
) -> Assessment:
    gradebook = session.get(Gradebook, gradebook_id)
    if gradebook is None:
        raise ValueError("Gradebook was not found.")

    title = clean_text(title)
    component = clean_text(component)
    max_score_value = Decimal(str(max_score)).quantize(Decimal("0.01"))
    if not title:
        raise ValueError("Assessment title is required.")
    if component not in VALID_ASSESSMENT_COMPONENTS:
        raise ValueError("Assessment component is invalid.")
    if max_score_value <= 0:
        raise ValueError("Max score must be greater than zero.")
    if sort_order < 1:
        raise ValueError("Sort order must be 1 or greater.")

    assessment = Assessment(
        gradebook_id=gradebook_id,
        title=title,
        component=component,
        max_score=max_score_value,
        sort_order=sort_order,
    )
    session.add(assessment)
    session.commit()
    session.refresh(assessment)
    return assessment


def save_score(
    session: Session,
    *,
    assessment_id: int,
    student_id: int,
    score: Decimal | float | int | None,
) -> Score:
    assessment = session.get(Assessment, assessment_id)
    if assessment is None:
        raise ValueError("Assessment was not found.")
    if assessment.is_locked:
        raise ValueError("Assessment is locked.")

    gradebook = session.get(Gradebook, assessment.gradebook_id)
    student = session.get(Student, student_id)
    if gradebook is None:
        raise ValueError("Gradebook was not found.")
    if student is None or student.is_archived:
        raise ValueError("Student was not found.")
    if student.section_id != gradebook.section_id:
        raise ValueError("Student does not belong to this gradebook section.")

    try:
        score_value = Decimal(str(score)).quantize(Decimal("0.01")) if score not in (None, "") else None
    except (InvalidOperation, ValueError):
        raise ValueError("Score must be numeric.") from None
    if score_value is not None and score_value < 0:
        raise ValueError("Score cannot be negative.")
    if score_value is not None and score_value > assessment.max_score:
        raise ValueError("Score cannot exceed max score.")

    score_record = session.scalar(
        select(Score).where(Score.assessment_id == assessment_id, Score.student_id == student_id)
    )
    previous_score = score_record.score if score_record is not None else None
    if score_record is None:
        score_record = Score(assessment_id=assessment_id, student_id=student_id)
        session.add(score_record)
    score_record.score = score_value
    score_record.status = "valid" if score_value is not None else "missing"

    display_score = f"{score_value:.2f}" if score_value is not None else "missing"
    event = GradeEvent(
        gradebook_id=gradebook.id,
        assessment_id=assessment.id,
        student_id=student.id,
        event_type="score_saved",
        message=_score_event_message(assessment.title, assessment.max_score, previous_score, score_value, display_score),
    )
    session.add(event)
    session.commit()
    session.refresh(score_record)
    return score_record


def bulk_save_scores(session: Session, *, gradebook_id: int, cells: list[BulkScoreInput]) -> BulkScoreResult:
    gradebook = session.get(Gradebook, gradebook_id)
    if gradebook is None:
        raise ValueError("Gradebook was not found.")

    result = BulkScoreResult()
    for cell in cells:
        try:
            assessment = session.get(Assessment, cell.assessment_id)
            if assessment is None or assessment.gradebook_id != gradebook_id:
                raise ValueError("Assessment was not found.")
            student = session.get(Student, cell.student_id)
            if student is None or student.section_id != gradebook.section_id or student.is_archived:
                raise ValueError("Student was not found.")

            existing = session.scalar(
                select(Score).where(Score.assessment_id == cell.assessment_id, Score.student_id == cell.student_id)
            )
            normalized = _parse_score_value(cell.score)
            if existing is not None and existing.score == normalized:
                result.unchanged += 1
                continue

            save_score(session, assessment_id=cell.assessment_id, student_id=cell.student_id, score=cell.score)
            result.accepted += 1
        except Exception as exc:
            session.rollback()
            result.rejected += 1
            result.errors.append(
                BulkScoreError(
                    row=cell.row,
                    col=cell.col,
                    student_id=cell.student_id,
                    assessment_id=cell.assessment_id,
                    message=str(exc),
                )
            )
    if cells:
        session.add(
            GradeEvent(
                gradebook_id=gradebook_id,
                event_type="bulk_paste",
                message=f"Bulk paste completed: {result.accepted} saved, {result.unchanged} unchanged, {result.rejected} rejected.",
            )
        )
        session.commit()
    return result


def get_or_create_policy(session: Session, gradebook_id: int) -> GradePolicy:
    gradebook = session.get(Gradebook, gradebook_id)
    if gradebook is None:
        raise ValueError("Gradebook was not found.")
    policy = session.scalar(select(GradePolicy).where(GradePolicy.gradebook_id == gradebook_id))
    if policy is None:
        policy = GradePolicy(gradebook_id=gradebook_id, name="Default grade policy")
        session.add(policy)
        session.commit()
        session.refresh(policy)
    return policy


def update_grade_policy(
    session: Session,
    gradebook_id: int,
    *,
    name: str,
    written_work_weight: Decimal | float | int,
    performance_task_weight: Decimal | float | int,
    quarterly_assessment_weight: Decimal | float | int,
) -> GradePolicy:
    policy = get_or_create_policy(session, gradebook_id)
    name = clean_text(name) or "Grade policy"
    written_weight = _parse_weight(written_work_weight)
    performance_weight = _parse_weight(performance_task_weight)
    quarterly_weight = _parse_weight(quarterly_assessment_weight)
    if written_weight + performance_weight + quarterly_weight != Decimal("100.00"):
        raise ValueError("Policy weights must total 100.")

    policy.name = name
    policy.written_work_weight = written_weight
    policy.performance_task_weight = performance_weight
    policy.quarterly_assessment_weight = quarterly_weight
    session.add(
        GradeEvent(
            gradebook_id=gradebook_id,
            event_type="policy_updated",
            message=(
                f"Policy updated to {policy.name}: "
                f"WW {policy.written_work_weight:.2f}%, "
                f"PT {policy.performance_task_weight:.2f}%, "
                f"QA {policy.quarterly_assessment_weight:.2f}%."
            ),
        )
    )
    session.commit()
    session.refresh(policy)
    return policy


def list_gradebooks(session: Session) -> list[Gradebook]:
    return list(
        session.scalars(
            select(Gradebook)
            .join(Section, Gradebook.section_id == Section.id)
            .join(Subject, Gradebook.subject_id == Subject.id)
            .join(Term, Gradebook.term_id == Term.id)
            .order_by(Section.grade_level, Section.name, Subject.name, Term.order_index)
        )
    )


def list_assessments(session: Session, gradebook_id: int) -> list[Assessment]:
    return list(
        session.scalars(
            select(Assessment).where(Assessment.gradebook_id == gradebook_id).order_by(Assessment.sort_order, Assessment.id)
        )
    )


def build_score_grid(session: Session, gradebook_id: int) -> ScoreGrid:
    gradebook = session.get(Gradebook, gradebook_id)
    if gradebook is None:
        raise ValueError("Gradebook was not found.")

    assessments = list_assessments(session, gradebook_id)
    students = list(
        session.scalars(
            select(Student)
            .where(Student.section_id == gradebook.section_id, Student.archived_at.is_(None))
            .order_by(Student.last_name, Student.first_name)
        )
    )
    assessment_ids = [assessment.id for assessment in assessments]
    scores: dict[tuple[int, int], Score] = {}
    if assessment_ids and students:
        student_ids = [student.id for student in students]
        for score in session.scalars(
            select(Score).where(Score.assessment_id.in_(assessment_ids), Score.student_id.in_(student_ids))
        ):
            scores[(score.student_id, score.assessment_id)] = score

    rows = [
        ScoreGridRow(
            student=student,
            scores={assessment.id: scores.get((student.id, assessment.id)) for assessment in assessments},
        )
        for student in students
    ]
    results = compute_gradebook_results(session, gradebook_id)
    return ScoreGrid(
        gradebook=gradebook,
        assessments=assessments,
        rows=rows,
        policy=results.policy,
        computed_by_student_id=results.by_student_id,
    )


def compute_gradebook_results(session: Session, gradebook_id: int) -> GradebookResults:
    gradebook = session.get(Gradebook, gradebook_id)
    if gradebook is None:
        raise ValueError("Gradebook was not found.")
    policy = get_or_create_policy(session, gradebook_id)
    assessments = list_assessments(session, gradebook_id)
    students = list(
        session.scalars(
            select(Student)
            .where(Student.section_id == gradebook.section_id, Student.archived_at.is_(None))
            .order_by(Student.last_name, Student.first_name)
        )
    )
    scores = {
        (score.student_id, score.assessment_id): score
        for score in session.scalars(
            select(Score).where(Score.assessment_id.in_([assessment.id for assessment in assessments] or [-1]))
        )
    }
    weights = {
        "written_work": policy.written_work_weight,
        "performance_task": policy.performance_task_weight,
        "quarterly_assessment": policy.quarterly_assessment_weight,
    }
    by_student_id: dict[int, ComputedGrade] = {}
    for student in students:
        status = "Computed"
        component_percentages: dict[str, Decimal | None] = {}
        weighted_total = Decimal("0.00")
        for component, weight in weights.items():
            component_assessments = [assessment for assessment in assessments if assessment.component == component]
            if not component_assessments:
                component_percentages[component] = None
                continue
            score_total = Decimal("0.00")
            max_total = Decimal("0.00")
            for assessment in component_assessments:
                score = scores.get((student.id, assessment.id))
                if score is None or score.score is None:
                    status = "Needs scores"
                else:
                    score_total += score.score
                max_total += assessment.max_score
            percentage = ((score_total / max_total) * Decimal("100")).quantize(Decimal("0.01")) if max_total else None
            component_percentages[component] = percentage
            weighted_total += ((percentage or Decimal("0.00")) * weight / Decimal("100")).quantize(Decimal("0.01"))
        term_grade = weighted_total.quantize(Decimal("0.01")) if status == "Computed" else None
        by_student_id[student.id] = ComputedGrade(
            student_id=student.id,
            term_grade=term_grade,
            status=status,
            component_percentages=component_percentages,
        )
    return GradebookResults(policy=policy, by_student_id=by_student_id)


def list_recent_grade_events(session: Session, gradebook_id: int, *, limit: int = 10) -> list[GradeEvent]:
    return list(
        session.scalars(
            select(GradeEvent)
            .where(GradeEvent.gradebook_id == gradebook_id)
            .order_by(GradeEvent.created_at.desc(), GradeEvent.id.desc())
            .limit(limit)
        )
    )


def _parse_score_value(score: Decimal | float | int | str | None) -> Decimal | None:
    try:
        return Decimal(str(score)).quantize(Decimal("0.01")) if score not in (None, "") else None
    except (InvalidOperation, ValueError):
        raise ValueError("Score must be numeric.") from None


def _parse_weight(value: Decimal | float | int) -> Decimal:
    try:
        parsed = Decimal(str(value)).quantize(Decimal("0.01"))
    except (InvalidOperation, ValueError):
        raise ValueError("Policy weights must be numeric.") from None
    if parsed < 0:
        raise ValueError("Policy weights cannot be negative.")
    return parsed


def _score_event_message(
    assessment_title: str,
    max_score: Decimal,
    previous_score: Decimal | None,
    new_score: Decimal | None,
    display_score: str,
) -> str:
    if previous_score is None and new_score is None:
        return f"{assessment_title} score left missing."
    if previous_score is None:
        return f"{assessment_title} score set to {display_score}/{max_score:.2f}."
    if new_score is None:
        return f"{assessment_title} score cleared from {previous_score:.2f}."
    return f"{assessment_title} score changed from {previous_score:.2f} to {display_score}/{max_score:.2f}."
