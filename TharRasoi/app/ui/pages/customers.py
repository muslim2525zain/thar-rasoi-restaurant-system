"""Customer information: search, add, edit and delete."""
from __future__ import annotations

import re
from tkinter import messagebox

import customtkinter as ctk

from ...database import DatabaseError
from ...services import money
from ..page import Page
from ..theme import C, F
from ..widgets import Table, button, card, entry, field, label

PHONE_RE = re.compile(r"^[0-9+\-\s()]{7,20}$")
EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


class CustomersPage(Page):
    title = "Customer Information"
    subtitle = "Keep guest details so repeat orders and spending are easy to find."

    def __init__(self, parent, ctx, shell):
        super().__init__(parent, ctx, shell)
        self.selected_id: int | None = None
        self.body.grid_columnconfigure(0, weight=3, uniform="c")
        self.body.grid_columnconfigure(1, weight=2, uniform="c")
        self.body.grid_rowconfigure(0, weight=1)

        left = card(self.body)
        left.grid(row=0, column=0, sticky="nsew", padx=(0, 10))
        left.grid_columnconfigure(0, weight=1)
        left.grid_rowconfigure(1, weight=1)
        self.search = entry(left, "Search by name, phone or email", width=10)
        self.search.grid(row=0, column=0, sticky="ew", padx=16, pady=(16, 10))
        self.search.bind("<KeyRelease>", lambda _e: self._refresh())
        self.table = Table(left, [("name", "Name", 150, "w"), ("phone", "Phone", 120, "w"),
                                  ("bills", "Bills", 50, "e"), ("spent", "Spent", 90, "e")],
                           height=12, on_select=self._load_selected, empty="No customers yet.")
        self.table.grid(row=1, column=0, sticky="nsew", padx=14, pady=(0, 14))

        right = card(self.body)
        right.grid(row=0, column=1, sticky="nsew", padx=(10, 0))
        right.grid_columnconfigure(0, weight=1)
        self.form_title = label(right, "New customer", "heading", C.BROWN)
        self.form_title.grid(row=0, column=0, sticky="w", padx=20, pady=(16, 10))
        f, self.name = field(right, "Name", placeholder="Full name")
        f.grid(row=1, column=0, sticky="ew", padx=20, pady=(0, 10))
        f, self.phone = field(right, "Phone", placeholder="e.g. 0300-1234567")
        f.grid(row=2, column=0, sticky="ew", padx=20, pady=(0, 10))
        f, self.email = field(right, "Email", placeholder="optional")
        f.grid(row=3, column=0, sticky="ew", padx=20, pady=(0, 10))
        label(right, "Notes", "smallb", C.MUTED).grid(row=4, column=0, sticky="w", padx=20)
        self.notes = ctk.CTkTextbox(right, height=84, font=F("body"), fg_color=C.FIELD, text_color=C.TEXT,
                                    border_color=C.BORDER, border_width=1, corner_radius=10)
        self.notes.grid(row=5, column=0, sticky="ew", padx=20, pady=(4, 0))
        self.msg = label(right, "", "small", C.DANGER, anchor="w", wraplength=330, justify="left")
        self.msg.grid(row=6, column=0, sticky="ew", padx=20, pady=(8, 0))
        row = ctk.CTkFrame(right, fg_color="transparent")
        row.grid(row=7, column=0, sticky="ew", padx=20, pady=(8, 18))
        row.grid_columnconfigure((0, 1), weight=1)
        self.save_btn = button(row, "Save customer", self._save, "gold", height=40)
        self.save_btn.grid(row=0, column=0, columnspan=2, sticky="ew")
        button(row, "New", self._clear, "ghost", height=36).grid(row=1, column=0, sticky="ew", padx=(0, 5), pady=(8, 0))
        self.delete_btn = button(row, "Delete", self._delete, "danger", height=36)
        self.delete_btn.grid(row=1, column=1, sticky="ew", padx=(5, 0), pady=(8, 0))
        self.delete_btn.configure(state="disabled")

    def on_show(self):
        self._refresh()

    def _refresh(self):
        rows = self.ctx.db.list_customers(self.search.get())
        self.table.set_rows([(r["name"], r["phone"], r["bills"], money(r["spent"])) for r in rows],
                            [r["id"] for r in rows])
        self._cache = {r["id"]: r for r in rows}

    def _load_selected(self, iid):
        if iid is None:
            return
        row = self._cache.get(int(iid))
        if not row:
            return
        self.selected_id = row["id"]
        self.form_title.configure(text="Edit customer")
        self.save_btn.configure(text="Update customer")
        self.delete_btn.configure(state="normal")
        for widget, value in ((self.name, row["name"]), (self.phone, row["phone"]), (self.email, row["email"])):
            widget.delete(0, "end")
            widget.insert(0, value)
        self.notes.delete("1.0", "end")
        self.notes.insert("1.0", row["notes"])
        self.msg.configure(text="")

    def _clear(self):
        self.selected_id = None
        self.form_title.configure(text="New customer")
        self.save_btn.configure(text="Save customer")
        self.delete_btn.configure(state="disabled")
        for widget in (self.name, self.phone, self.email):
            widget.delete(0, "end")
        self.notes.delete("1.0", "end")
        self.msg.configure(text="")
        self.table.clear_selection()

    def _save(self):
        name = " ".join(self.name.get().split())
        phone, email = self.phone.get().strip(), self.email.get().strip()
        notes = self.notes.get("1.0", "end").strip()
        problem = None
        if len(name) < 2:
            problem = "Enter the customer's name."
        elif phone and not PHONE_RE.match(phone):
            problem = "Phone can contain digits, spaces, + - ( ) and must be 7-20 characters."
        elif email and not EMAIL_RE.match(email):
            problem = "That email address does not look right."
        if problem:
            self.msg.configure(text=problem, text_color=C.DANGER)
            return
        try:
            if self.selected_id is None:
                self.ctx.db.add_customer(name, phone, email, notes)
                self.ctx.toast(f"{name} added.", "ok")
            else:
                self.ctx.db.update_customer(self.selected_id, name, phone, email, notes)
                self.ctx.toast(f"{name} updated.", "ok")
        except DatabaseError as exc:
            self.msg.configure(text=str(exc), text_color=C.DANGER)
            return
        self._clear()
        self._refresh()

    def _delete(self):
        if self.selected_id is None:
            return
        name = self.name.get()
        if messagebox.askyesno("Delete customer", f"Delete {name}? Their past orders stay in the sales history.",
                               parent=self.winfo_toplevel()):
            self.ctx.db.delete_customer(self.selected_id)
            self.ctx.toast(f"{name} deleted.", "ok")
            self._clear()
            self._refresh()
