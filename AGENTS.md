# Repository Guidelines

## Project Structure & Module Organization

CampusFlow is a learning project built with Django, Django REST Framework, React, and Vite. `config/` holds backend settings and routing; `accounts/`, `courses/`, and `assignments/` hold domain code, migrations, and tests. Frontend code is in `frontend/src/` (pages, components, hooks, context, and API services); assets are in `frontend/public/` and `frontend/src/assets/`. `manage.py` is the Django entry point.

## Build, Test, and Development Commands

- `python -m pip install -r requirements.txt` installs backend dependencies.
- `python manage.py migrate` applies migrations; run after model changes.
- `python manage.py runserver` starts the backend server; `python manage.py test` runs Django tests.
- `cd frontend && npm install` installs frontend dependencies.
- `cd frontend && npm run dev` starts the Vite development server.
- `cd frontend && npm run build` creates a production bundle in `frontend/dist/`.
- `cd frontend && npm run lint` runs ESLint on frontend source.

## Coding Style & Naming Conventions

Use four spaces in Python and two spaces in JavaScript. Name Python modules/functions in `snake_case`, React components in `PascalCase`, and hooks with the `use` prefix (for example, `useCourses.js`). Keep serializers, permissions, and views in their app modules. Create schema changes through Django migrations. Run ESLint for frontend changes.

## Testing Guidelines

Use Django’s test runner. Existing tests use `tests.py` and app-level `tests/` directories; name test methods `test_<behavior>` and cover permissions and expected API responses when changing endpoints. After changes, run `python manage.py test` for backend work and `npm run lint` plus `npm run build` in `frontend/` for frontend work. The frontend has no configured test runner.

## Commit & Pull Request Guidelines

Recent commits use Conventional Commit-style subjects, such as `feat: add course materials API with access controls`. Use `type: concise summary` (for example, `fix: validate enrollment access`). PRs should explain the change, link issues, list setup steps, include UI screenshots, and note commands run.

## Security & Configuration

Set `DJANGO_SECRET_KEY` through local environment configuration; never expose secrets or read `.env` contents. Keep uploaded media and local database files out of commits unless they are intentional fixtures or artifacts.

## Working Principles

- Inspect existing code and preserve the project’s architecture and conventions before proposing or making changes.
- Before modifying existing files, inspect `git status` and the relevant diffs so prior work is understood and preserved.
- When working with existing uncommitted changes, distinguish the user’s prior work from changes introduced for the current task.
- Prefer minimal, maintainable changes over broad or unrelated refactoring. Never overwrite unrelated or uncommitted user changes.
- Never overwrite, regenerate, or delete existing migrations without explicit permission.
- Before running `makemigrations`, `migrate`, or any database-altering command, explain the intended changes and obtain the user’s approval.
- Before implementing a feature, explain the plan and affected files. Explain architectural decisions and important trade-offs as part of the change.
- Explain unfamiliar Django, DRF, React, and JavaScript concepts when they arise.
- Never commit, push, deploy, or run destructive database commands without explicit permission.
