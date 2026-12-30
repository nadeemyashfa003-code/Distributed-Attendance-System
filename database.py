"""YASHFA NADEEM: databases, starting data, transactions and login"""
import csv
import hashlib
import os
import random
import secrets
import sqlite3
from contextlib import contextmanager
from datetime import date, datetime, timedelta

HERE = os.path.dirname(os.path.abspath(__file__))
FOLDER = os.path.join(HERE, "data")


class ProjectError(Exception):
    """An error with a message for the user."""


def read_csv(name):
    with open(os.path.join(HERE, "gcuf_data", name + ".csv"), newline="", encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


CAMPUSES = {r["campus"]: r["name"] for r in read_csv("campuses")}      # {'MC': 'Main Campus', ...}


def path(site):
    return os.path.join(FOLDER, site.lower() + ".db")


# ---------- transactions ----------
@contextmanager
def open_db(*campuses):
    """Opens HQ, and also the given campuses, in one transaction.
    HQ tables have no prefix. Campus tables are MC.students, NC.students etc.
    No error: everything is saved. Error: nothing is saved."""
    con = sqlite3.connect(path("hq"), isolation_level=None)
    con.row_factory = sqlite3.Row
    try:
        for c in campuses:
            row = con.execute("SELECT is_online FROM sites WHERE campus = ?", (c,)).fetchone()
            if not row[0]:
                raise ProjectError(f"{CAMPUSES[c]} is offline")
            con.execute(f"ATTACH DATABASE ? AS {c}", (path(c),))
        con.execute("PRAGMA foreign_keys = ON")
        con.execute("BEGIN IMMEDIATE")
        try:
            yield con
            con.execute("COMMIT")
        except BaseException:
            con.execute("ROLLBACK")
            raise
    finally:
        con.close()


def online():
    """Codes of the campuses that are online."""
    with open_db() as con:
        return [r[0] for r in con.execute("SELECT campus FROM sites WHERE is_online = 1")]


# ---------- login ----------
def hash_password(password, salt=None):
    salt = salt or secrets.token_hex(16)
    return salt + "$" + hashlib.pbkdf2_hmac("sha256", password.encode(), salt.encode(), 200_000).hex()


def login(username, password):
    with open_db() as con:
        user = con.execute("SELECT * FROM users WHERE username = ?", (username,)).fetchone()
    if user is None or hash_password(password, user["password"].split("$")[0]) != user["password"]:
        raise ProjectError("Wrong username or password")
    return {"username": user["username"], "name": user["name"], "role": user["role"]}


# ---------- first run ----------
def is_ready():
    if not os.path.exists(path("hq")):
        return False
    con = sqlite3.connect(path("hq"))
    try:
        return con.execute("SELECT 1 FROM users WHERE role = 'student'").fetchone() is not None
    except sqlite3.DatabaseError:
        return False
    finally:
        con.close()


def setup():
    """The first run creates the six databases and fills them from the CSV files."""
    if is_ready():
        return
    if os.path.exists(FOLDER) and os.listdir(FOLDER):           # old data is kept under another name
        os.rename(FOLDER, FOLDER + "_old_" + datetime.now().strftime("%Y%m%d_%H%M%S"))
    os.makedirs(FOLDER, exist_ok=True)
    for site in ["hq", *CAMPUSES]:
        with open(os.path.join(HERE, "schema_hq.sql" if site == "hq" else "schema_campus.sql")) as f:
            con = sqlite3.connect(path(site))
            con.executescript(f.read().replace("SITE_CODE", site))
            con.close()
    with open_db() as con:
        con.executemany("INSERT INTO sites (campus, name) VALUES (?, ?)", CAMPUSES.items())
    with open_db(*CAMPUSES) as con:
        fill(con)


def fill(con):
    con.execute("INSERT INTO users VALUES ('admin', 'Admin', ?, 'admin')", (hash_password("admin123"),))
    for t in read_csv("teachers"):
        con.execute("INSERT INTO users VALUES (?, ?, ?, 'teacher')",
                    (t["teacher_id"], t["name"], hash_password("teacher123")))
    for c in read_csv("courses"):                               # REPLICATION: the same row at every site
        for site in ["main", *CAMPUSES]:
            con.execute(f"INSERT INTO {site}.courses VALUES (?, ?)", (c["course_id"], c["title"]))
    students = read_csv("students")
    first_password = hash_password("student123")                # the same for all, so it is hashed only once
    for s in students:                                          # FRAGMENTATION: phone to HQ, the rest to the campus
        con.execute("INSERT INTO users VALUES (?, ?, ?, 'student')", (s["student_id"], s["name"], first_password))
        con.execute("INSERT INTO student_private VALUES (?, ?)", (s["student_id"], s["phone"]))
        con.execute(f"INSERT INTO {s['campus']}.students VALUES (?, ?, ?, ?)",
                    (s["student_id"], s["name"], s["section"], s["campus"]))
    luck = random.Random(1)                                     # the attendance is invented
    weak = {s["student_id"] for s in students if luck.random() < 0.1}
    for number, c in enumerate(read_csv("classes")):
        class_id = f"{c['campus']}-{c['course_id']}"
        con.execute(f"INSERT INTO {c['campus']}.classes VALUES (?, ?, ?, ?)",
                    (class_id, c["course_id"], c["section"], c["teacher_id"]))
        for week in range(1, 9):                                # one class a week, in the last 8 weeks
            monday = date.today() - timedelta(days=date.today().weekday())
            day = str(monday - timedelta(weeks=week) + timedelta(days=number % 5))
            for s in students:
                if (s["campus"], s["section"]) == (c["campus"], c["section"]):
                    present = 60 if s["student_id"] in weak else 88
                    status = luck.choices(["Present", "Absent", "Late", "Leave"], [present, 92 - present, 5, 3])[0]
                    con.execute(f"INSERT INTO {c['campus']}.attendance VALUES (?, ?, ?, ?, 1)",
                                (class_id, s["student_id"], day, status))
                    con.execute("INSERT INTO attendance_copy VALUES (?, ?, ?, ?, ?, ?)",
                                (c["campus"], class_id, s["student_id"], s["name"], day, status))
