# DepEd Student Analytics Memory

Read this file first after restarting Codex.

## Current State

- Overall MVP completion estimate: 70%.
- Phase 1: Complete.
- Phase 2: Complete.
- Phase 3: Complete and polished.
- Phase 4: 60% complete.
- Current continuation point: add dashboard attendance snapshot.

## Project Goal

Build an offline-first local teacher workspace for DepEd student analytics that is:
- easy to use
- modern
- comfortable
- aesthetic
- effective

## Source Of Truth

Detailed project memory:
- `docs/project_memory.md`

Current phase tracker:
- `docs/deped_student_analytics_phase_4_tasks.md`

## Architecture Snapshot

- FastAPI local web app.
- SQLite database with SQLAlchemy ORM.
- Jinja templates.
- Static CSS and vanilla JavaScript.
- Pytest test suite.

Important folders:
- `app/models/`: database models.
- `app/services/`: business logic and calculations.
- `app/routes/`: FastAPI routes.
- `app/templates/`: Jinja UI.
- `app/static/`: CSS and JavaScript.
- `tests/`: automated tests.
- `docs/`: memory, phase notes, and future ADRs.

## Latest Verification

Latest full test result:
- `44 passed`

Use bundled Python when shell PATH is missing Python or pytest:

```powershell
& 'C:\Users\miner\.cache\codex-runtimes\codex-primary-runtime\dependencies\python\python.exe' -m pytest
```

## Next Tasks

1. Add dashboard attendance snapshot.
2. Add attendance report export.
3. Add learner-risk flags after KPI thresholds are decided.
4. Prepare backup/settings foundation.

## Working Rules

- Keep teacher workflows calm, direct, and scannable.
- Keep calculations in `app/services/`.
- Use `apply_patch` for manual edits.
- Run tests after behavior changes.
- Update this file and `docs/project_memory.md` after meaningful progress.
