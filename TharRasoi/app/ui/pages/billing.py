"""Billing: pick an open order, apply a discount, take payment, produce the receipt."""
from __future__ import annotations

from tkinter import filedialog

import customtkinter as ctk

from ...config import DATA_DIR, RECEIPT_DIR
from ...database import DatabaseError
from ...services import PAYMENT_METHODS, discount_amount, money
from ..page import Page
from ..theme import C, F
from ..widgets import Table, button, card, entry, label, panel, segmented


class BillingPage(Page):
    title = "Billing System"
    subtitle = "Totals are re-checked by THAR.EXE when the bill is generated."

    def __init__(self, parent, ctx, shell):
        super().__init__(parent, ctx, shell)
        self.order: dict | None = None
        self.last_bill_id: int | None = None
        self.body.grid_columnconfigure(0, weight=5, uniform="b")
        self.body.grid_columnconfigure(1, weight=6, uniform="b")
        self.body.grid_rowconfigure(0, weight=1)

        left = card(self.body)
        left.grid(row=0, column=0, sticky="nsew", padx=(0, 10))
        left.grid_columnconfigure(0, weight=1)
        left.grid_rowconfigure(1, weight=1)
        head = ctk.CTkFrame(left, fg_color="transparent")
        head.grid(row=0, column=0, sticky="ew", padx=18, pady=(16, 8))
        label(head, "Open orders", "heading", C.BROWN).pack(side="left")
        button(head, "Refresh", self._refresh, "ghost", width=80, height=30).pack(side="right")
        self.open_table = Table(left, [("id", "Order", 100, "w"), ("guest", "Guest", 110, "w"),
                                       ("items", "Items", 56, "e"), ("total", "Total", 80, "e")],
                                height=12, on_select=self._select, empty="No open orders.")
        self.open_table.grid(row=1, column=0, sticky="nsew", padx=14, pady=(0, 14))

        self.right = card(self.body)
        self.right.grid(row=0, column=1, sticky="nsew", padx=(10, 0))
        self.right.grid_columnconfigure(0, weight=1)
        self.right.grid_rowconfigure(0, weight=1)
        self._build_bill_view()
        self._build_receipt_view()
        self.receipt_view.grid_remove()

    # ---------------------------------------------------------------- bill view
    def _build_bill_view(self):
        v = self.bill_view = ctk.CTkFrame(self.right, fg_color="transparent")
        v.grid(row=0, column=0, sticky="nsew", padx=4, pady=4)
        v.grid_columnconfigure(0, weight=1)
        v.grid_rowconfigure(2, weight=1)
        self.bill_title = label(v, "Select an open order", "heading", C.BROWN)
        self.bill_title.grid(row=0, column=0, sticky="w", padx=20, pady=(16, 0))
        self.bill_meta = label(v, "Choose an order on the left to see its items.", "body", C.MUTED, anchor="w")
        self.bill_meta.grid(row=1, column=0, sticky="w", padx=20, pady=(2, 10))
        self.items_table = Table(v, [("name", "Item", 200, "w"), ("qty", "Qty", 50, "e"),
                                     ("rate", "Rate", 70, "e"), ("amount", "Amount", 90, "e")], height=7,
                                     empty="Select an open order on the left.")
        self.items_table.grid(row=2, column=0, sticky="nsew", padx=18)

        opts = ctk.CTkFrame(v, fg_color="transparent")
        opts.grid(row=3, column=0, sticky="ew", padx=20, pady=(14, 0))
        label(opts, "Discount %", "smallb", C.MUTED).grid(row=0, column=0, sticky="w")
        label(opts, "Payment", "smallb", C.MUTED).grid(row=0, column=1, sticky="w", padx=(20, 0))
        self.discount = entry(opts, "0", width=80, height=38)
        self.discount.insert(0, "0")
        self.discount.grid(row=1, column=0, sticky="w")
        self.discount.bind("<KeyRelease>", lambda _e: self._update_totals())
        self.payment = segmented(opts, list(PAYMENT_METHODS), width=320, height=38)
        self.payment.set(PAYMENT_METHODS[0])
        self.payment.grid(row=1, column=1, sticky="w", padx=(20, 0))

        sums = panel(v)
        sums.grid(row=4, column=0, sticky="ew", padx=20, pady=14)
        sums.grid_columnconfigure(1, weight=1)
        self.sum_labels = {}
        for r, (key, text, font, colour) in enumerate((("sub", "Subtotal", "body", C.TEXT),
                                                        ("disc", "Discount", "body", C.TEXT),
                                                        ("total", "Total", "number", C.GOLD_TEXT))):
            label(sums, text, "bodyb" if key == "total" else "body", C.MUTED).grid(
                row=r, column=0, sticky="w", padx=16, pady=(10 if r == 0 else 2, 10 if r == 2 else 2))
            self.sum_labels[key] = label(sums, "-", font, colour)
            self.sum_labels[key].grid(row=r, column=1, sticky="e", padx=16)
        self.gen_btn = button(v, "Generate bill", self._generate, "gold", height=44, state="disabled")
        self.gen_btn.grid(row=5, column=0, sticky="ew", padx=20, pady=(0, 18))

    def _build_receipt_view(self):
        v = self.receipt_view = ctk.CTkFrame(self.right, fg_color="transparent")
        v.grid(row=0, column=0, sticky="nsew", padx=4, pady=4)
        v.grid_columnconfigure(0, weight=1)
        v.grid_rowconfigure(1, weight=1)
        label(v, "Bill generated", "heading", C.OK).grid(row=0, column=0, sticky="w", padx=20, pady=(16, 8))
        self.receipt_box = ctk.CTkTextbox(v, font=F("mono"), fg_color=C.FIELD, text_color=C.TEXT,
                                          corner_radius=10, wrap="none")
        self.receipt_box.grid(row=1, column=0, sticky="nsew", padx=20)
        self.saved_label = label(v, "", "small", C.MUTED, anchor="w", wraplength=520, justify="left")
        self.saved_label.grid(row=2, column=0, sticky="w", padx=20, pady=(8, 0))
        row = ctk.CTkFrame(v, fg_color="transparent")
        row.grid(row=3, column=0, sticky="w", padx=20, pady=14)
        button(row, "Save receipt as...", self._save_as, "primary", width=160).pack(side="left")
        button(row, "Next bill", self._next_bill, "gold", width=120).pack(side="left", padx=10)

    # ------------------------------------------------------------------ actions
    def on_show(self):
        self._refresh()
        pending = self.ctx.pending_bill_order
        if pending is not None:
            self.ctx.pending_bill_order = None
            self._next_bill()
            if self.open_table.tree.exists(str(pending)):
                self.open_table.tree.selection_set(str(pending))
                self.open_table.tree.see(str(pending))

    def _refresh(self):
        rows = self.ctx.db.list_orders("Open")
        self.open_table.set_rows([(f"ORD-{r['id']:04d}", r["customer_name"], r["item_count"], money(r["subtotal"]))
                                  for r in rows], [r["id"] for r in rows])
        if self.order and not self.open_table.tree.exists(str(self.order["id"])):
            self._clear_selection()

    def _clear_selection(self):
        self.order = None
        self.bill_title.configure(text="Select an open order")
        self.bill_meta.configure(text="Choose an order on the left to see its items.")
        self.items_table.set_rows([])
        self.gen_btn.configure(state="disabled")
        self._update_totals()

    def _select(self, iid):
        if iid is None:
            return
        order = self.ctx.db.get_order(int(iid))
        if not order or order["status"] != "Open":
            self._refresh()
            return
        self.order = order
        self.bill_title.configure(text=f"ORD-{order['id']:04d}")
        kind = order["order_type"] + (f", {order['table_note']}" if order["table_note"] else "")
        self.bill_meta.configure(text=f"{order['customer_name']}  \u00B7  {kind}  \u00B7  placed {order['created_at'][:16]}")
        self.items_table.set_rows([(i["item_name"], i["quantity"], money(i["unit_price"]), money(i["line_total"]))
                                   for i in order["items"]], keep_selection=False)
        self.gen_btn.configure(state="normal")
        self._update_totals()

    def _discount_pct(self) -> int | None:
        text = self.discount.get().strip() or "0"
        if not text.isdigit() or not 0 <= int(text) <= 100:
            return None
        return int(text)

    def _update_totals(self):
        if not self.order:
            for lab in self.sum_labels.values():
                lab.configure(text="-", text_color=C.TEXT if lab is not self.sum_labels["total"] else C.GOLD_TEXT)
            return
        pct = self._discount_pct()
        sub = sum(i["line_total"] for i in self.order["items"])
        self.sum_labels["sub"].configure(text=money(sub))
        if pct is None:
            self.sum_labels["disc"].configure(text="Enter 0 to 100", text_color=C.DANGER)
            self.sum_labels["total"].configure(text="-")
            self.gen_btn.configure(state="disabled")
            return
        disc = discount_amount(sub, pct)
        self.sum_labels["disc"].configure(text=f"-{money(disc)}" if disc else "0/-", text_color=C.TEXT)
        self.sum_labels["total"].configure(text=money(sub - disc))
        self.gen_btn.configure(state="normal")

    def _generate(self):
        pct = self._discount_pct()
        if not self.order or pct is None:
            return
        order_id, method, user_id = self.order["id"], self.payment.get(), self.ctx.session.user_id
        self.gen_btn.configure(state="disabled", text="Calculating with THAR.EXE...")

        def work():
            bill_id = self.ctx.service.generate_bill(order_id, user_id, pct, method)
            return bill_id, self.ctx.service.receipt_text(bill_id)

        def done(result):
            bill_id, text = result
            self.gen_btn.configure(text="Generate bill")
            self.last_bill_id = bill_id
            RECEIPT_DIR.mkdir(parents=True, exist_ok=True)
            path = RECEIPT_DIR / f"TR-{bill_id:05d}.txt"
            path.write_text(text, encoding="utf-8")
            self.receipt_box.configure(state="normal")
            self.receipt_box.delete("1.0", "end")
            self.receipt_box.insert("1.0", text)
            self.receipt_box.configure(state="disabled")
            self.saved_label.configure(text=f"A copy was saved to {path}")
            self.bill_view.grid_remove()
            self.receipt_view.grid()
            self.ctx.toast(f"Bill TR-{bill_id:05d} generated.", "ok")
            self._refresh()

        def failed(exc):
            self.gen_btn.configure(state="normal", text="Generate bill")
            self.ctx.toast(f"Could not generate the bill: {exc}", "error")
            self._refresh()

        self.ctx.run(work, done, failed)

    def _save_as(self):
        if self.last_bill_id is None:
            return
        path = filedialog.asksaveasfilename(defaultextension=".txt", initialfile=f"TR-{self.last_bill_id:05d}.txt",
                                            initialdir=str(DATA_DIR), filetypes=[("Text receipt", "*.txt")])
        if path:
            with open(path, "w", encoding="utf-8") as fh:
                fh.write(self.receipt_box.get("1.0", "end").rstrip("\n"))
            self.ctx.toast("Receipt saved.", "ok")

    def _next_bill(self):
        self.receipt_view.grid_remove()
        self.bill_view.grid()
        self.discount.delete(0, "end")
        self.discount.insert(0, "0")
        self.payment.set(PAYMENT_METHODS[0])
        self._clear_selection()
        self._refresh()
