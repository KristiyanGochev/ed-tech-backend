### 1. Data Model

### 1.1. ER Diagram:
The ER diagram is included in the repository as `ed_tech_er_diagram.png`.

### 1.2. Table Definitions:

All tables include `created_at` and `updated_at` timestamps.

#### Organizational Core
- **Districts**: The top-level administrative entity.
  - id (UUID, PK)
  - name (String)

- **Schools**: Educational institutions belonging to a specific district.
  - id (UUID, PK)
  - district_fk (FK -> Districts.id)
  - name (String)
  - is_active (Boolean) — soft delete flag. Schools are never hard-deleted; deactivating preserves all historical assessment data.

- **Programs**: A centralized catalog of educational programs managed at the district level.
  - id (UUID, PK)
  - district_fk (FK -> Districts.id) — a school can only adopt programs from its own district's catalog.
  - name (String)
  - description (Text)

**Users & Mapping**

- **Teachers**: Faculty members.
  - id (UUID, PK)
  - first_name, last_name (String)
  - is_active (Boolean) — global active flag. Per-school activity is tracked separately on SchoolTeacherMapping.

- **SchoolTeacherMapping**: Allows teachers to work across multiple schools.
  - id (UUID, PK)
  - teacher_fk (FK -> Teachers.id)
  - school_fk (FK -> Schools.id)
  - is_active (Boolean) — active per relationship. A teacher can be active at one school and inactive at another simultaneously.
  - started_at (Timestamp)
  - ended_at (Timestamp, nullable)

- **Classrooms**: A class group within a school.
  - id (UUID, PK)
  - school_fk (FK -> Schools.id)
  - name (String)
  - description (String, nullable)

- **TeacherClassroomMapping**: A teacher can run multiple classrooms; a classroom can have multiple teachers (e.g. co-teaching or substitutes).
  - id (UUID, PK)
  - teacher_fk (FK -> Teachers.id)
  - classroom_fk (FK -> Classrooms.id)

- **Students**: Students enrolled in the platform, linked to a specific classroom.
  - id (UUID, PK)
  - classroom_fk (FK -> Classrooms.id) — school is derived via classroom → school.
  - first_name, last_name (String)
  - is_active (Boolean) — soft delete. Deactivating a student preserves all their historical assessment results.
  - enrolled_at (Timestamp)
  - left_at (Timestamp, nullable)
  - **Note**: This assumes a student belongs to one classroom. If students can attend multiple classrooms simultaneously, replace `classroom_fk` with a `ClassroomStudents` junction table.

#### Assessment Logic & Polymorphism
- **SchoolProgram**: Records which programs a school has adopted. A school must be enrolled before it can configure an assessment format.
  - id (UUID, PK)
  - school_fk (FK -> Schools.id)
  - program_fk (FK -> Programs.id)
  - is_active (Boolean)
  - **Constraint**: Unique on `(school_fk, program_fk)`.

- **SchoolProgramConfig**: Defines the active assessment format for a specific school-program enrollment.
  - id (UUID, PK)
  - school_program_fk (FK -> SchoolProgram.id)
  - assessment_format: Enum (NUMERIC, RUBRIC, PASS_FAIL)
  - format_metadata: JSONB, nullable — format-specific configuration:
    - NUMERIC: `{ "min": 0, "max": 100 }` — `max` is required to support non-standard scales, ensuring correct normalization (`score / max`).
    - RUBRIC: `{ "criteria": ["Critical Thinking", "Exam"], "max_points_per_criteria": 5 }` — criteria names are school-defined. A score of `0` is intentionally allowed to represent "not attempted" (e.g. a student absent for part of an assessment), as distinct from a score of `1` which means attempted at minimum level.
    - PASS_FAIL: `null` — self-describing, no extra config needed.
  - version: Integer (incremented whenever the format changes)
  - is_active: Boolean (only one config active per school/program at a time)
  - activated_at: Timestamp
  - deactivated_at: Timestamp, nullable

- **AssessmentResults**: Stores the actual student performance data.
  - id (UUID, PK)
  - student_fk (FK -> Students.id)
  - teacher_fk (FK -> Teachers.id)
  - school_program_fk (FK -> SchoolProgram.id)
  - school_program_config_fk (FK -> SchoolProgramConfig.id) — links each result to the exact config version active at recording time. If the school later changes its format, past results remain valid and interpretable.
  - raw_result: JSONB — e.g. `{ "score": 92 }`, `{ "passed": true }`, or `{ "scores": { "Critical Thinking": 4 } }`.


### 2. API Design:

- #### 2.1. Configuration Management:
  - Endpoint: POST /api/v1/configurations
  - Description: Creates a new active configuration. If a previous configuration exists, it is marked as is_active = false and deactivated_at is set to the current timestamp.
  - Request Body:
  ` {
    "school_id": "uuid",
    "program_id": "uuid",
    "assessment_format": "RUBRIC", 
    "format_metadata": {
      "criteria": ["Critical Thinking", "Technical Skills"],
      "max_points_per_criteria": 5
    }
  }`
  - Response: 201 Created with the new version number.

- ####  2.2. Recording Assessments:
  - Endpoint: POST /api/v1/assessments
  - Description: Records a student's result. The backend automatically links this to the currently active config_id for that school/program.
  - Request Body:
  `{
  "student_id": "uuid",
  "program_id": "uuid",
  "school_id": "uuid",
  "raw_result": {
    "scores": {
      "Critical Thinking": 4,
      "Technical Skills": 5
    }
  }
}`

- ####  2.3. Retrieving Results:
  - Endpoint: GET /api/v1/assessments/student/{student_id}
  - Description: Returns all assessment results for a given student across all programs. Each result includes the format and version active at the time of recording.
  - Response:
  `[
  {
    "id": "uuid",
    "program_name": "Advanced Math",
    "date": "2026-03-15T10:00:00Z",
    "format": "NUMERIC",
    "result": { "score": 92 },
    "version": 1
  },
  {
    "id": "uuid",
    "program_name": "Advanced Math",
    "date": "2026-04-02T14:30:00Z",
    "format": "PASS_FAIL",
    "result": { "passed": true },
    "version": 2
  }
]`

- #### 2.4. Student Listing:
  - Endpoint: GET /api/v1/schools/{school_id}/students
  - Description: Returns all students belonging to a given school, derived through the classroom → school relationship.
  - Response:
  `[
  { "id": "uuid", "first_name": "Jane", "last_name": "Doe", "classroom_id": "uuid" },
  { "id": "uuid", "first_name": "John", "last_name": "Smith", "classroom_id": "uuid" }
]`

- #### 2.5. School Comparison:
  - Endpoint: GET /api/v1/reports/district/compare
  - Query Params: `?program_id={uuid}&school_a={uuid}&school_b={uuid}`
  - Description: Returns the normalized performance index for both schools side by side. If the two schools use different assessment formats, a `format_warning` is included.
  - Response:
  `{
  "program_id": "uuid",
  "program_name": "STEM 101",
  "school_a": { "school_name": "High School A", "avg_performance": 0.88, "format": "NUMERIC", "total_students": 150 },
  "school_b": { "school_name": "Middle School B", "avg_performance": 0.72, "format": "RUBRIC", "total_students": 120 },
  "format_warning": "Schools are using different assessment formats. Comparison is based on normalized scores and may not reflect equivalent evaluation criteria."
}`

- #### 2.6. District-Wide Reporting:
  - Endpoint: GET /api/v1/reports/district/summary
  - Query Params: ?program_id={uuid}
  - Description: Aggregates normalized results across all schools for a specific program.
  - Response:  
  `{
  "program_id": "uuid",
  "program_name": "STEM 101",
  "schools_performance": [
    { "school_name": "High School A", "avg_performance": 0.88, "total_students": 150 },
    { "school_name": "Middle School B", "avg_performance": 0.72, "total_students": 120 }
  ],
  "district_average": 0.80
}`

- #### 2.7. Active Config:
  - Endpoint: GET /api/v1/schools/{school_id}/programs/{program_id}/active-config
  - Description: Returns the current assessment format and metadata for a school/program. The frontend calls this before rendering the assessment form.
  - Response:
  `{
  "school_program_config_id": "uuid",
  "assessment_format": "RUBRIC",
  "version": 2,
  "format_metadata": {
    "criteria": ["Critical Thinking", "Technical Skills"],
    "max_points_per_criteria": 5
  },
  "activated_at": "2026-01-15T08:00:00Z"
}`

## 3. Reporting & Normalization
All formats normalize to a 0.0–1.0 performance index so district reports can compare schools regardless of which format they use.

### 3.1. Normalization Mapping:
- Numeric: `performance_index = score / max` — `max` comes from `format_metadata`, not assumed to be 100.
- Pass/Fail: `1.0` if passed, `0.0` if failed.
- Rubric: `performance_index = sum(criteria_scores) / (num_criteria × max_points_per_criteria)`.

### 3.2. Reporting Use Cases:
The normalized index lets the district answer cross-school questions without caring about format differences. Average performance per program is calculated by aggregating all normalized results. School-to-school comparisons use the same index — when formats differ a `format_warning` is surfaced so the reader knows the comparison is less precise. A success threshold (e.g. 0.7) can be applied on top to count what percentage of students are meeting expectations.

The original `raw_result` is always stored alongside the normalized index, so the full context is never lost. The only thing normalization discards is granularity — a Pass/Fail "Pass" becomes 1.0 with no way to distinguish a strong pass from a borderline one.

## 4. Authentication & Authorization

> Not implemented in this assignment but described here for completeness.

The API would use JWT-based authentication. On login the server issues a short-lived access token and a refresh token, included as `Authorization: Bearer <token>` on every request.

Three roles: district admins have full access across their district (reports, config, program catalog); teachers are scoped to their assigned schools and can only record assessments and view results for their own students; students have read-only access to their own history. Every query filters on `district_id` from the JWT claims — not from user-supplied parameters — so cross-tenant access is impossible at the query level.

---

## 5. Trade-offs & Alternatives:

### 5.1: JSONB for Results vs. Table-per-type
Separate tables per format (NumericResult, RubricResult, etc.) would give stricter column-level constraints but adds join complexity and makes schema changes painful every time a new format is introduced. JSONB with application-level validation is simpler to extend and the overhead of parsing JSON is negligible given that reporting requires normalization anyway.

### 5.2: Versioned Configurations vs. Overwriting
Overwriting the current config would destroy historical integrity — a report for 2024 would silently use 2026's format to interpret old results. Versioning `SchoolProgramConfig` means each result always points to the exact format that was active when it was recorded.

### 5.3: Shared Schema Multi-Tenancy
Schema-per-tenant or database-per-tenant would only make sense with strict data residency requirements (e.g. GDPR isolation between districts). At the current scale a shared schema with `district_fk` filters on every query is simpler to operate and migrate, with no meaningful performance penalty.

### 5.4: On-the-fly Normalization vs. Pre-computed Index
Storing a pre-computed `performance_index` on each result row is faster to read but creates a hidden dependency — if the normalization formula changes, all historical rows become stale and need a backfill. Computing from `raw_result` and `format_metadata` at query time keeps the source of truth clean. At current scale the cost is negligible; a materialized view is the right move if query times become an issue.

### 5.5: Program as a Single Subject
In this implementation a `Program` maps directly to a single subject (e.g. "Mathematics Foundation"). This was a deliberate simplification to keep scope focused.

In a production system a `Program` would more naturally be a curriculum bundle grouping multiple subjects. That would require a `Subject` entity between `Program` and `AssessmentResult`, with format configuration and result recording moving to the subject level. The current model can evolve towards this without breaking historical integrity — existing config and result rows would map to the new subject layer via a migration.

## 6. Scaling Considerations:
At 15 schools a single Postgres instance is sufficient. The composite indexes already in place (`AssessmentResults(school_program_fk, created_at)`, `AssessmentResults(student_fk, school_program_fk)`, `SchoolProgramConfig(school_program_fk, is_active)`) cover the hot query paths.

At 100+ schools: Redis caching for the programs catalog and active config per school/program would cut DB load significantly since these are read on almost every page load and change rarely.

At enterprise scale: read replicas for reporting queries, and exporting historical results to a columnar store (BigQuery, ClickHouse) for analytics without hitting the transactional database.
