"""Order management: build an order, place it, review and cancel orders."""
from __future__ import annotations

import customtkinter as ctk
from tkinter import messagebox

from ...asm_bridge import CATEGORIES
from ...database import DatabaseError
from ...services import ORDER_TYPES, money
from ..dialogs import TextWindow, order_summary_text
from ..page import Page
from ..theme import C
from ..widgets import Stepper, Table, button, card, combo, entry, label, panel, segmented

WALK_IN = "Walk-in guest"


class OrdersPage(Page):
    title = "Order Management"
    subtitle = "Build an order from the menu, place it, then bill it from the Billing System."

    def __init__(self, parent, ctx, shell):
        super().__init__(parent, ctx, shell)
        self.tabs = segmented(self.actions, ["New order", "All orders"], self._switch, width=240)
        self.tabs.set("New order")
        self.tabs.pack()
        self.body.grid_columnconfigure(0, weight=1)
        self.body.grid_rowconfigure(0, weight=1)
        self.new_view = ctk.CTkFrame(self.body, fg_color="transparent")
        self.list_view = ctk.CTkFrame(self.body, fg_color="transparent")
        for view in (self.new_view, self.list_view):
            view.grid(row=0, column=0, sticky="nsew")
        self._customers: dict[str, int | None] = {WALK_IN: None}
        self._steppers: dict[int, Stepper] = {}
        self._render_job = None
        self._menu_frames: dict[int, ctk.CTkFrame] = {}      # one cached list of rows per category
        self._menu_steppers: dict[int, dict[int, Stepper]] = {}
        self._menu_sig = None
        self._menu_notice = None
        self._cart_keys: list | None = None                  # what the cart list currently shows
        self._cart_rows: list[dict] = []
        self._build_new()
        self._build_list()
        self.list_view.grid_remove()
        ctx.cart.subscribe(self._schedule_render)
        ctx.cart.subscribe_totals(self._schedule_render)
        ctx.on_menu_change(self._render_menu)

    # ===================================================================== tabs
    def _switch(self, value: str):
        if value == "New order":
            self.list_view.grid_remove()
            self.new_view.grid()
        else:
            self.new_view.grid_remove()
            self.list_view.grid()
            self._refresh_orders()

    def on_show(self):
        self._refresh_customers()
        self._render_menu()
        self._render_cart()
        if self.tabs.get() == "All orders":
            self._refresh_orders()

    # ============================================================== new order tab
    def _build_new(self):
        v = self.new_view
        v.grid_columnconfigure(0, weight=3, uniform="n")
        v.grid_columnconfigure(1, weight=2, uniform="n")
        v.grid_rowconfigure(0, weight=1)

        left = card(v)
        left.grid(row=0, column=0, sticky="nsew", padx=(0, 10))
        left.grid_columnconfigure(0, weight=1)
        left.grid_rowconfigure(1, weight=1)
        head = ctk.CTkFrame(left, fg_color="transparent")
        head.grid(row=0, column=0, sticky="ew", padx=18, pady=(16, 8))
        label(head, "Menu", "heading", C.BROWN).pack(side="left")
        self.cat_tabs = segmented(head, list(CATEGORIES.values()), lambda _v: self._render_menu(), width=300)
        self.cat_tabs.set("Breakfast")
        self.cat_tabs.pack(side="right")
        self.menu_list = ctk.CTkScrollableFrame(left, fg_color="transparent", scrollbar_button_color=C.BORDER,
                                                scrollbar_button_hover_color=C.BROWN)
        self.menu_list.grid(row=1, column=0, sticky="nsew", padx=8, pady=(0, 10))
        self.menu_list.grid_columnconfigure(0, weight=1)

        right = card(v)
        right.grid(row=0, column=1, sticky="nsew", padx=(10, 0))
        right.grid_columnconfigure(0, weight=1)
        right.grid_rowconfigure(3, weight=1)
        label(right, "Current order", "heading", C.BROWN).grid(row=0, column=0, sticky="w", padx=18, pady=(16, 8))

        meta = ctk.CTkFrame(right, fg_color="transparent")
        meta.grid(row=1, column=0, sticky="ew", padx=18)
        meta.grid_columnconfigure(0, weight=1)
        self.customer_box = combo(meta, [WALK_IN], width=10)
        self.customer_box.set(WALK_IN)
        self.customer_box.grid(row=0, column=0, sticky="ew")
        row2 = ctk.CTkFrame(meta, fg_color="transparent")
        row2.grid(row=1, column=0, sticky="ew", pady=(8, 0))
        row2.grid_columnconfigure(1, weight=1)
        self.type_tabs = segmented(row2, list(ORDER_TYPES), width=170)
        self.type_tabs.set(ORDER_TYPES[0])
        self.type_tabs.grid(row=0, column=0)
        self.note_entry = entry(row2, "Table number or note", width=10, height=36)
        self.note_entry.grid(row=0, column=1, sticky="ew", padx=(8, 0))
        ctk.CTkFrame(right, fg_color=C.BORDER, height=1).grid(row=2, column=0, sticky="ew", padx=18, pady=(12, 0))

        self.cart_list = ctk.CTkScrollableFrame(right, fg_color="transparent", scrollbar_button_color=C.BORDER,
                                                scrollbar_button_hover_color=C.BROWN)
        self.cart_list.grid(row=3, column=0, sticky="nsew", padx=8, pady=(4, 4))
        self.cart_list.grid_columnconfigure(0, weight=1)

        foot = ctk.CTkFrame(right, fg_color="transparent")
        foot.grid(row=4, column=0, sticky="ew", padx=18, pady=(0, 16))
        foot.grid_columnconfigure((0, 1), weight=1)
        totals = ctk.CTkFrame(foot, fg_color="transparent")
        totals.grid(row=0, column=0, columnspan=2, sticky="ew", pady=(0, 4))
        label(totals, "Total", "bodyb", C.MUTED).pack(side="left")
        self.total_label = label(totals, "0/-", "number", C.GOLD_TEXT)
        self.total_label.pack(side="right")
        label(foot, "Line totals are calculated by THAR.EXE.", "small", C.MUTED, anchor="w").grid(
            row=1, column=0, columnspan=2, sticky="w", pady=(0, 10))
        self.clear_btn = button(foot, "Clear", self._clear, "ghost", height=40)
        self.clear_btn.grid(row=2, column=0, sticky="ew", padx=(0, 5))
        self.place_btn = button(foot, "Place order", lambda: self._place(False), "primary", height=40)
        self.place_btn.grid(row=2, column=1, sticky="ew", padx=(5, 0))
        self.bill_btn = button(foot, "Place and bill", lambda: self._place(True), "gold", height=40)
        self.bill_btn.grid(row=3, column=0, columnspan=2, sticky="ew", pady=(8, 0))

    def _refresh_customers(self):
        rows = self.ctx.db.list_customers()
        self._customers = {WALK_IN: None}
        for r in rows:
            label_text = r["name"] + (f"  ({r['phone']})" if r["phone"] else "")
            while label_text in self._customers:
                label_text += "'"
            self._customers[label_text] = r["id"]
        current = self.customer_box.get()
        self.customer_box.configure(values=list(self._customers))
        self.customer_box.set(current if current in self._customers else WALK_IN)

    def _render_menu(self):
        """Show the rows for the chosen category. Rows are built once and cached, so switching is instant."""
        ctx = self.ctx
        if self._menu_sig is not ctx.menu:                    # a new menu arrived: drop the old rows
            for frame in self._menu_frames.values():
                frame.destroy()
            self._menu_frames.clear()
            self._menu_steppers.clear()
            self._menu_sig = ctx.menu
        if self._menu_notice is not None:
            self._menu_notice.destroy()
            self._menu_notice = None
        for frame in self._menu_frames.values():
            frame.grid_remove()
        if ctx.menu_state != "ready":
            notice = ctk.CTkFrame(self.menu_list, fg_color="transparent")
            notice.grid(row=0, column=0, sticky="ew")
            label(notice, ctx.menu_message or "Menu not available.", "body",
                  C.DANGER if ctx.menu_state == "error" else C.MUTED, wraplength=420, justify="left").grid(
                row=0, column=0, sticky="w", padx=12, pady=12)
            if ctx.menu_state == "error":
                button(notice, "Try again", lambda: ctx.load_menu(force=True), "gold", width=110).grid(
                    row=1, column=0, sticky="w", padx=12)
            self._menu_notice = notice
            self._steppers = {}
            return
        category = {v: k for k, v in CATEGORIES.items()}[self.cat_tabs.get()]
        frame = self._menu_frames.get(category)
        if frame is None:
            frame = ctk.CTkFrame(self.menu_list, fg_color="transparent")
            frame.grid_columnconfigure(0, weight=1)
            steppers: dict[int, Stepper] = {}
            for row, item in enumerate(ctx.menu[category]):
                line = panel(frame, corner_radius=10)
                line.grid(row=row, column=0, sticky="ew", padx=6, pady=3)
                line.grid_columnconfigure(1, weight=1)
                label(line, str(item.number), "bodyb", C.GOLD_TEXT, width=26).grid(row=0, column=0, padx=(10, 2), pady=8)
                label(line, item.name, "bodyb", anchor="w").grid(row=0, column=1, sticky="w", padx=4)
                label(line, money(item.price), "bodyb", C.GOLD_TEXT, width=56).grid(row=0, column=2, padx=6)
                stepper = Stepper(line)
                stepper.grid(row=0, column=3, padx=6)
                steppers[item.number] = stepper
                button(line, "Add", lambda it=item: self._add(it), "primary", width=62, height=32).grid(
                    row=0, column=4, padx=(0, 10))
            self._menu_frames[category], self._menu_steppers[category] = frame, steppers
        frame.grid(row=0, column=0, sticky="ew")
        self._steppers = self._menu_steppers[category]

    def _add(self, item):
        qty = self._steppers[item.number].get()
        self.ctx.cart.add(item, qty)
        self._steppers[item.number].set(1)

    # ---------------------------------------------------------------- cart view
    def _schedule_render(self):
        if self._render_job is None:
            self._render_job = self.after(15, self._render_cart)

    def _build_cart_row(self, index: int, line) -> dict:
        cart = self.ctx.cart
        row = ctk.CTkFrame(self.cart_list, fg_color=C.FIELD, corner_radius=10)
        row.grid(row=index, column=0, sticky="ew", padx=6, pady=3)
        row.grid_columnconfigure(1, weight=1)
        label(row, line.name, "bodyb", anchor="w", wraplength=250, justify="left").grid(
            row=0, column=0, columnspan=2, sticky="w", padx=(12, 4), pady=(8, 0))
        button(row, "\u2715", lambda i=index: cart.remove(i), "danger", width=28, height=28,
               border_width=0).grid(row=0, column=2, padx=(0, 8), pady=(6, 0), sticky="e")
        stepper = Stepper(row, line.quantity, lambda v, i=index: cart.set_quantity(i, v), minimum=0)
        stepper.grid(row=1, column=0, padx=(10, 6), pady=(4, 8), sticky="w")
        label(row, f"{CATEGORIES[line.category]}  \u00B7  {money(line.unit_price)} each", "small", C.MUTED,
              anchor="w").grid(row=1, column=1, sticky="w")
        total = label(row, "", "bodyb", C.GOLD_TEXT, anchor="e")
        total.grid(row=1, column=2, padx=(4, 12), sticky="e")
        return {"stepper": stepper, "total": total}

    def _render_cart(self):
        """Update the cart list. A full rebuild only happens when lines are removed; adding a line adds
        one row, and quantity or price changes only touch the text that changed."""
        self._render_job = None
        cart = self.ctx.cart
        keys = [(l.category, l.item) for l in cart.lines]
        old = self._cart_keys
        if old is not None and keys == old:
            pass
        elif old and len(keys) > len(old) and keys[:len(old)] == old:
            for index in range(len(old), len(keys)):
                self._cart_rows.append(self._build_cart_row(index, cart.lines[index]))
        else:
            for child in self.cart_list.winfo_children():
                child.destroy()
            self._cart_rows = []
            if not cart.lines:
                label(self.cart_list, "Nothing here yet. Pick dishes from the menu on the left.", "body", C.MUTED,
                      wraplength=300, justify="left").grid(row=0, column=0, sticky="w", padx=12, pady=16)
            for index, line in enumerate(cart.lines):
                self._cart_rows.append(self._build_cart_row(index, line))
        self._cart_keys = keys
        for row, line in zip(self._cart_rows, cart.lines):
            if row["stepper"].get() != line.quantity:
                row["stepper"].set(line.quantity)
            text = "..." if line.line_total is None else money(line.line_total)
            if row["total"].cget("text") != text:
                row["total"].configure(text=text)
        sub = cart.subtotal()
        if not cart.lines:
            self.total_label.configure(text="0/-")
        elif sub is None:
            self.total_label.configure(text="Calculating...")
        else:
            self.total_label.configure(text=money(sub))

    def _clear(self):
        self.ctx.cart.clear()

    # ------------------------------------------------------------------- place
    def _place(self, then_bill: bool):
        cart = self.ctx.cart
        if not cart.lines:
            self.ctx.toast("Add at least one dish first.", "error")
            return
        lines = [type(l)(l.category, l.item, l.name, l.unit_price, l.quantity) for l in cart.lines]
        customer_id = self._customers.get(self.customer_box.get())
        order_type, note = self.type_tabs.get(), self.note_entry.get().strip()
        user_id = self.ctx.session.user_id
        for b in (self.place_btn, self.bill_btn):
            b.configure(state="disabled")
        self.place_btn.configure(text="Placing...")

        def reset():
            self.place_btn.configure(state="normal", text="Place order")
            self.bill_btn.configure(state="normal")

        def done(result):
            order_id, total = result
            reset()
            cart.clear()
            self.note_entry.delete(0, "end")
            self.ctx.toast(f"Order ORD-{order_id:04d} placed. Total {money(total)}.", "ok")
            if then_bill:
                self.ctx.pending_bill_order = order_id
                self.ctx.navigate("billing")

        def failed(exc):
            reset()
            self.ctx.toast(f"Could not place the order: {exc}", "error")

        self.ctx.run(lambda: self.ctx.service.place_order(user_id, customer_id, order_type, note, lines), done, failed)

    # ============================================================= all orders tab
    def _build_list(self):
        v = self.list_view
        v.grid_columnconfigure(0, weight=1)
        v.grid_rowconfigure(1, weight=1)
        bar = ctk.CTkFrame(v, fg_color="transparent")
        bar.grid(row=0, column=0, sticky="ew", pady=(0, 10))
        self.filter = segmented(bar, ["All", "Open", "Billed", "Cancelled"], lambda _v: self._refresh_orders(), width=360)
        self.filter.set("All")
        self.filter.pack(side="left")
        button(bar, "Refresh", self._refresh_orders, "ghost", width=90).pack(side="left", padx=10)
        self.table = Table(v, [("id", "Order", 90, "w"), ("when", "Placed", 150, "w"), ("guest", "Guest", 170, "w"),
                               ("type", "Type", 130, "w"), ("items", "Items", 60, "e"), ("total", "Total", 90, "e"),
                               ("status", "Status", 90, "w")], height=12, on_double=lambda _i: self._details(), empty="No orders yet.")
        self.table.grid(row=1, column=0, sticky="nsew")
        actions = ctk.CTkFrame(v, fg_color="transparent")
        actions.grid(row=2, column=0, sticky="w", pady=(12, 0))
        button(actions, "View details", self._details, "primary", width=130).pack(side="left")
        button(actions, "Send to billing", self._send_to_billing, "gold", width=140).pack(side="left", padx=10)
        button(actions, "Cancel order", self._cancel, "danger", width=130).pack(side="left")

    def _refresh_orders(self):
        status = self.filter.get()
        rows = self.ctx.db.list_orders(None if status == "All" else status)
        self.table.set_rows(
            [(f"ORD-{r['id']:04d}", r["created_at"][:16], r["customer_name"],
              r["order_type"] + (f" ({r['table_note']})" if r["table_note"] else ""), r["item_count"],
              money(r["subtotal"]), r["status"]) for r in rows], [r["id"] for r in rows])

    def _selected_order(self):
        iid = self.table.selected()
        if iid is None:
            self.ctx.toast("Select an order first.", "error")
            return None
        return self.ctx.db.get_order(int(iid))

    def _details(self):
        order = self._selected_order()
        if order:
            TextWindow(self.winfo_toplevel(), f"ORD-{order['id']:04d}", order_summary_text(order), 520, 420)

    def _send_to_billing(self):
        order = self._selected_order()
        if not order:
            return
        if order["status"] != "Open":
            self.ctx.toast(f"This order is already {order['status'].lower()}.", "error")
            return
        self.ctx.pending_bill_order = order["id"]
        self.ctx.navigate("billing")

    def _cancel(self):
        order = self._selected_order()
        if not order:
            return
        if order["status"] != "Open":
            self.ctx.toast("Only open orders can be cancelled.", "error")
            return
        if messagebox.askyesno("Cancel order", f"Cancel ORD-{order['id']:04d}?", parent=self.winfo_toplevel()):
            try:
                self.ctx.db.cancel_order(order["id"])
            except DatabaseError as exc:
                self.ctx.toast(str(exc), "error")
                return
            self.ctx.toast(f"ORD-{order['id']:04d} cancelled.", "ok")
            self._refresh_orders()
