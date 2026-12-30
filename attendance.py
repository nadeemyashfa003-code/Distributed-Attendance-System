"""ZAINAB SHEHEZADI: marking attendance"""
from datetime import date, timedelta

from database import CAMPUSES, ProjectError, online, open_db

STATUS = ["Present", "Absent", "Late", "Leave"]
EDIT_DAYS = 7           # attendance can be changed for one week
LOW, GOOD = 75, 85      # attendance criteria in percent


def color(percent):
    """Below 75 red, 85 and above green, the rest yellow."""
    if percent is None:
        return "none"
    return "red" if percent < LOW else "green" if percent >= GOOD else "yellow"


def day_type(day):
    """open = today and the last week, future = only leave, locked = too old."""
    try:
        days_ago = (date.today() - date.fromisoformat(day)).days
    except ValueError:
        raise ProjectError("Wrong date") from None
    return "future" if days_ago < 0 else "open" if days_ago <= EDIT_DAYS else "locked"


def campus_of(class_id):
    if class_id[:2] not in CAMPUSES:            # the first two letters are the campus
        raise ProjectError("Class not found")
    return class_id[:2]


def my_classes(user):
    """A teacher gets only own classes. The admin gets all."""
    classes = []
    for c in online():
        with open_db(c) as con:
            classes += con.execute(f"""
                SELECT '{c}' AS campus, class_id, title, section,
                       (SELECT COUNT(*) FROM {c}.students s WHERE s.section = k.section) AS students,
                       (SELECT COUNT(*) FROM {c}.attendance a
                        WHERE a.class_id = k.class_id AND a.class_date = ?) AS marked
                FROM {c}.classes k JOIN {c}.courses USING (course_id)
                WHERE ? = 'admin' OR teacher_id = ? ORDER BY class_id""",
                                   (str(date.today()), user["role"], user["username"])).fetchall()
    return classes


def get_class(con, user, class_id):
    """SECURITY: stops a teacher who opens another teacher's class."""
    c = campus_of(class_id)
    row = con.execute(f"SELECT * FROM {c}.classes JOIN {c}.courses USING (course_id) WHERE class_id = ?",
                      (class_id,)).fetchone()
    if row is None:
        raise ProjectError("Class not found")
    if user["role"] != "admin" and row["teacher_id"] != user["username"]:
        raise ProjectError("This is not your class")
    return row


def class_page(user, class_id, day):
    """The class, and its students with the status on that day and the percentage until today."""
    day_type(day)
    c = campus_of(class_id)
    with open_db(c) as con:
        info = get_class(con, user, class_id)
        students = con.execute(f"""
            SELECT s.student_id, s.name,
                   MAX(CASE WHEN a.class_date = ? THEN a.status END) AS status,
                   ROUND(100.0 * SUM(a.class_date <= ? AND a.status IN ('Present', 'Late'))
                         / NULLIF(SUM(a.class_date <= ?), 0), 1) AS percent
            FROM {c}.students s
            LEFT JOIN {c}.attendance a ON a.student_id = s.student_id AND a.class_id = ?
            WHERE s.section = ? GROUP BY s.student_id ORDER BY s.student_id""",
                               (day, str(date.today()), str(date.today()), class_id, info["section"])).fetchall()
    return info, students


def save(user, class_id, day, marks):
    """Saves the whole class in one transaction. marks = {student id: status}.
    A student who is already marked is changed, so there is never a second row.
    synced = 0 means that HQ must get the row."""
    kind = day_type(day)
    if kind == "locked":
        raise ProjectError(f"Attendance older than {EDIT_DAYS} days cannot be changed")
    if kind == "future" and any(s not in ("Leave", "") for s in marks.values()):
        raise ProjectError("Only leave can be marked for a future date")
    c = campus_of(class_id)
    with open_db(c) as con:
        info = get_class(con, user, class_id)
        members = {r[0] for r in con.execute(f"SELECT student_id FROM {c}.students WHERE section = ?", (info["section"],))}
        for sid, status in marks.items():
            if sid not in members:
                raise ProjectError(f"{sid} is not in this class")
            if status in STATUS:
                con.execute(f"""INSERT INTO {c}.attendance VALUES (?, ?, ?, ?, 0)
                                ON CONFLICT DO UPDATE SET status = excluded.status, synced = 0
                                WHERE status <> excluded.status""", (class_id, sid, day, status))
            elif status == "" and kind == "future":             # the leave is cancelled
                for table in (f"{c}.attendance", "attendance_copy"):
                    con.execute(f"DELETE FROM {table} WHERE class_id = ? AND student_id = ? AND class_date = ?",
                                (class_id, sid, day))
            else:
                raise ProjectError("Unknown status")


def my_attendance(user):
    """The student sees only own attendance: the summary of each course, and every date.
    It comes from the campus. If the campus is offline, it comes from the copy at HQ."""
    c = campus_of(user["username"])
    is_live = c in online()
    table = f"{c}.attendance" if is_live else "attendance_copy"
    with open_db(*([c] if is_live else [])) as con:
        courses = con.execute(f"""
            SELECT a.class_id, k.title, COUNT(*) AS classes,
                   SUM(status = 'Present') AS present, SUM(status = 'Late') AS late,
                   SUM(status = 'Absent') AS absent, SUM(status = 'Leave') AS on_leave,
                   ROUND(100.0 * SUM(status IN ('Present', 'Late')) / COUNT(*), 1) AS percent
            FROM {table} a JOIN main.courses k ON k.course_id = substr(a.class_id, 4)
            WHERE a.student_id = ? AND class_date <= ? GROUP BY a.class_id ORDER BY k.title""",
                              (user["username"], str(date.today()))).fetchall()
        dates = con.execute(f"SELECT class_id, class_date, status FROM {table} WHERE student_id = ? ORDER BY class_date DESC",
                            (user["username"],)).fetchall()
    return is_live, courses, dates


def day_strip():
    """The dates on the page: the last week and today."""
    return [date.today() - timedelta(days=n) for n in range(EDIT_DAYS, -1, -1)]
