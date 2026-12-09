"""Breakfast / Lunch / Dinner menu screens. Items and prices are the ones THAR.EXE prints."""
from __future__ import annotations

import customtkinter as ctk

from ...asm_bridge import CATEGORIES
from ...services import money
from ..images import slug
from ..page import Page
from ..theme import C
from ..widgets import PhotoFrame, Stepper, button, card, label


class MenuPage(Page):
    def __init__(self, parent, ctx, shell, category: int):
        self.category = category
        name = CATEGORIES[category]
        self.title = f"{name} Menu"
        self.subtitle = "Dishes and prices are read live from the 8086 program."
        super().__init__(parent, ctx, shell)
        self.cart_button = button(self.actions, "", lambda: shell.show("orders"), "ghost", height=38)
        self.cart_button.pack()
        self.body.grid_columnconfigure(0, weight=1)
        self.body.grid_rowconfigure(0, weight=1)
        self.scroll = ctk.CTkScrollableFrame(self.body, fg_color="transparent", scrollbar_button_color=C.BORDER,
                                             scrollbar_button_hover_color=C.GOLD, corner_radius=0)
        self.scroll.grid(row=0, column=0, sticky="nsew")
        self.scroll.grid_columnconfigure((0, 1, 2), weight=1, uniform="dish")
        self._steppers: dict[int, Stepper] = {}
        self._generation = 0
        ctx.on_menu_change(self._render)
        ctx.cart.subscribe(self._update_cart_button)
        self._render()
        self._update_cart_button()

    def on_show(self):
        self._update_cart_button()

    def _update_cart_button(self):
        count = self.ctx.cart.count
        self.cart_button.configure(text=f"Current order: {count} item{'s' if count != 1 else ''}")

    def _render(self):
        self._generation += 1
        for child in self.scroll.winfo_children():
            child.destroy()
        self._steppers.clear()
        ctx = self.ctx
        if ctx.menu_state != "ready":
            box = card(self.scroll)
            box.grid(row=0, column=0, columnspan=3, sticky="ew")
            error = ctx.menu_state == "error"
            label(box, "The menu could not be loaded" if error else "Loading the menu",
                  "heading", C.DANGER if error else C.BROWN).pack(anchor="w", padx=24, pady=(20, 4))
            label(box, ctx.menu_message, "body", C.MUTED, wraplength=640, justify="left").pack(anchor="w", padx=24)
            if error:
                button(box, "Try again", lambda: ctx.load_menu(force=True), "gold", width=120).pack(
                    anchor="w", padx=24, pady=(14, 20))
            else:
                label(box, "THAR.EXE is running inside DOSBox. This takes a moment.", "small", C.MUTED).pack(
                    anchor="w", padx=24, pady=(6, 20))
            return
        self._build_batch(self._generation, ctx.menu[self.category], 0)

    def _build_batch(self, generation: int, items, start: int):
        """Build one row of cards at a time so the page shows up immediately and fills in right after."""
        if generation != self._generation:
            return
        for index in range(start, min(start + 3, len(items))):
            self._build_card(index, items[index])
        if start + 3 < len(items):
            self.after(1, lambda: self._build_batch(generation, items, start + 3))

    def _build_card(self, index: int, item):
        group = CATEGORIES[self.category].lower()
        row, col = divmod(index, 3)
        frame = card(self.scroll)
        frame.grid(row=row, column=col, sticky="nsew", padx=6, pady=6)
        frame.grid_columnconfigure(1, weight=1)
        PhotoFrame(frame, f"dishes/{slug(item.name)}", aspect=16 / 9, radius=13, corners="top", group=group,
                   label_text=item.name, max_width=520, bg=C.BG).grid(
            row=0, column=0, columnspan=2, sticky="ew", padx=1, pady=(1, 0))
        label(frame, f"No. {item.number}", "smallb", C.MUTED).grid(row=1, column=0, sticky="w", padx=(16, 0), pady=(12, 0))
        label(frame, money(item.price), "price", C.GOLD_TEXT).grid(row=1, column=1, sticky="e", padx=(0, 16), pady=(12, 0))
        label(frame, item.name, "item", C.TEXT, wraplength=230, justify="left", anchor="w").grid(
            row=2, column=0, columnspan=2, sticky="ew", padx=16, pady=(2, 12))
        stepper = Stepper(frame)
        stepper.grid(row=3, column=0, sticky="w", padx=(16, 0), pady=(0, 16))
        self._steppers[item.number] = stepper
        button(frame, "Add to order", lambda it=item: self._add(it), "primary", height=34).grid(
            row=3, column=1, sticky="ew", padx=(10, 16), pady=(0, 16))

    def _add(self, item):
        qty = self._steppers[item.number].get()
        self.ctx.cart.add(item, qty)
        self._steppers[item.number].set(1)
        self.ctx.toast(f"Added {qty} \u00D7 {item.name} to the current order", "ok")
