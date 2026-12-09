"""Welcome screen."""
from __future__ import annotations

from datetime import datetime
from tkinter import filedialog

import customtkinter as ctk

from ...asm_bridge import CATEGORIES
from ...config import TAGLINE, load_settings, save_settings
from ...services import money
from ..page import Page
from ..theme import C, ICONS
from ..widgets import PhotoFrame, button, card, label, stat_card

BLURBS = {1: "Parathas, chilla, halwa puri and hot drinks.",
          2: "Rotis, sabzis, dal, rice and raita.",
          3: "Light dinners and Thar specials like Kofta and Thari Kuri."}


class HomePage(Page):
    title = "Today at Thar Rasoi"

    def __init__(self, parent, ctx, shell):
        super().__init__(parent, ctx, shell)
        # The body scrolls, so the page also works on short laptop screens.
        self.body.destroy()
        self.body = ctk.CTkScrollableFrame(self, fg_color="transparent", scrollbar_button_color=C.BORDER,
                                           scrollbar_button_hover_color=C.GOLD, corner_radius=0)
        self.body.grid(row=1, column=0, sticky="nsew", padx=(34, 20), pady=(0, 18))
        self.body.grid_columnconfigure((0, 1, 2, 3), weight=1, uniform="stat")

        hero = card(self.body)
        hero.grid(row=0, column=0, columnspan=4, sticky="ew")
        hero.grid_columnconfigure(0, weight=1)
        hero.grid_columnconfigure(1, minsize=380)
        left = ctk.CTkFrame(hero, fg_color="transparent")
        left.grid(row=0, column=0, sticky="nsew", padx=30, pady=18)
        self.greeting = label(left, "", "display", C.TEXT, wraplength=420, justify="left", anchor="w")
        self.greeting.pack(anchor="w")
        label(left, TAGLINE + ". Take orders, bill tables and keep the day's sales in one place.", "body", C.MUTED,
              wraplength=420, justify="left").pack(anchor="w", pady=(6, 14))
        row = ctk.CTkFrame(left, fg_color="transparent")
        row.pack(anchor="w")
        button(row, "Take a new order", lambda: shell.show("orders"), "gold", width=160, height=42).pack(side="left")
        button(row, "See today's sales", lambda: shell.show("sales"), "ghost", width=160, height=42).pack(
            side="left", padx=10)
        self.status = label(left, "", "small", C.MUTED, wraplength=420, justify="left", anchor="w")
        self.status.pack(anchor="w", pady=(14, 0))
        self.locate = button(left, "Locate DOSBox...", self._locate_dosbox, "ghost", width=150, height=30)
        PhotoFrame(hero, "hero", aspect=16 / 9, radius=12, group="hero", label_text="Thar Rasoi",
                   max_width=440).grid(row=0, column=1, sticky="new", padx=(0, 18), pady=18)

        self.stats = {}
        for col, (key, title, icon) in enumerate((("open_orders", "Open orders", ICONS["orders"]),
                                                   ("today_revenue", "Today's sales", ICONS["sales"]),
                                                   ("today_bills", "Bills today", ICONS["billing"]),
                                                   ("customers", "Customers", ICONS["customers"]))):
            frame, value, _note = stat_card(self.body, title, "0", "", icon)
            frame.grid(row=1, column=col, sticky="ew", padx=(0 if col == 0 else 7, 0 if col == 3 else 7), pady=12)
            self.stats[key] = value

        cats = ctk.CTkFrame(self.body, fg_color="transparent")
        cats.grid(row=2, column=0, columnspan=4, sticky="new")
        cats.grid_columnconfigure((0, 1, 2), weight=1, uniform="cat")
        self.cat_notes = {}
        for col, (cat, name) in enumerate(CATEGORIES.items()):
            frame = card(cats)
            frame.grid(row=0, column=col, sticky="nsew", padx=(0 if col == 0 else 7, 0 if col == 2 else 7))
            button(frame, f"Open {name.lower()} menu", lambda k=name.lower(): shell.show(k), "primary",
                   height=36).pack(side="bottom", anchor="w", padx=20, pady=(0, 18))
            PhotoFrame(frame, name.lower(), aspect=3.0, radius=13, corners="top", group=name.lower(),
                       label_text=name, max_width=560, bg=C.BG).pack(fill="x", padx=1, pady=(1, 0))
            label(frame, f"{ICONS[name.lower()]}  {name}", "heading", C.BROWN).pack(anchor="w", padx=20, pady=(14, 0))
            label(frame, BLURBS[cat], "body", C.MUTED, wraplength=250, justify="left").pack(anchor="w", padx=20, pady=(4, 0))
            note = label(frame, "", "smallb", C.GOLD_TEXT)
            note.pack(anchor="w", padx=20, pady=(6, 14))
            self.cat_notes[cat] = note
        ctx.on_menu_change(self._refresh_engine)

    def on_show(self):
        session = self.ctx.session
        self.greeting.configure(text=f"Welcome, {session.display_name}")
        self.subtitle_label.configure(text=datetime.now().strftime("%A, %d %B %Y"))
        counts = self.ctx.db.dashboard_counts()
        self.stats["open_orders"].configure(text=str(counts["open_orders"]))
        self.stats["today_revenue"].configure(text=money(counts["today_revenue"]))
        self.stats["today_bills"].configure(text=str(counts["today_bills"]))
        self.stats["customers"].configure(text=str(counts["customers"]))
        self._refresh_engine()

    def _refresh_engine(self):
        ctx = self.ctx
        ok, message = ctx.engine.status()
        if not ok:
            self.status.configure(text=f"\u25CF {message}", text_color=C.DANGER)
            self.locate.pack(anchor="w", pady=(8, 0))
        elif ctx.menu_state == "loading":
            self.status.configure(text="\u25CF Reading the menus from THAR.EXE...", text_color=C.GOLD_TEXT)
            self.locate.pack_forget()
        elif ctx.menu_state == "error":
            self.status.configure(text=f"\u25CF Assembly engine error: {ctx.menu_message}", text_color=C.DANGER)
            self.locate.pack(anchor="w", pady=(8, 0))
        else:
            self.status.configure(text=f"\u25CF {message}", text_color=C.OK)
            self.locate.pack_forget()
        for cat, note in self.cat_notes.items():
            if ctx.menu:
                prices = [i.price for i in ctx.menu[cat]]
                note.configure(text=f"{len(prices)} dishes, from {money(min(prices))} to {money(max(prices))}")
            else:
                note.configure(text="")

    def _locate_dosbox(self):
        path = filedialog.askopenfilename(title="Select DOSBox executable",
                                          filetypes=[("Programs", "*.exe *"), ("All files", "*")])
        if path:
            settings = load_settings()
            settings["dosbox_path"] = path
            save_settings(settings)
            self.ctx.engine.set_dosbox_path(path)
            self.ctx.load_menu(force=True)
