# DepEd Student Analytics - Project Memory

Last updated: 2026-06-23

## Product Goal

Build an offline-first local teacher workspace for DepEd student analytics that is easy to use, modern, comfortable, aesthetic, and effective.

Primary user: classroom teachers who need fast setup, roster import, grade entry, attendance tracking, and simple reports without technical friction.

## Current Completion

Overall MVP completion estimate: 70%

Phase status:
- Phase 1: Complete.
- Phase 2: Complete.
- Phase 3: Complete and polished.
- Phase 4: 60% complete.

Current continuation point:
- Continue Phase 4 with dashboard attendance snapshot.
- Then add attendance report export.
- Then add learner-risk flags after KPI thresholds are decided.

## Active Architecture

Application path:
- `C:\Users\miner\Documents\Deped DLL\deped_student_analytics`

Stack:
- FastAPI local web app.
- SQLite database with SQLAlchemy ORM.
- Jinja templates.
- Static CSS and vanilla JavaScript.
- Pytest test suite.

Core structure:
- `app/main.py`: app factory, route registration, static mount.
- `app/database.py`: engine, session factory, startup table creation.
- `app/models/`: SQLAlchemy models.
- `app/services/`: business logic and calculations.
- `app/routes/`: FastAPI route handlers.
- `app/templates/`: Jinja pages.
- `app/static/css/app.css`: design system and page styling.
- `tests/`: service and smoke tests.
- `docs/`: phase trackers and project memory.

Design principles:
- Keep teacher workflows calm and direct.
- Prefer real functional screens over marketing-style pages.
- Use accessible native form controls where possible.
- Keep data logic in services so routes and templates stay simple.
- Add tests for new behavior before or alongside implementation.
- Keep local/offline reliability as a core constraint.

## Implemented Features

Setup:
- School year, section, subject, and term setup.
- Active school year support.

Students:
- Student model with LRN, name fields, sex, birthdate, grade level, enrollment status, height, weight, BMI, address, guardian, and notes.
- Student roster page.
- Excel roster template generation.
- Roster import and preview workflow.

Gradebook:
- Gradebook creation by school year, section, subject, and term.
- Assessment columns by component.
- Score entry with validation.
- Spreadsheet-like score grid with keyboard navigation and paste support.
- Grade policy weights.
- Computed grade results.
- Grade audit events and recent activity.

Attendance:
- Attendance records with one student/date record per learner.
- Statuses: `Present`, `Absent`, `Late`, `Excused`.
- `/attendance` page with section/date filter, roster marking, summary cards, and remarks.
- Daily attendance rate counts `Present` + `Late` as attended, divided by marked learners.

Reports:
- `/reports` page with section/date range filter.
- Date-range attendance summary cards.
- Learner attendance table with rate, present, late, absent, excused, and unmarked counts.
- Range report uses the same attended definition as daily attendance.

## Testing Status

Latest verified command:

```powershell
& 'C:\Users\miner\.cache\codex-runtimes\codex-primary-runtime\dependencies\python\python.exe' -m pytest
```

Latest result:
- `44 passed`

Additional verification:
- `python -m compileall app` passed.
- `/attendance` runtime smoke returned `200`.
- `/reports` runtime smoke returned `200`.

## Installed / Useful Skills

Core installed skills used for this project:
- `frontend-ui-engineering`
- `backend-development`
- `database-design`
- `test-driven-development`
- `documentation-and-adrs`
- `planning-and-task-breakdown`
- `spreadsheet-gradebook-engineering`
- `data-analytics:design-kpis`
- `memory-bank`

Memory note:
- `memory-bank` was installed to `C:\Users\miner\.agents\skills\memory-bank`.
- Restart Codex to make newly installed skills appear in the active skill list.
- This file is the repo-owned fallback memory and should be updated after meaningful phase progress.

## Architecture Decisions

Local-first:
- Use SQLite and local files so the app works offline and remains simple for a teacher machine.

Service layer:
- Keep calculations and validation in `app/services/`.
- Routes should mostly collect inputs, call services, and render/redirect.

Attendance KPI:
- Attendance rate is `Present + Late` divided by marked learners.
- `Absent`, `Excused`, and `Unmarked` remain visible to avoid hiding quality or completeness issues.

Spreadsheet behavior:
- Gradebook entry should feel spreadsheet-like for teacher speed.
- Support keyboard movement, paste, validation, and clear feedback.

Documentation memory:
- Use this file for progress, goals, architecture, and continuation state.
- Use phase files for detailed task status.
- Write ADRs in `docs/decisions/` when a decision is expensive to reverse.

## Next Tasks

1. Add dashboard attendance snapshot:
   - active/recent attendance rate
   - absent count
   - unmarked count
   - link to Attendance and Reports

2. Add attendance report export:
   - likely CSV first
   - later XLSX if useful for teachers

3. Add learner-risk flags:
   - decide thresholds with KPI skill before implementation
   - keep flags explanatory, not punitive

4. Prepare backup/settings foundation:
   - local data path visibility
   - backup/export path
   - restore strategy

## Important Constraints

- Do not revert user changes.
- Use `apply_patch` for manual edits.
- Use bundled Python when PATH does not expose `pytest` or `python`.
- Use bundled Git when PATH does not expose `git`.
- Run tests after behavior changes.
- Keep UI clean, scannable, and comfortable.
