-- Campus database, used for all five campuses.
-- database.py replaces SITE_CODE with the campus code, for example MC.
-- The CHECK is the horizontal fragmentation rule.
CREATE TABLE students (
    student_id TEXT PRIMARY KEY,
    name       TEXT NOT NULL,
    section    TEXT NOT NULL,
    campus     TEXT NOT NULL CHECK (campus = 'SITE_CODE')
);
-- Copy of the HQ table
CREATE TABLE courses (
    course_id TEXT PRIMARY KEY,
    title     TEXT NOT NULL
);
CREATE TABLE classes (
    class_id   TEXT PRIMARY KEY,
    course_id  TEXT NOT NULL REFERENCES courses(course_id),
    section    TEXT NOT NULL,
    teacher_id TEXT NOT NULL
);
-- One student has only one status in one class on one date.
-- synced: 0 = HQ does not have this row yet, 1 = HQ has it
CREATE TABLE attendance (
    class_id   TEXT NOT NULL REFERENCES classes(class_id),
    student_id TEXT NOT NULL REFERENCES students(student_id),
    class_date TEXT NOT NULL,
    status     TEXT NOT NULL CHECK (status IN ('Present', 'Absent', 'Late', 'Leave')),
    synced     INTEGER NOT NULL DEFAULT 0,
    PRIMARY KEY (class_id, student_id, class_date)
);
