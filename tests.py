"""Tests every feature on temporary databases. Run: python tests.py"""
import os
import sqlite3
import tempfile
from datetime import date, timedelta

import database as db

db.FOLDER = os.path.join(tempfile.mkdtemp(), "data")        # your own data is not touched
import attendance as at     # noqa: E402
import distributed as ds    # noqa: E402
from app import check_page  # noqa: E402

lines = []


def check(name, ok):
    lines.append(f"{'PASS' if ok else 'FAIL'}  {name}")
    print(lines[-1])


def refused(name, function, *args):
    try:
        function(*args)
        check(name, False)
    except (db.ProjectError, sqlite3.IntegrityError) as e:
        check(f"{name}: {e}", True)


def ago(days):
    return str(date.today() - timedelta(days=days))


def status(class_id, day):
    return {s["student_id"]: s["status"] for s in at.class_page(admin, class_id, day)[1]}


def at_hq(sid, day, class_id):
    with db.open_db() as con:
        row = con.execute("SELECT status FROM attendance_copy WHERE student_id = ? AND class_date = ? AND class_id = ?",
                          (sid, day, class_id)).fetchone()
    return row and row[0]


def waiting(campus):
    return [r["waiting_for_sync"] for r in ds.campus_status() if r["campus"] == campus][0]


def break_rule():
    with db.open_db("MC") as con:
        con.execute("INSERT INTO MC.students VALUES ('X', 'X', 'BSCS-5A', 'CH')")


db.setup()
admin = db.login("admin", "admin123")
MC, NC, TODAY = "MC-CCC-503", "NC-SWE-501", ago(0)
S1, S2, N1 = "MC-CS5A-01", "MC-CS5A-02", "NC-SE5A-01"

# marking
everyone = dict.fromkeys(status(MC, TODAY), "Present")
at.save(admin, MC, TODAY, {**everyone, S1: "Absent", S2: "Late"})
now = status(MC, TODAY)
check("Whole class is saved in one step", len(now) == 30 and None not in now.values() and (now[S1], now[S2]) == ("Absent", "Late"))
at.save(admin, MC, TODAY, {S1: "Present"})
check("Marking again changes the status, no second row", status(MC, TODAY)[S1] == "Present" and waiting("MC") == 30)
refused("Student of another campus", at.save, admin, MC, TODAY, {N1: "Present"})

# date rules
at.save(admin, MC, ago(7), {S1: "Late"})
check("7 days ago can be edited", status(MC, ago(7))[S1] == "Late")
refused("8 days ago cannot be edited", at.save, admin, MC, ago(8), {S1: "Late"})
refused("Future present is refused", at.save, admin, MC, ago(-1), {S1: "Present"})
before = at.class_page(admin, MC, TODAY)[1][0]["percent"]
at.save(admin, MC, ago(-1), {S1: "Leave"})
check("Future leave is saved and not counted yet", status(MC, ago(-1))[S1] == "Leave" and at.class_page(admin, MC, TODAY)[1][0]["percent"] == before)
ds.sync()
at.save(admin, MC, ago(-1), {S1: ""})
check("Future leave can be cancelled", status(MC, ago(-1))[S1] is None and at_hq(S1, ago(-1), MC) is None)
check("Colors: 74.9 red, 75 yellow, 84.9 yellow, 85 green", [at.color(x) for x in (74.9, 75, 84.9, 85)] == ["red", "yellow", "yellow", "green"])

# fragmentation, replication, distributed query
parts = [{r["student_id"] for r in ds.students(c)} for c in db.CAMPUSES]
check("Fragmentation: no student at two campuses, none is missing", sum(map(len, parts)) == len(set().union(*parts)) == len(ds.students()) == 150)
refused("Fragmentation: wrong campus", break_rule)
with db.open_db(*db.CAMPUSES) as con:
    copies = [[tuple(r) for r in con.execute(f"SELECT * FROM {s}.courses ORDER BY 1")] for s in ["main", *db.CAMPUSES]]
check("Replication: courses are the same at all six sites", all(c == copies[0] for c in copies) and len(copies[0]) == 15)
check("Distributed query: one list from five campuses and HQ", {r["campus"] for r in ds.students()} == set(db.CAMPUSES) and ds.students()[0]["phone"])

# distributed transaction and synchronization
at.save(admin, MC, TODAY, {S1: "Leave"})
ds.sync(True)
check("Transaction: sync fails in the middle, nothing is saved", at_hq(S1, TODAY, MC) == "Present" and waiting("MC") == 1)
ds.sync()
check("Synchronization: HQ has the new status", at_hq(S1, TODAY, MC) == "Leave" and waiting("MC") == 0)

# security
refused("Wrong password", db.login, "admin", "wrong")
with db.open_db("MC") as con:
    owner = con.execute("SELECT teacher_id FROM MC.classes WHERE class_id = ?", (MC,)).fetchone()[0]
other = "T01" if owner != "T01" else "T02"
refused("Teacher opens another teacher's class", at.save, db.login(other, "teacher123"), MC, TODAY, {S1: "Present"})
teacher = db.login(owner, "teacher123")
student = db.login(S1, "student123")
refused("Pages need a login", check_page, None, "Classes")
refused("Teacher cannot open the report", check_page, teacher, "Report")
refused("Teacher cannot open the campuses", check_page, teacher, "Campuses")
for page in ("Classes", "Report", "Campuses"):
    refused(f"Student cannot open {page}", check_page, student, page)
at.save(teacher, MC, TODAY, {S1: "Late"})
check("Teacher saves own class", status(MC, TODAY)[S1] == "Late")
refused("Student cannot open a class", at.class_page, student, MC, TODAY)
refused("Student cannot change attendance", at.save, student, MC, TODAY, {S1: "Present"})
live, courses, dates = at.my_attendance(student)
check("Student sees own courses, dates and the newest attendance", live and len(courses) == 6
      and [d["status"] for d in dates if (d["class_id"], d["class_date"]) == (MC, TODAY)] == ["Late"]
      and sum(c["classes"] for c in courses) == len(dates))

# recovery
at.save(admin, NC, TODAY, {N1: "Present"})
ds.switch("NC")
result = {r["campus"]: r["result"] for r in ds.sync()}
check("Recovery: New Campus is offline, the others still sync", result.pop("New Campus") != "OK" and set(result.values()) == {"OK"})
refused("Recovery: marking at the offline campus", at.save, admin, NC, TODAY, {N1: "Absent"})
check("Recovery: a student of the offline campus sees the HQ copy", at.my_attendance(db.login(N1, "student123"))[0] is False
      and len(at.my_attendance({"username": N1})[1]) == 4)
check("Recovery: the report still shows New Campus", any(r["campus"] == "NC" for r in ds.report()))
ds.switch("NC")
ds.sync()
check("Recovery: the waiting row is copied after it returns", at_hq(N1, TODAY, NC) == "Present")
ds.backup()
con = sqlite3.connect(db.path("MC"))
con.execute("DELETE FROM attendance")
con.commit()
con.close()
lost = status(MC, TODAY)[S1] is None
ds.restore()
check("Recovery: deleted attendance is back after restore", lost and status(MC, TODAY)[S1] == "Late")

# report
rows = ds.report()
check("Report: percent = (present + late) / classes", all(
    r["percent"] == round(100 * (r["present"] + r["late"]) / r["classes"], 1)
    and r["present"] + r["absent"] + r["late"] + r["on_leave"] == r["classes"] for r in rows))

failed = sum(x.startswith("FAIL") for x in lines)
lines.append("ALL TESTS PASSED" if not failed else f"{failed} FAILED")
print(lines[-1])
with open(os.path.join(db.HERE, "test_results.txt"), "w", encoding="utf-8") as f:
    f.write("\n".join(lines) + "\n")
