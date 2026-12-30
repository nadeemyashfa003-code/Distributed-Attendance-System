# Distributed Student Attendance Monitoring System

Semester project for Advanced Database Management Systems. Made with Python, Tkinter and SQLite 3.

Each of the five GCUF campuses has its own database (`mc.db`, `nc.db`, `ch.db`, `hf.db`, `sm.db`). HQ has one more (`hq.db`) with a copy of all attendance.

## Run

You need Python 3.9 or newer. Nothing else has to be installed, because Tkinter and SQLite come with Python. Extract the zip file first.

On Windows, double-click `run.bat`. On any system you can also type:

```
python app.py
```

| Login | Password | Can do |
|---|---|---|
| `admin` | `admin123` | Mark attendance, report, campuses |
| `T01` to `T15` | `teacher123` | Mark attendance of own classes |
| A student id, for example `MC-CS5A-01` | `student123` | See own attendance |

To start again with fresh data, close the app and delete the `data` folder.

## Rules

- The marking page opens with today's date.
- Attendance of today and the last 7 days can be changed. Older attendance can only be seen.
- For a future date only Leave can be marked.
- Below 75% is red, 75% to below 85% is yellow, 85% and above is green.
- Percentage = (Present + Late) / all classes until today.

## Files

| File | Member | Purpose |
|---|---|---|
| `database.py` | Yashfa | Databases, transactions, login |
| `attendance.py` | Zainab | Marking attendance, date rules, colors |
| `distributed.py` | Fatima | Sync, campus failure, report, backup |
| `app.py`, `ui.py` | All | The Tkinter window and its design |
| `pictures.zip` | All | Logo and campus photos. The app reads them from this file, do not extract it |
| `schema_hq.sql`, `schema_campus.sql` | All | Database scripts |
| `Module_1_Yashfa_Nadeem.docx` | Yashfa | Document of this module |
| `tests.py` | All | Tests. Run `python tests.py` |

## Data

The campuses and courses are real GCUF data. The 15 teachers, 150 students and their attendance are invented. The data is in the CSV files of the `gcuf_data` folder.
