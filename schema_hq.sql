-- HQ database (hq.db)
CREATE TABLE sites (
    campus    TEXT PRIMARY KEY,
    name      TEXT NOT NULL,
    is_online INTEGER NOT NULL DEFAULT 1
);
CREATE TABLE users (
    username TEXT PRIMARY KEY,
    name     TEXT NOT NULL,
    password TEXT NOT NULL,
    role     TEXT NOT NULL CHECK (role IN ('admin', 'teacher', 'student'))
);
CREATE TABLE courses (
    course_id TEXT PRIMARY KEY,
    title     TEXT NOT NULL
);
-- Vertical fragment: the private column of the students is only at HQ
CREATE TABLE student_private (
    student_id TEXT PRIMARY KEY,
    phone      TEXT
);
-- Copy of the attendance of every campus
CREATE TABLE attendance_copy (
    campus     TEXT NOT NULL,
    class_id   TEXT NOT NULL,
    student_id TEXT NOT NULL,
    name       TEXT NOT NULL,
    class_date TEXT NOT NULL,
    status     TEXT NOT NULL,
    PRIMARY KEY (class_id, student_id, class_date)
);
