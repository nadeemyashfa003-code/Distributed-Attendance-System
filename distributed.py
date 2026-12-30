"""FATIMA KASHIF: distributed features and reports"""
import os
import sqlite3

import database
from database import CAMPUSES, ProjectError, online, open_db, path


# ---------- distributed query ----------
def students(campus="All"):
    """One campus = one fragment. All = the fragments joined again, with the phone from HQ."""
    codes = online() if campus == "All" else [campus]
    if not codes:
        raise ProjectError("All campuses are offline")
    union = " UNION ALL ".join(f"SELECT * FROM {c}.students" for c in codes)
    with open_db(*codes) as con:
        return con.execute(f"SELECT s.*, p.phone FROM ({union}) s JOIN student_private p USING (student_id) "
                           "ORDER BY campus, student_id").fetchall()


# ---------- synchronization ----------
def sync(fail_test=False):
    """Copies new and changed attendance to HQ. For each campus this is one transaction on
    two databases. The rows of an offline campus wait and are copied next time."""
    result = []
    for c in CAMPUSES:
        try:
            with open_db(c) as con:
                n = con.execute(f"""
                    INSERT INTO attendance_copy
                    SELECT '{c}', a.class_id, a.student_id, s.name, a.class_date, a.status
                    FROM {c}.attendance a JOIN {c}.students s ON s.student_id = a.student_id
                    WHERE a.synced = 0
                    ON CONFLICT DO UPDATE SET status = excluded.status""").rowcount
                if fail_test:
                    raise ProjectError("Test failure")
                con.execute(f"UPDATE {c}.attendance SET synced = 1 WHERE synced = 0")
            result.append({"campus": CAMPUSES[c], "result": "OK", "rows_copied": n})
        except ProjectError as e:
            result.append({"campus": CAMPUSES[c], "result": str(e), "rows_copied": 0})
    return result


# ---------- campus status ----------
def campus_status():
    rows, up = [], online()
    for c, name in CAMPUSES.items():
        waiting = "?"
        if c in up:
            with open_db(c) as con:
                waiting = con.execute(f"SELECT COUNT(*) FROM {c}.attendance WHERE synced = 0").fetchone()[0]
        rows.append({"campus": c, "name": name, "status": "ONLINE" if c in up else "OFFLINE",
                     "waiting_for_sync": waiting})
    return rows


def switch(campus):
    """Turns a campus off or on, to test a failure."""
    with open_db() as con:
        con.execute("UPDATE sites SET is_online = 1 - is_online WHERE campus = ?", (campus,))


# ---------- reports (from the HQ copy, so they also work when a campus is offline) ----------
def report(campus="All"):
    """One row for each student and class. Future leaves are not counted."""
    with open_db() as con:
        return con.execute("""
            SELECT student_id, name, campus, class_id, COUNT(*) AS classes,
                   SUM(status = 'Present') AS present, SUM(status = 'Absent') AS absent,
                   SUM(status = 'Late') AS late, SUM(status = 'Leave') AS on_leave,
                   ROUND(100.0 * SUM(status IN ('Present', 'Late')) / COUNT(*), 1) AS percent
            FROM attendance_copy
            WHERE class_date <= date('now', 'localtime') AND ? IN ('All', campus)
            GROUP BY student_id, class_id ORDER BY percent, student_id""", (campus,)).fetchall()


# ---------- recovery ----------
def copy_files(source, target):
    """Copies all six databases from one folder to the other."""
    os.makedirs(target, exist_ok=True)
    for site in ["hq", *CAMPUSES]:
        a = sqlite3.connect(os.path.join(source, site.lower() + ".db"))
        b = sqlite3.connect(os.path.join(target, site.lower() + ".db"))
        a.backup(b)
        a.close()
        b.close()


def backup():
    with open_db(*CAMPUSES):                # nothing can change while we copy
        copy_files(database.FOLDER, os.path.join(database.FOLDER, "backup"))


def restore():
    folder = os.path.join(database.FOLDER, "backup")
    if not os.path.exists(os.path.join(folder, "hq.db")):
        raise ProjectError("There is no backup yet")
    copy_files(folder, database.FOLDER)
