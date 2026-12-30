"""Small Tkinter helpers for the design: colours, pictures, buttons and lists"""
import os
import tkinter as tk
import zipfile
from tkinter import ttk

from database import HERE

BLUE, DARK, PANEL, WHITE = "#27408b", "#1d3d78", "#f3f5f9", "#ffffff"
INK, SOFT, LINE, NOW = "#1b2437", "#5c667a", "#dce1ea", "#dfe7fb"
# name: (background, text)
COLORS = {"red": ("#fbe3e1", "#b3261e"), "yellow": ("#ffedb8", "#7a5200"),
          "green": ("#d8f0df", "#1b6b3a"), "none": (WHITE, SOFT)}
STATUS_COLOR = {"Present": "#1b6b3a", "Absent": "#b3261e", "Late": "#8a5a00", "Leave": "#5b3f9e"}
pictures = {}           # Tkinter needs a saved reference to every picture


def font(size=15, bold=False):
    return ("Segoe UI", -size, "bold" if bold else "normal")


def picture(name):
    if name not in pictures:
        with zipfile.ZipFile(os.path.join(HERE, "pictures.zip")) as z:      # the logo and the campus photos
            pictures[name] = tk.PhotoImage(data=z.read(name + ".png"))
    return pictures[name]


def text(parent, words, size=15, bold=False, color=INK, **pack):
    label = tk.Label(parent, text=words, font=font(size, bold), fg=color, bg=parent["bg"], justify="left", anchor="w")
    label.pack(**{"anchor": "w", **pack})
    return label


def button(parent, words, command, bg=WHITE, fg=INK):
    b = tk.Button(parent, text=words, command=command, font=font(14, True), bg=bg, fg=fg, activebackground=NOW,
                  activeforeground=INK, relief="flat", bd=0, padx=14, pady=6, cursor="hand2",
                  highlightthickness=1, highlightbackground=LINE if bg == WHITE else bg)
    return b


def pill(parent, percent, color):
    """The percentage on its colour."""
    bg, fg = COLORS[color]
    return tk.Label(parent, text="" if percent is None else f"{percent:g}%", font=font(14, True), bg=bg, fg=fg,
                    width=7, pady=3)


class Scroll(tk.Frame):
    """A frame that can be scrolled. The widgets go in .inside"""

    def __init__(self, parent):
        super().__init__(parent, bg=parent["bg"])
        self.canvas = tk.Canvas(self, bg=self["bg"], highlightthickness=0)
        bar = ttk.Scrollbar(self, command=self.canvas.yview)
        self.canvas.configure(yscrollcommand=bar.set)
        bar.pack(side="right", fill="y")
        self.canvas.pack(side="left", fill="both", expand=True)
        self.inside = tk.Frame(self.canvas, bg=self["bg"])
        window = self.canvas.create_window(0, 0, window=self.inside, anchor="nw")
        self.inside.bind("<Configure>", lambda e: self.canvas.configure(scrollregion=self.canvas.bbox("all")))
        self.canvas.bind("<Configure>", lambda e: self.canvas.itemconfigure(window, width=e.width))
        for event in ("<MouseWheel>", "<Button-4>", "<Button-5>"):      # Windows, and the two of Linux
            self.canvas.bind_all(event, self.wheel)

    def wheel(self, event):
        if self.canvas.winfo_exists() and self.inside.winfo_height() > self.canvas.winfo_height():
            up = event.num == 4 or event.delta > 0
            self.canvas.yview_scroll(-3 if up else 3, "units")

    def see(self, widget):
        """Moves the list so that this widget can be seen."""
        self.update_idletasks()
        total, height = self.inside.winfo_height(), self.canvas.winfo_height()
        top, bottom = widget.winfo_y(), widget.winfo_y() + widget.winfo_height()
        if top < self.canvas.canvasy(0):
            self.canvas.yview_moveto(top / total)
        elif bottom > self.canvas.canvasy(0) + height:
            self.canvas.yview_moveto((bottom - height) / total)


def table(parent, columns, tree=None, height=10):
    """columns = [(title, width), ...]. tree = (title, width) of a first column that can be opened."""
    frame = tk.Frame(parent, bg=LINE, padx=1, pady=1)
    t = ttk.Treeview(frame, columns=[c[0] for c in columns], height=height, show="tree headings" if tree else "headings")
    if tree:
        t.heading("#0", text=tree[0], anchor="w")
        t.column("#0", width=tree[1])
    for title, width in columns:
        t.heading(title, text=title, anchor="w")
        t.column(title, width=width, anchor="w")
    for name, (bg, fg) in COLORS.items():
        t.tag_configure(name, background=bg, foreground=fg)
    bar = ttk.Scrollbar(frame, command=t.yview)
    t.configure(yscrollcommand=bar.set)
    bar.pack(side="right", fill="y")
    t.pack(side="left", fill="both", expand=True)
    return frame, t


def set_style(window):
    style = ttk.Style(window)
    style.theme_use("clam")
    style.configure("Treeview", font=font(14), rowheight=30, background=WHITE, fieldbackground=WHITE, foreground=INK, borderwidth=0)
    style.configure("Treeview.Heading", font=font(13, True), background="#e6eaf3", foreground=SOFT, relief="flat", padding=6)
    style.map("Treeview", background=[("selected", BLUE)], foreground=[("selected", WHITE)])
    style.map("Treeview.Heading", background=[("active", "#e6eaf3")])
    style.configure("TScrollbar", background="#c3cbdb", troughcolor=PANEL, bordercolor=PANEL, arrowcolor=SOFT)
    style.configure("TCombobox", padding=5, bordercolor=LINE, arrowcolor=SOFT, background=WHITE)
    style.map("TCombobox", fieldbackground=[("readonly", WHITE)], foreground=[("readonly", INK)],
              selectbackground=[("readonly", WHITE)], selectforeground=[("readonly", INK)])
    window.option_add("*TCombobox*Listbox.font", font(14))
