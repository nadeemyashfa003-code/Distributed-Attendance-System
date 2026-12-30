"""Distributed Student Attendance Monitoring System
Run: python app.py"""
import tkinter as tk
from datetime import date, timedelta
from itertools import groupby
from tkinter import messagebox, ttk

import attendance
import database
import distributed
from database import CAMPUSES, ProjectError
from ui import (BLUE, COLORS, DARK, INK, LINE, NOW, PANEL, SOFT, STATUS_COLOR, WHITE, Scroll, button, font, picture,
                pill, set_style, table, text)

# the pages that each role may open
PAGES = {"admin": ["Classes", "Report", "Campuses"], "teacher": ["Classes"], "student": ["My attendance"]}


def check_page(user, page):
    """SECURITY: only a logged in user with the right role may open a page."""
    if user is None or page not in PAGES[user["role"]]:
        raise ProjectError("You are not allowed to open this page")


class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("GCUF Attendance")
        self.geometry("1200x690")
        self.minsize(1000, 600)
        set_style(self)
        self.iconphoto(True, picture("logo"))
        self.campus, self.user, self.changed, self.notes = "MC", None, False, []
        self.configure(bg=BLUE)
        self.back = tk.Label(self, bd=0, bg=BLUE)                        # the photo behind everything
        self.back.place(relx=0.5, rely=1, anchor="s")
        self.header = tk.Frame(self, bg=DARK)
        self.panel = tk.Frame(self, bg=PANEL)
        self.bind("<Configure>", lambda e: e.widget is self and self.photo())
        self.protocol("WM_DELETE_WINDOW", lambda: self.may_leave() and self.destroy())
        try:
            self.state("zoomed")                                # full screen on Windows
        except tk.TclError:
            pass
        self.login_page()

    # ---------- window ----------
    def report_callback_exception(self, kind, error, trace):
        """The reason of an error is shown at the top of the page."""
        if isinstance(error, ProjectError):
            self.notes.append((str(error), "red"))
            self.show_notes()
        else:
            super().report_callback_exception(kind, error, trace)
            messagebox.showerror("Error", str(error))

    def photo(self):
        """The photo that fits the size of the window best."""
        width = next((w for w in (1366, 1536, 1920) if w >= self.winfo_width() and w * 9 / 16 >= self.winfo_height()), 1920)
        self.back.configure(image=picture(f"{self.campus}_{width}"))

    def may_leave(self):
        if self.changed and not messagebox.askyesno("Not saved", "The attendance is not saved. Leave this page?"):
            return False
        self.changed = False
        return True

    def new_panel(self, campus="MC", full=True):
        """An empty panel in the middle, on the photo of the campus."""
        self.panel.destroy()
        for key in ("<Key>", "<Return>"):
            self.unbind(key)
        self.campus = campus if campus in CAMPUSES else "MC"
        self.photo()
        self.panel = tk.Frame(self, bg=PANEL, padx=26, pady=18)
        self.panel.place(relx=0.5, y=74, anchor="n", width=940, **({"relheight": 1, "height": -92} if full else {}))
        self.message = tk.Frame(self.panel, bg=PANEL)
        self.message.pack(fill="x")
        self.show_notes()
        return self.panel

    def show_notes(self):
        for old in self.message.winfo_children():
            old.destroy()
        for words, color in self.notes:
            bg, fg = COLORS[color]
            tk.Label(self.message, text=words, font=font(15), bg=bg, fg=fg, anchor="w", padx=12, pady=6).pack(fill="x", pady=(0, 6))
        self.notes = []

    def make_header(self):
        self.header.destroy()
        self.header = tk.Frame(self, bg=DARK, height=56)
        self.header.place(x=0, y=0, relwidth=1, height=56)
        tk.Label(self.header, image=picture("logo_small"), bg=DARK).pack(side="left", padx=(18, 8))
        tk.Label(self.header, text="GCUF Attendance", font=font(17, True), bg=DARK, fg=WHITE).pack(side="left", padx=(0, 14))
        for page in PAGES[self.user["role"]]:
            button(self.header, page, lambda p=page: self.open(p), DARK, WHITE).pack(side="left")
        button(self.header, "Logout", self.logout, DARK, WHITE).pack(side="right", padx=(0, 12))
        tk.Label(self.header, text=self.user["name"], font=font(15), bg=DARK, fg=WHITE).pack(side="right")

    def open(self, page, **choice):
        if not self.may_leave():
            return
        check_page(self.user, page)
        {"Classes": self.classes_page, "Report": self.report_page, "Campuses": self.campuses_page,
         "My attendance": self.student_page}[page](**choice)

    # ---------- login ----------
    def login_page(self):
        self.header.place_forget()
        box = self.new_panel(full=False)
        box.configure(bg=WHITE, padx=32, pady=26)
        self.message.configure(bg=WHITE)
        box.place_configure(rely=0.5, y=0, anchor="center", width=380)
        tk.Label(box, image=picture("logo"), bg=WHITE).pack()
        text(box, "GCUF Attendance", 27, True, anchor="center", pady=(8, 0))
        text(box, "Government College University Faisalabad", 14, color=SOFT, anchor="center", pady=(0, 14))
        fields = []
        for words, hide in (("Username or student id", ""), ("Password", "*")):
            text(box, words)
            field = tk.Entry(box, font=font(16), show=hide, relief="flat", bg=WHITE, fg=INK, highlightthickness=1,
                             highlightbackground="#aeb7c6", highlightcolor=BLUE)
            field.pack(fill="x", ipady=6, pady=(3, 12))
            fields.append(field)

        def enter(event=None):
            password = fields[1].get()
            fields[1].delete(0, "end")
            self.user = database.login(fields[0].get().strip(), password)
            self.make_header()
            self.open(PAGES[self.user["role"]][0])

        button(box, "Login", enter, BLUE, WHITE).pack(fill="x", pady=(6, 0))
        self.bind("<Return>", enter)
        fields[0].focus_set()

    def logout(self):
        if self.may_leave():
            self.user = None
            self.login_page()

    # ---------- classes ----------
    def classes_page(self):
        classes = attendance.my_classes(self.user)
        campuses = {c["campus"] for c in classes}
        one = len(campuses) == 1                                # a teacher has one campus, the admin has five
        panel = self.new_panel(campuses.pop() if one else "MC", full=not one)
        text(panel, date.today().strftime("%A, %d %B"), 26, True)
        if not classes:
            text(panel, "No classes to show. The campus may be offline.")
        if one or not classes:
            area = panel
        else:
            scroll = Scroll(panel)
            scroll.pack(fill="both", expand=True)
            area = scroll.inside
        for campus, rows in groupby(classes, key=lambda c: c["campus"]):
            place = tk.Frame(area, bg=PANEL)
            place.pack(fill="x", pady=(14, 8))
            if not one:
                tk.Label(place, image=picture(campus + "_small"), bd=0).pack(side="left", padx=(0, 16))
            text(place, CAMPUSES[campus], 19, True, side="left")
            cards = tk.Frame(area, bg=PANEL)
            cards.pack(fill="x")
            cards.columnconfigure((0, 1, 2), weight=1, uniform="card")
            for i, c in enumerate(rows):
                self.card(cards, c).grid(row=i // 3, column=i % 3, sticky="nsew", padx=(0, 10), pady=(0, 10))

    def card(self, parent, c):
        done = c["marked"] >= c["students"]
        words = "Marked today" if done else f"{c['marked']} of {c['students']} marked today" if c["marked"] else "Not marked today"
        box = tk.Frame(parent, bg=WHITE, padx=14, pady=10, cursor="hand2", highlightthickness=1, highlightbackground=LINE)
        text(box, c["title"], 15, True).configure(wraplength=240)
        text(box, f"{c['section']}, {c['students']} students", 14, color=SOFT)
        text(box, words, 13, color=COLORS["green" if done else "red"][1])
        for widget in (box, *box.winfo_children()):
            widget.bind("<Button-1>", lambda e: self.mark_page(c["class_id"]))
        box.bind("<Enter>", lambda e: box.configure(highlightbackground=BLUE))
        box.bind("<Leave>", lambda e: box.configure(highlightbackground=LINE))
        return box

    # ---------- marking ----------
    def mark_page(self, class_id, day=None):
        if not self.may_leave():
            return
        day = day or str(date.today())                          # today is chosen automatically
        info, students = attendance.class_page(self.user, class_id, day)
        kind = attendance.day_type(day)
        panel = self.new_panel(class_id[:2])
        top = tk.Frame(panel, bg=PANEL)
        top.pack(fill="x")
        button(top, "Back", lambda: self.open("Classes")).pack(side="right")
        text(top, info["title"], 26, True)
        text(top, f"{info['section']}, {CAMPUSES[class_id[:2]]}", 14, color=SOFT)
        self.dates(panel, class_id, day, kind)
        self.marks = {s["student_id"]: s["status"] or "" for s in students}
        self.order, self.rows, self.current = list(self.marks), [], 0
        nice_day = date.fromisoformat(day).strftime("%A, %d %B")
        if kind == "open":
            tools = tk.Frame(panel, bg=PANEL)
            tools.pack(fill="x", pady=(0, 8))
            button(tools, "Mark all present", self.all_present).pack(side="left")
            text(tools, "or press  P  A  L  V (leave)  to mark and go to the next student", 14, color=SOFT, side="left", padx=12)
            self.bind("<Key>", self.key)
        else:
            words = "is a future date. Only leave can be marked." if kind == "future" else "is more than one week ago. It can be seen but not changed."
            tk.Label(panel, text=f"{nice_day} {words}", font=font(15), bg=NOW, fg=INK, anchor="w", padx=12, pady=6).pack(fill="x", pady=(0, 8))
        if kind != "locked":
            bottom = tk.Frame(panel, bg=PANEL)
            bottom.pack(side="bottom", fill="x", pady=(10, 0))
            self.count = text(bottom, "", 15, side="left")
            button(bottom, "Save attendance", lambda: self.save(class_id, day), BLUE, WHITE).pack(side="right")
        self.sheet = Scroll(panel)
        self.sheet.pack(fill="both", expand=True)
        for number, s in enumerate(students):
            self.student_row(number, s, kind)
        self.focus_set()
        if kind != "locked":
            self.show_count(kind)
        if kind == "open":
            self.go(next((i for i, sid in enumerate(self.order) if not self.marks[sid]), 0))

    def dates(self, panel, class_id, day, kind):
        """The last week and today as buttons, and a list of the next days for leave."""
        strip = tk.Frame(panel, bg=PANEL)
        strip.pack(fill="x", pady=10)
        for d in attendance.day_strip():
            on = str(d) == day
            words = ("Today" if d == date.today() else d.strftime("%a")) + "\n" + d.strftime("%d %b")
            b = button(strip, words, lambda d=d: self.mark_page(class_id, str(d)), BLUE if on else WHITE, WHITE if on else INK)
            b.configure(padx=8, pady=3, font=font(13, True))
            b.pack(side="left", padx=(0, 5))
        future = {(date.today() + timedelta(days=n)).strftime("%a, %d %b"): str(date.today() + timedelta(days=n)) for n in range(1, 31)}
        box = tk.Frame(strip, bg=PANEL)
        box.pack(side="right")
        text(box, "Leave in advance", 13, color=SOFT)
        choice = ttk.Combobox(box, values=list(future), state="readonly", width=13, font=font(14))
        choice.set(next((k for k, v in future.items() if v == day), "Choose a date"))
        choice.pack()
        choice.bind("<<ComboboxSelected>>", lambda e: self.mark_page(class_id, future[choice.get()]))

    def student_row(self, number, s, kind):
        row = tk.Frame(self.sheet.inside, bg=WHITE, padx=10, pady=5, highlightthickness=1, highlightbackground=LINE)
        row.pack(fill="x")
        tk.Label(row, text=number + 1, font=font(14), fg=SOFT, bg=WHITE, width=3).pack(side="left")
        name = tk.Frame(row, bg=WHITE)
        name.pack(side="left", padx=8)
        text(name, s["name"], 15, True)
        text(name, s["student_id"], 12, color=SOFT)
        row.choices = {}
        for status in reversed(attendance.STATUS):              # packed from the right side
            b = tk.Label(row, text=status, font=font(14, True), width=8, pady=6, highlightthickness=1, highlightbackground=LINE)
            b.pack(side="right", padx=(5, 0))
            row.choices[status] = b
            if kind == "open" or (kind == "future" and status == "Leave"):
                b.configure(cursor="hand2")
                b.bind("<Button-1>", lambda e, status=status: self.mark(number, status, kind))
        pill(row, s["percent"], attendance.color(s["percent"])).pack(side="right", padx=8)
        self.rows.append(row)
        self.paint(number)

    def paint(self, number):
        """Shows the chosen status of one student in its colour."""
        chosen = self.marks[self.order[number]]
        for status, b in self.rows[number].choices.items():
            on = status == chosen
            b.configure(bg=STATUS_COLOR[status] if on else WHITE, fg=WHITE if on else SOFT)

    def mark(self, number, status, kind="open"):
        sid = self.order[number]
        if kind == "future" and self.marks[sid] == status:      # a second click cancels the leave
            status = ""
        self.marks[sid] = status
        self.changed = True
        self.paint(number)
        self.show_count(kind)
        if kind == "open":
            self.go(number + 1)

    def all_present(self):
        for number, sid in enumerate(self.order):
            self.marks[sid] = "Present"
            self.paint(number)
        self.changed = True
        self.show_count()
        self.go(0)

    def go(self, number):
        """Moves the blue line to a student."""
        def background(row, color):
            for widget in (row, *row.winfo_children()[:2], *row.winfo_children()[1].winfo_children()):
                widget.configure(bg=color)
        background(self.rows[self.current], WHITE)
        self.current = max(0, min(number, len(self.rows) - 1))
        background(self.rows[self.current], NOW)
        self.sheet.see(self.rows[self.current])

    def key(self, event):
        status = {"p": "Present", "a": "Absent", "l": "Late", "v": "Leave"}.get(event.keysym.lower())
        if status:
            self.mark(self.current, status)
        elif event.keysym in ("Up", "Down"):
            self.go(self.current + (1 if event.keysym == "Down" else -1))

    def show_count(self, kind="open"):
        chosen = list(self.marks.values())
        left = chosen.count("")
        words = ", ".join(f"{s} {chosen.count(s)}" for s in attendance.STATUS) + (f".   {left} left" if left else "")
        self.count.configure(text=f"{chosen.count('Leave')} on leave" if kind == "future" else words)

    def save(self, class_id, day):
        """The whole class is saved in one step."""
        future = attendance.day_type(day) == "future"
        attendance.save(self.user, class_id, day, {sid: s for sid, s in self.marks.items() if s or future})
        self.changed = False
        self.notes.append(("Attendance saved", "green"))
        self.mark_page(class_id, day)

    # ---------- student ----------
    def student_page(self):
        live, courses, dates = attendance.my_attendance(self.user)
        campus = self.user["username"][:2]
        panel = self.new_panel(campus)
        text(panel, self.user["name"], 26, True)
        text(panel, f"{self.user['username']}, {CAMPUSES[campus]}", 14, color=SOFT, pady=(0, 10))
        if not live:
            tk.Label(panel, text="Your campus is offline. This is the last copy from HQ.", font=font(15), bg=NOW, fg=INK,
                     anchor="w", padx=12, pady=6).pack(fill="x", pady=(0, 8))
        text(panel, "Click the arrow of a course to see its dates. Below 75% is red, 75% to below 85% is yellow, 85% and above is green.", 13,
             color=SOFT, side="bottom", pady=(8, 0))
        frame, t = table(panel, [("Present", 80), ("Late", 80), ("Absent", 80), ("Leave", 80), ("Attendance", 100)], ("Course", 380))
        frame.pack(fill="both", expand=True)
        for c in courses:
            t.insert("", "end", c["class_id"], text=" " + c["title"], tags=attendance.color(c["percent"]),
                     values=(c["present"], c["late"], c["absent"], c["on_leave"], f"{c['percent']:g}%"))
        for d in dates:
            t.insert(d["class_id"], "end", text=" " + date.fromisoformat(d["class_date"]).strftime("%a, %d %b %Y") + "   " + d["status"])

    # ---------- admin ----------
    def report_page(self, campus="All", color=None):
        rows = distributed.report(campus)
        panel = self.new_panel(campus)
        text(panel, "Attendance report", 26, True)
        text(panel, "From the copy at HQ. Sync first to see the newest attendance.", 14, color=SOFT, pady=(0, 10))
        line = tk.Frame(panel, bg=PANEL)
        line.pack(fill="x", pady=(0, 8))
        for code, name in {"All": "All campuses", **CAMPUSES}.items():
            on = code == campus
            button(line, name.replace(" Campus", ""), lambda c=code: self.open("Report", campus=c), BLUE if on else WHITE,
                   WHITE if on else INK).pack(side="left", padx=(0, 6))
        line = tk.Frame(panel, bg=PANEL)
        line.pack(fill="x", pady=(0, 8))
        for name, words in (("red", "below 75%"), ("yellow", "from 75% to 85%"), ("green", "at 85% or more")):
            n = sum(attendance.color(r["percent"]) == name for r in rows)
            button(line, f"{n} {words}", lambda x=name: self.open("Report", campus=campus, color=x), *COLORS[name]).pack(side="left", padx=(0, 6))
        if color:
            button(line, "Show all", lambda: self.open("Report", campus=campus)).pack(side="left")
        frame, t = table(panel, [("Student id", 120), ("Name", 170), ("Class", 120), ("Present", 70), ("Late", 60), ("Absent", 70),
                                 ("Leave", 60), ("Attendance", 90)])
        frame.pack(fill="both", expand=True)
        for r in rows:
            if color in (None, attendance.color(r["percent"])):
                t.insert("", "end", tags=attendance.color(r["percent"]), values=(
                    r["student_id"], r["name"], r["class_id"], r["present"], r["late"], r["absent"], r["on_leave"], f"{r['percent']:g}%"))

    def campuses_page(self, campus=None):
        students = distributed.students(campus) if campus else []
        panel = self.new_panel(campus, full=bool(campus))
        text(panel, "Campuses", 26, True)
        text(panel, "Each campus has its own database. Sync copies new attendance to HQ.", 14, color=SOFT, pady=(0, 10))
        line = tk.Frame(panel, bg=PANEL)
        line.pack(fill="x", pady=(0, 10))
        button(line, "Sync to HQ", self.sync, BLUE, WHITE).pack(side="left", padx=(0, 6))
        button(line, "Backup", self.backup).pack(side="left", padx=(0, 6))
        button(line, "Restore", self.restore).pack(side="left", padx=(0, 6))
        button(line, "Students of all campuses", lambda: self.open("Campuses", campus="All")).pack(side="right")
        grid = tk.Frame(panel, bg=WHITE, padx=12, pady=6, highlightthickness=1, highlightbackground=LINE)
        grid.pack(fill="x")
        grid.columnconfigure(1, weight=1)
        for i, words in enumerate(("Campus", "", "Database", "Status", "Waiting for sync")):
            tk.Label(grid, text=words, font=font(13, True), fg=SOFT, bg=WHITE).grid(row=0, column=i, sticky="w", padx=6)
        for i, s in enumerate(distributed.campus_status(), 1):
            up = s["status"] == "ONLINE"
            bg, fg = COLORS["green" if up else "red"]
            cells = [tk.Label(grid, image=picture(s["campus"] + "_tiny"), bd=0),
                     tk.Label(grid, text=s["name"], font=font(15, True), bg=WHITE, fg=INK),
                     tk.Label(grid, text=s["campus"].lower() + ".db", font=font(15), bg=WHITE, fg=INK),
                     tk.Label(grid, text=s["status"].capitalize(), font=font(14, True), bg=bg, fg=fg, width=8, pady=2),
                     tk.Label(grid, text=s["waiting_for_sync"], font=font(15), bg=WHITE, fg=INK),
                     button(grid, "Students", lambda c=s["campus"]: self.open("Campuses", campus=c)),
                     button(grid, "Turn off" if up else "Turn on", lambda c=s["campus"]: self.switch(c))]
            for j, cell in enumerate(cells):
                cell.grid(row=i, column=j, sticky="ew" if j == 6 else "w", padx=6, pady=3)
        if campus:
            text(panel, f"{CAMPUSES.get(campus, 'All campuses')}: {len(students)} students", 17, True, pady=(12, 6))
            frame, t = table(panel, [("Student id", 130), ("Name", 200), ("Section", 100), ("Campus", 170), ("Phone (from HQ)", 150)], height=4)
            frame.pack(fill="both", expand=True)
            for s in students:
                t.insert("", "end", values=(s["student_id"], s["name"], s["section"], CAMPUSES[s["campus"]], s["phone"]))

    def sync(self):
        check_page(self.user, "Campuses")
        result = distributed.sync()
        self.notes.append((f"Sync finished: {sum(r['rows_copied'] for r in result)} rows copied to HQ", "green"))
        for r in result:
            if r["result"] != "OK":
                self.notes.append((f"{r['result']}. Its rows will be copied in the next sync.", "red"))
        self.open("Campuses")

    def switch(self, campus):
        check_page(self.user, "Campuses")
        distributed.switch(campus)
        self.open("Campuses")

    def backup(self):
        check_page(self.user, "Campuses")
        distributed.backup()
        self.notes.append(("Backup of all six databases is saved", "green"))
        self.open("Campuses")

    def restore(self):
        check_page(self.user, "Campuses")
        if messagebox.askyesno("Restore", "Go back to the last backup? Newer changes will be lost."):
            distributed.restore()
            self.notes.append(("The last backup is restored", "green"))
            self.open("Campuses")


if __name__ == "__main__":
    database.setup()                                            # creates the databases on the first run
    App().mainloop()
