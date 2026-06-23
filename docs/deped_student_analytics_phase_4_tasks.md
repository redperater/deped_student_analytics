# DepEd Student Analytics - Phase 4 Tasks

## Goal

Build the first attendance and reporting foundation so teachers can mark daily attendance quickly, see same-day signals, and prepare reliable data for later learner reports.

## Current Progress

Status: 60%

Completed:
- Added normalized attendance records with one student/date record per learner.
- Added attendance service behavior for create/update, roster building, and daily summaries.
- Added `/attendance` page with section/date filters, summary cards, roster status controls, and optional remarks.
- Connected Attendance in the main navigation.
- Added tests for attendance behavior and route registration.
- Added date-range attendance report calculations for section and learner summaries.
- Added `/reports` page with section/date range filters, summary cards, and learner attendance rates.
- Connected Reports in the main navigation.

Next:
- Add dashboard attendance snapshot for the active school year.
- Add absence patterns and learner-risk flags after enough data exists.
- Add export support for attendance reports.
- Revisit `data-analytics:design-kpis` before finalizing learner-risk thresholds.

## Attendance Policy Notes

Daily attendance rate currently counts `Present` and `Late` as attended, divided by marked learners. `Absent` and `Excused` remain visible as separate counts. This avoids hiding absences while still reflecting learners who arrived and were in class.

Date-range reports use the same attended definition and keep `Excused` visible as a guardrail count. Learner rows show unmarked days only across dates that have at least one attendance record in the selected section.
