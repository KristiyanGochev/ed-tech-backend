# Run from the backend/ folder: python seed.py

import random
from datetime import datetime, timezone, timedelta
from app.core.database import SessionLocal
from app.models.organization import District, School, Program
from app.models.users import Teacher, SchoolTeacherMapping, Classroom, TeacherClassroomMapping, Student
from app.models.assessment import SchoolProgram, SchoolProgramConfig, AssessmentResult
from app.models.enums import AssessmentFormat

random.seed(42)  # reproducible results


def random_date(days_back: int = 180) -> datetime:
    offset = random.randint(0, days_back)
    return datetime.now(timezone.utc) - timedelta(days=offset)


def seed():
    db = SessionLocal()
    try:
        print("Seeding database...")

        # ── District ──────────────────────────────────────────────────────────
        district = District(name="Sofiyska Obshtina")
        db.add(district)
        db.flush()
        print(f"  Created district: {district.name}")

        # ── Programs ──────────────────────────────────────────────────────────
        programs = {}
        program_defs = [
            ("Mathematics Foundation",     "Core mathematics curriculum covering arithmetic, algebra, geometry and calculus."),
            ("English Language Arts",      "Language and literature program focused on reading, writing and comprehension."),
            ("Creative Arts",              "Visual arts program covering drawing, painting, and design fundamentals."),
            ("Social Studies",             "World and local history program covering key events and their context."),
            ("Digital Technology",         "Practical IT program covering programming fundamentals, networks and digital skills."),
            ("Music & Performing Arts",    "Music theory and performance program covering instruments and composition."),
        ]
        for name, desc in program_defs:
            p = Program(district_fk=district.id, name=name, description=desc)
            db.add(p)
            programs[name] = p
        db.flush()
        print(f"  Created {len(programs)} programs: {', '.join(programs.keys())}")

        # ── Schools ───────────────────────────────────────────────────────────
        school_defs = [
            "SU Sv. Kliment Ohridski",
            "OU Hristo Botev",
            "SU Vasil Levski",
            "OU Paisiy Hilendarski",
            "SU Ivan Vazov",
            "OU Otets Paisiy",
        ]
        schools = []
        for name in school_defs:
            s = School(district_fk=district.id, name=name, is_active=True)
            db.add(s)
            schools.append(s)
        db.flush()
        print(f"  Created {len(schools)} schools")

        # ── Teachers ─────────────────────────────────────────────────────────
        teacher_defs = [
            ("Ivanka",   "Georgieva"),
            ("Nikolay",  "Petrov"),
            ("Maria",    "Dimitrova"),
            ("Georgi",   "Stoyanov"),
            ("Elena",    "Todorova"),
            ("Hristo",   "Kolev"),
            ("Ralitsa",  "Angelova"),
        ]
        teachers = []
        for first, last in teacher_defs:
            t = Teacher(first_name=first, last_name=last, is_active=True)
            db.add(t)
            teachers.append(t)
        db.flush()
        print(f"  Created {len(teachers)} teachers")

        teacher_school_map = [
            (0, [0, 1]),
            (1, [0, 2]),
            (2, [1, 3]),
            (3, [2, 3]),
            (4, [3, 4]),
            (5, [4, 5]),
            (6, [5, 0]),
        ]
        for t_idx, s_idxs in teacher_school_map:
            for s_idx in s_idxs:
                db.add(SchoolTeacherMapping(
                    teacher_fk=teachers[t_idx].id,
                    school_fk=schools[s_idx].id,
                    is_active=True,
                    started_at=datetime.now(timezone.utc) - timedelta(days=365)
                ))
        db.flush()

        # ── Classrooms ────────────────────────────────────────────────────────
        classroom_names = ["Class A", "Class B", "Class C", "Class D", "Class E", "Class F"]
        classrooms = []
        for i, school in enumerate(schools):
            c = Classroom(school_fk=school.id, name=classroom_names[i])
            db.add(c)
            classrooms.append(c)
        db.flush()

        # Teacher-classroom mappings (primary teacher per classroom)
        for t_idx, s_idxs in teacher_school_map:
            for s_idx in s_idxs:
                db.add(TeacherClassroomMapping(
                    teacher_fk=teachers[t_idx].id,
                    classroom_fk=classrooms[s_idx].id
                ))
        db.flush()
        print(f"  Created {len(classrooms)} classrooms")

        # ── Students ─────────────────────────────────────────────────────────
        student_names = [
            ("Mihail",   "Ivanov"),    ("Tsvetelina", "Petrova"),  ("Dimitar",  "Georgiev"),  ("Yana",      "Todorova"),
            ("Aleksander","Stoyanov"), ("Bilyana",    "Dimitrova"), ("Teodor",   "Angelov"),   ("Radostina", "Kostadinova"),
            ("Boyan",    "Nikolov"),   ("Desislava",  "Hristova"),  ("Stanimir", "Kolev"),     ("Mihaela",   "Georgieva"),
            ("Kaloyan",  "Popov"),     ("Stefaniya",  "Marinova"),  ("Vladislav","Vasilev"),   ("Nevena",    "Stancheva"),
            ("Preslava", "Todorova"),  ("Martin",     "Petrov"),    ("Gabriela", "Yordanova"), ("Plamen",    "Atanasov"),
            ("Silviya",  "Markova"),   ("Kristiyan",  "Simeonov"),  ("Natalia",  "Borisova"),  ("Petar",     "Zlatev"),
        ]
        all_students = []
        for i, classroom in enumerate(classrooms):
            for j in range(4):
                first, last = student_names[i * 4 + j]
                s = Student(
                    classroom_fk=classroom.id,
                    first_name=first,
                    last_name=last,
                    is_active=True,
                    enrolled_at=datetime.now(timezone.utc) - timedelta(days=random.randint(30, 365))
                )
                db.add(s)
                all_students.append((s, i))  # (student, school_index)
        db.flush()
        print(f"  Created {len(all_students)} students (4 per school)")

        program_order = ["Mathematics Foundation", "English Language Arts", "Creative Arts", "Social Studies", "Digital Technology", "Music & Performing Arts"]

        format_matrix = [
            [  "N",   "P",     "R",   "P",      "N",   "R"  ],
            [  "N",   "R",     "R",   "N",      "N",   "P"  ],
            [  "P",   "P",     "R",   "P",      "P",   "R"  ],
            [  "N",   "N",     "P",   "R",      "R",   "-"  ],
            [  "R",   "R",     "N",   "N",      "R",   "-"  ],
            [  "N",   "P",     "R",   "N",      "P",   "R"  ],
        ]

        rubric_criteria = {
            "Mathematics Foundation":   (["Problem Solving", "Accuracy", "Method"],            5),
            "English Language Arts":    (["Grammar", "Comprehension", "Expression"],           5),
            "Creative Arts":            (["Creativity", "Technique", "Presentation"],          5),
            "Social Studies":           (["Knowledge", "Analysis", "Sources"],                 5),
            "Digital Technology":       (["Logic", "Implementation", "Documentation"],         5),
            "Music & Performing Arts":  (["Rhythm", "Melody", "Performance"],                  5),
        }

        # Build enrollments and configs, store for result generation
        enrollments = {}  # (school_idx, prog_name) → (school_program, config, format_code)

        for s_idx, row in enumerate(format_matrix):
            for p_idx, fmt_code in enumerate(row):
                if fmt_code == "-":
                    continue
                prog_name = program_order[p_idx]
                prog = programs[prog_name]
                school = schools[s_idx]

                sp = SchoolProgram(school_fk=school.id, program_fk=prog.id, is_active=True)
                db.add(sp)
                db.flush()

                if fmt_code == "N":
                    cfg = SchoolProgramConfig(
                        school_program_fk=sp.id,
                        assessment_format=AssessmentFormat.NUMERIC,
                        format_metadata={"min": 0, "max": 100},
                        version=1, is_active=True,
                        activated_at=datetime.now(timezone.utc) - timedelta(days=180)
                    )
                elif fmt_code == "R":
                    criteria, max_pts = rubric_criteria[prog_name]
                    cfg = SchoolProgramConfig(
                        school_program_fk=sp.id,
                        assessment_format=AssessmentFormat.RUBRIC,
                        format_metadata={"criteria": criteria, "max_points_per_criteria": max_pts},
                        version=1, is_active=True,
                        activated_at=datetime.now(timezone.utc) - timedelta(days=180)
                    )
                else:  # P
                    cfg = SchoolProgramConfig(
                        school_program_fk=sp.id,
                        assessment_format=AssessmentFormat.PASS_FAIL,
                        format_metadata=None,
                        version=1, is_active=True,
                        activated_at=datetime.now(timezone.utc) - timedelta(days=180)
                    )

                db.add(cfg)
                db.flush()
                enrollments[(s_idx, prog_name)] = (sp, cfg, fmt_code)

        total_enrollments = len(enrollments)
        print(f"  Created {total_enrollments} school-program enrollments with configs")

        # ── Assessment Results ────────────────────────────────────────────────
        # For each enrollment, generate 2 results per student at that school.
        # Teacher is the first active teacher at that school.

        school_teacher = {
            0: teachers[0], 1: teachers[2], 2: teachers[1],
            3: teachers[3], 4: teachers[4], 5: teachers[5],
        }

        result_count = 0
        for (s_idx, prog_name), (sp, cfg, fmt_code) in enrollments.items():
            school_students = [s for s, si in all_students if si == s_idx]
            teacher = school_teacher[s_idx]
            criteria = rubric_criteria[prog_name][0] if fmt_code == "R" else []

            for student in school_students:
                for _ in range(2):  # 2 results per student per program
                    if fmt_code == "N":
                        raw = {"score": random.randint(45, 100)}
                    elif fmt_code == "R":
                        raw = {"scores": {c: random.randint(1, 5) for c in criteria}}
                    else:
                        raw = {"passed": random.choice([True, True, True, False])}  # 75% pass rate

                    db.add(AssessmentResult(
                        student_fk=student.id,
                        teacher_fk=teacher.id,
                        school_program_fk=sp.id,
                        school_program_config_fk=cfg.id,
                        raw_result=raw
                    ))
                    result_count += 1

        db.commit()

        print(f"  Created {result_count} assessment results")
        print("\nSeed completed successfully.")
        print("\nSummary:")
        print(f"  District:   Sofiyska Obshtina")
        print(f"  Programs:   {len(program_order)} programs seeded")
        print(f"  Schools:    {', '.join(school_defs)}")
        print(f"  Teachers:   {len(teachers)} (several working across multiple schools)")
        print(f"  Students:   {len(all_students)} (4 per school)")
        print(f"  Enrollments:{total_enrollments} school-program combinations")
        print(f"  Results:    {result_count} assessment results")
        print("\nSwagger UI: http://localhost:8000/docs")

    except Exception as e:
        db.rollback()
        print(f"Seed failed: {e}")
        raise
    finally:
        db.close()


if __name__ == "__main__":
    seed()
