"""Sales summary: totals, category bars, top dishes and the bill list."""
from __future__ import annotations

import tkinter as tk

import customtkinter as ctk

from ...asm_bridge import CATEGORIES
from ...services import money
from ..dialogs import TextWindow
from ..page import Page
from ..theme import C, family
from ..widgets import Table, button, card, label, segmented, stat_card

PERIODS = {"Today": "today", "Last 7 days": "week", "This month": "month", "All time": "all"}
BAR_COLOURS = {1: C.GOLD, 2: C.TERRACOTTA, 3: C.BROWN}


class SalesPage(Page):
    title = "Sales Summary"
    subtitle = "Revenue comes from the bills generated through the Assembly engine."

    def __init__(self, parent, ctx, shell):
        super().__init__(parent, ctx, shell)
        self.period = segmented(self.actions, list(PERIODS), lambda _v: self._load(), width=420)
        self.period.set("Today")
        self.period.pack()
        self.body.grid_columnconfigure(0, weight=1)
        self.body.grid_rowconfigure(0, weight=1)
        scroll = ctk.CTkScrollableFrame(self.body, fg_color="transparent", scrollbar_button_color=C.BORDER,
                                        scrollbar_button_hover_color=C.BROWN)
        scroll.grid(row=0, column=0, sticky="nsew")
        scroll.grid_columnconfigure((0, 1, 2, 3), weight=1, uniform="s")

        self.stats = {}
        for col, (key, title) in enumerate((("revenue", "Revenue"), ("bills", "Bills"),
                                             ("average", "Average bill"), ("items_sold", "Dishes sold"))):
            frame, value, note = stat_card(scroll, title, "0")
            frame.grid(row=0, column=col, sticky="ew", padx=(0 if col == 0 else 6, 0 if col == 3 else 6), pady=(0, 12))
            self.stats[key] = (value, note)

        cat_card = card(scroll)
        cat_card.grid(row=1, column=0, columnspan=2, sticky="nsew", padx=(0, 6), pady=(0, 12))
        label(cat_card, "Sales by category (before discounts)", "heading", C.BROWN).pack(anchor="w", padx=18, pady=(16, 4))
        self.canvas = tk.Canvas(cat_card, bg=C.CARD, highlightthickness=0, height=190)
        self.canvas.pack(fill="both", expand=True, padx=12, pady=(0, 12))
        self.canvas.bind("<Configure>", lambda _e: self._draw_bars())
        self._by_category: list[dict] = []

        top_card = card(scroll)
        top_card.grid(row=1, column=2, columnspan=2, sticky="nsew", padx=(6, 0), pady=(0, 12))
        top_card.grid_columnconfigure(0, weight=1)
        label(top_card, "Top dishes", "heading", C.BROWN).grid(row=0, column=0, sticky="w", padx=18, pady=(16, 8))
        self.top_table = Table(top_card, [("dish", "Dish", 170, "w"), ("qty", "Qty", 50, "e"),
                                          ("amount", "Amount", 90, "e")], height=5, empty="No sales yet.")
        self.top_table.grid(row=1, column=0, sticky="nsew", padx=14, pady=(0, 14))

        bills_card = card(scroll)
        bills_card.grid(row=2, column=0, columnspan=4, sticky="nsew")
        bills_card.grid_columnconfigure(0, weight=1)
        head = ctk.CTkFrame(bills_card, fg_color="transparent")
        head.grid(row=0, column=0, sticky="ew", padx=18, pady=(16, 8))
        label(head, "Sales history", "heading", C.BROWN).pack(side="left")
        button(head, "View receipt", self._view_receipt, "primary", width=120, height=32).pack(side="right")
        self.bills_table = Table(bills_card, [("bill", "Bill", 100, "w"), ("when", "Paid at", 150, "w"),
                                              ("guest", "Guest", 200, "w"), ("pay", "Payment", 130, "w"),
                                              ("total", "Total", 100, "e")], height=7,
                                 on_double=lambda _i: self._view_receipt(), empty="No bills in this period.")
        self.bills_table.grid(row=1, column=0, sticky="nsew", padx=14, pady=(0, 14))

    def on_show(self):
        self._load()

    def _load(self):
        report = self.ctx.db.sales_report(PERIODS[self.period.get()])
        t = report["totals"]
        self.stats["revenue"][0].configure(text=money(t["revenue"]))
        self.stats["bills"][0].configure(text=str(t["bills"]))
        self.stats["average"][0].configure(text=money(t["average"]))
        self.stats["items_sold"][0].configure(text=str(t["items_sold"]))
        discounts = t["discounts"]
        self.stats["revenue"][1].configure(text=f"after {money(discounts)} discounts" if discounts else "")
        self._by_category = report["by_category"]
        self._draw_bars()
        self.top_table.set_rows([(r["item_name"], r["quantity"], money(r["amount"])) for r in report["top_items"]],
                                keep_selection=False)
        recent = report["recent"]
        self.bills_table.set_rows([(f"TR-{r['id']:05d}", r["paid_at"][:16], r["customer_name"], r["payment_method"],
                                    money(r["total"])) for r in recent], [r["id"] for r in recent])

    def _draw_bars(self):
        c = self.canvas
        c.delete("all")
        width = c.winfo_width()
        if width < 120:
            return
        data = {row["category"]: row for row in self._by_category}
        if not data:
            c.create_text(width / 2, 90, text="No sales in this period yet.", fill=C.MUTED, font=(family("sans"), 12))
            return
        peak = max(row["amount"] for row in data.values()) or 1
        left, right = 108, 110
        for i, (cat, name) in enumerate(CATEGORIES.items()):
            y = 20 + i * 54
            row = data.get(cat, {"amount": 0, "quantity": 0})
            c.create_text(8, y + 14, text=name, anchor="w", fill=C.TEXT, font=(family("sans"), 12, "bold"))
            span = max(10, width - left - right)
            bar = int(span * row["amount"] / peak)
            c.create_rectangle(left, y, left + span, y + 28, fill=C.FIELD, outline="")
            if bar:
                c.create_rectangle(left, y, left + bar, y + 28, fill=BAR_COLOURS[cat], outline="")
            c.create_text(left + span + 10, y + 14, anchor="w", fill=C.GOLD_TEXT, font=(family("sans"), 12, "bold"),
                          text=money(row["amount"]))

    def _view_receipt(self):
        iid = self.bills_table.selected()
        if iid is None:
            self.ctx.toast("Select a bill first.", "error")
            return
        text = self.ctx.service.receipt_text(int(iid))
        TextWindow(self.winfo_toplevel(), f"Bill TR-{int(iid):05d}", text, 520, 600)
