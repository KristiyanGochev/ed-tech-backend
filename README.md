# Backend — EdTech Assessment API

FastAPI + PostgreSQL backend for the EdTech Assessment Platform. Handles multi-tenant assessment storage across schools, programs, and students with support for multiple assessment formats and district-level reporting.

---

## Tech stack and why

**FastAPI over Django** — Django was the other obvious choice but it brings a lot of things this project doesn't need: a templating engine, an admin panel, session auth, and the ORM tightly coupled to the framework. FastAPI lets you bring your own ORM (SQLAlchemy 2.0 here) and stays out of the way. The other reason is Pydantic — validation is built in and the request/response shapes here are non-trivial, so having that handled at the type level rather than writing manual serializers is a real win. The auto-generated `/docs` page also means anyone picking up the project can explore the API immediately without extra setup.

**PostgreSQL** — Needed proper FK constraints for historical integrity and JSONB for polymorphic result storage. SQLite doesn't support JSONB so it was off the table early.

**SQLAlchemy 2.0** — The `Mapped[T]` syntax makes models read like typed Python rather than magic columns. Alembic on top for migrations.

**JSONB for results** — Each format stores a different shape. Rather than a table per format, `raw_result` is JSONB and the format is always derivable through the config FK. Everything normalises to 0.0–1.0 for reporting.

---

## Prerequisites

- Python 3.13+
- PostgreSQL 18

  On Windows, make sure `psql` is on your PATH. If you get a `psql not recognized` error after installing PostgreSQL, add the following to your user PATH and restart the terminal:
  ```
  C:\Program Files\PostgreSQL\18\bin
  ```

---

## Setup

All commands should be run from inside the `backend/` folder.

**1. Create the database**

```bash
psql -U postgres -c "CREATE DATABASE ed_tech_db;"
```

**2. Create and activate a virtual environment**

```bash
python -m venv .venv

# Windows
.venv\Scripts\activate

# Mac / Linux
source .venv/bin/activate
```

> If you're using PyCharm, it will offer to create the `.venv` automatically when you open the project — just point it at your Python 3.13 interpreter.

**3. Install dependencies**

```bash
pip install -r requirements.txt
```

**4. Create the `.env` file**

Copy the example file and fill in your own values:

```bash
cp .env.example .env
```

Then open `.env` and update the database username and password to match your PostgreSQL setup.

**5. Run migrations**

```bash
alembic upgrade head
```

**6. Seed the database**

This creates a district, schools, programs, teachers, students, and sample assessment results.

```bash
python seed.py
```

**7. Start the server**

```bash
uvicorn main:app --reload --port 8000
```

API runs at `http://localhost:8000`. Interactive docs at `http://localhost:8000/docs`.

**8. Run the tests**

The test suite requires the server to be running and the database to be seeded (steps 6 and 7 above).

```bash
pytest tests/ -v
```

---

## Database schema

### Organisational tables

**districts** — `id`: UUID, `name`: VARCHAR, `created_at`: TIMESTAMPTZ, `updated_at`: TIMESTAMPTZ

**schools** — `id`: UUID, `district_fk`: UUID → districts, `name`: VARCHAR, `is_active`: BOOLEAN (soft delete), `created_at`: TIMESTAMPTZ, `updated_at`: TIMESTAMPTZ

**programs** — `id`: UUID, `district_fk`: UUID → districts, `name`: VARCHAR, `description`: TEXT (nullable), `created_at`: TIMESTAMPTZ, `updated_at`: TIMESTAMPTZ

---

### User tables

**teachers** — `id`: UUID, `first_name`: VARCHAR, `last_name`: VARCHAR, `is_active`: BOOLEAN, `created_at`: TIMESTAMPTZ, `updated_at`: TIMESTAMPTZ

**school_teacher_mappings** *(a teacher can work at multiple schools)* — `id`: UUID, `teacher_fk`: UUID → teachers, `school_fk`: UUID → schools, `is_active`: BOOLEAN (active per relationship), `started_at`: TIMESTAMPTZ, `ended_at`: TIMESTAMPTZ (nullable), `created_at`: TIMESTAMPTZ, `updated_at`: TIMESTAMPTZ

**classrooms** — `id`: UUID, `school_fk`: UUID → schools, `name`: VARCHAR, `description`: TEXT (nullable), `created_at`: TIMESTAMPTZ, `updated_at`: TIMESTAMPTZ

**teacher_classroom_mappings** *(supports co-teaching and substitutes)* — `id`: UUID, `teacher_fk`: UUID → teachers, `classroom_fk`: UUID → classrooms, `created_at`: TIMESTAMPTZ, `updated_at`: TIMESTAMPTZ

**students** — `id`: UUID, `classroom_fk`: UUID → classrooms (school derived through classroom), `first_name`: VARCHAR, `last_name`: VARCHAR, `is_active`: BOOLEAN, `enrolled_at`: TIMESTAMPTZ, `left_at`: TIMESTAMPTZ (nullable), `created_at`: TIMESTAMPTZ, `updated_at`: TIMESTAMPTZ

---

### Assessment tables

**school_programs** — `id`: UUID, `school_fk`: UUID → schools, `program_fk`: UUID → programs, `is_active`: BOOLEAN, `created_at`: TIMESTAMPTZ, `updated_at`: TIMESTAMPTZ. Unique on `(school_fk, program_fk)`.

**school_program_configs** *(versioned assessment format per school/program)* — `id`: UUID, `school_program_fk`: UUID → school_programs, `assessment_format`: ENUM (`NUMERIC`, `RUBRIC`, `PASS_FAIL`), `format_metadata`: JSONB, `version`: INTEGER, `is_active`: BOOLEAN, `activated_at`: TIMESTAMPTZ, `deactivated_at`: TIMESTAMPTZ (nullable), `created_at`: TIMESTAMPTZ, `updated_at`: TIMESTAMPTZ

Index on `(school_program_fk, is_active)` for fast active-config lookups.

`format_metadata` shapes per format:
```json
// NUMERIC
{ "min": 0, "max": 100 }

// RUBRIC
{ "criteria": ["Critical Thinking", "Technical Skills"], "max_points_per_criteria": 5 }

// PASS_FAIL
null
```

**assessment_results** — `id`: UUID, `student_fk`: UUID → students, `teacher_fk`: UUID → teachers, `school_program_fk`: UUID → school_programs, `school_program_config_fk`: UUID → school_program_configs (the exact format version active at recording time), `raw_result`: JSONB, `created_at`: TIMESTAMPTZ, `updated_at`: TIMESTAMPTZ

Composite indexes on `(school_program_fk, created_at)` and `(student_fk, school_program_fk)`.

> No `ON DELETE CASCADE` on any FK. The database will block deletes on any row that has assessment results pointing to it. Historical data is never destroyed — even if a student or teacher is deactivated, their past results remain fully intact and readable.

---

## API endpoints

| Method | Path | Description |
|---|---|---|
| POST | `/api/v1/configurations` | Set or change the assessment format for a school/program |
| POST | `/api/v1/assessments` | Record a student assessment |
| GET | `/api/v1/assessments/student/{student_id}` | All results for a student across all programs |
| GET | `/api/v1/schools` | List active schools |
| GET | `/api/v1/programs` | List all programs |
| GET | `/api/v1/schools/{school_id}/students` | Students enrolled at a school |
| GET | `/api/v1/schools/{school_id}/teachers` | Active teachers at a school |
| GET | `/api/v1/schools/{school_id}/programs/{program_id}/active-config` | Active assessment config for a school/program |
| GET | `/api/v1/reports/district/summary` | District-wide performance summary (query: `?program_id=`) |
| GET | `/api/v1/reports/district/compare` | Side-by-side school comparison (query: `?program_id=&school_a=&school_b=`) |
| GET | `/health` | Health check |

---

## What I'd build next

**Authentication & role-based access** — No auth layer yet. The plan is JWT with three roles: district admins get full access across their district, teachers are scoped to their assigned schools and students, and students get read-only access to their own history. Tenant filtering would come from JWT claims, not user-supplied params.

**API token support** — For machine-to-machine integrations (HR systems, student information systems, analytics tools) that need to pull or push data on a schedule without going through a login flow. Separate from JWT auth, scoped to specific permissions.

**Date range filtering on reports** — The summary endpoint currently aggregates all-time data. Adding `start_date` / `end_date` query params would let admins track performance trends over a semester or academic year.

**Configuration management UI** — The `POST /api/v1/configurations` endpoint exists but there's no frontend page for it. A district admin page to set or change a school's assessment format without touching the API directly would make the app self-contained.

**Caching** — The programs catalog and active config per school/program are read on almost every page load and change rarely. Putting Redis in front of those two endpoints would cut a lot of unnecessary DB round trips as the number of schools grows.

**Tests** — The project currently has unit and integration tests covering the normalisation logic, format validation, historical integrity, and the district reporting endpoints (`tests/test_normalization.py`). What's missing is broader API-level coverage — recording assessments, config versioning, and edge cases around format switching. Those would be the next tests to add, alongside wiring the suite into pre-commit hooks and the CI/CD pipeline so failures are caught before they reach a PR.

**Environments, CI/CD & deployment** — Two environments to start: local and staging, mapped to `develop` and `staging` branches. CI runs on every PR — tests, linting, type checks before anything deploys. Containerised with Docker, hosted on ECS Fargate. Production branch added once staging is stable.

**Pre-commit hooks** — Black, Flake8, and Mypy running locally before every commit, with the test suite included so broken commits never make it to CI.
