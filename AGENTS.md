# Repository Guidelines

## Tech Stack

- Python with Django 5.0 and Django REST Framework.
- SQLite is configured for local development. `psycopg2-binary` is also installed for PostgreSQL deployments.
- Authentication uses `djangorestframework-simplejwt` with JWT access and refresh tokens.
- Filtering uses `django-filter`; CORS is configured with `django-cors-headers`.
- API schema and Swagger documentation use `drf-spectacular`.
- Configuration uses `django-environ`; agents must use `.env.example` only and never inspect `.env`.
- Product images use Django `ImageField` and Pillow. Development uploads are stored in `media/`.
- The Channel3 parser and seeder use `requests`, the Channel3 SDK, and Django management commands.

## Project Structure & Module Organization

This repository is a Django REST Framework backend. `config/` contains project settings and URL configuration; `api/` contains models, serializers, views, permissions, migrations, and management commands. Put API tests in `api/tests.py` (or a Django-discoverable test module under `api/`). `parser/` holds product parsing, seeding code, and its input buffer. `documentation/` contains endpoint documentation, while `schema.yml` is the API schema. Uploaded files are stored under `media/` during development.

## Build, Test, and Development Commands

Use a virtual environment and install dependencies with `pip install -r requirements.txt`. For local setup, the developer should copy `.env.example` to `.env` and set the required values. Agents must not read or modify `.env`.

- `python manage.py makemigrations` creates database migrations.
- `python manage.py migrate` applies database migrations.
- `python manage.py runserver` starts the local development server.
- `python manage.py test` runs Django’s discovered tests; use `python manage.py test api` to run the API app tests.
- `python manage.py check` runs Django’s configuration checks.
- `python manage.py seed_channel3_products` imports buffered products; `--limit 3` limits an initial import and `--skip-images` omits image downloads.

## Coding Style & Naming Conventions

Follow the existing Python and Django patterns: four-space indentation, `snake_case` for modules, functions, fields, and variables, and `PascalCase` for model and serializer classes. Keep API concerns in their corresponding `api/views/` and `api/serializers/` modules. Use descriptive Django model and field names, and add migrations when models change (`python manage.py makemigrations`). No formatter or linter configuration is currently present; keep imports grouped and code readable.

## Testing Guidelines

Use Django’s test framework and name test classes `*Tests` and methods `test_*`. Add coverage for changed API behavior, including permissions and validation where relevant. The repository currently has only the default placeholder in `api/tests.py`; run relevant tests with `python manage.py test` before submitting changes.

## Git commits

- Never create, amend, squash, or rewrite commits unless I explicitly ask you to do so in the current request.
- Leave all changes uncommitted.
- Do not stage files unless I explicitly ask.

## Security & Configuration

For local setup, the developer should copy `.env.example` to `.env` and set the required values. Agents must not read or modify `.env`.

- Never open, read, print, search, parse, or otherwise inspect the contents of any `.env` file.
- Do not run commands or scripts for the purpose of exposing or inspecting `.env` values.
- If a task requires a value from `.env`, ask me to provide it or use a placeholder. Use `.env.example` for variable names and sample configuration.
- Do not modify `.env`; only edit `.env.example` when needed.
