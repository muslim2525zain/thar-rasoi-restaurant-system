"""Small pop-up windows."""
from __future__ import annotations

import customtkinter as ctk

from ..services import money
from .theme import C, F
from .widgets import button, label


class TextWindow(ctk.CTkToplevel):
    """Read-only monospaced text (receipts, order details)."""

    def __init__(self, parent, title: str, text: str, width: int = 520, height: int = 600):
        super().__init__(parent, fg_color=C.BG)
        self.title(title)
        self.geometry(f"{width}x{height}")
        self.minsize(420, 360)
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(0, weight=1)
        box = ctk.CTkTextbox(self, font=F("mono"), fg_color=C.CARD, text_color=C.TEXT, corner_radius=12,
                             border_width=1, border_color=C.BORDER, wrap="none")
        box.grid(row=0, column=0, sticky="nsew", padx=18, pady=(18, 10))
        box.insert("1.0", text)
        box.configure(state="disabled")
        button(self, "Close", self.destroy, "gold", width=120).grid(row=1, column=0, pady=(0, 16))
        self.after(150, self.lift)
        self.after(150, self.focus_force)


def order_summary_text(order: dict) -> str:
    rule = "-" * 44
    lines = [f"ORD-{order['id']:04d}   {order['status']}", rule,
             f"Guest   : {order['customer_name']}",
             f"Type    : {order['order_type']}" + (f" ({order['table_note']})" if order["table_note"] else ""),
             f"Placed  : {order['created_at']}", f"Cashier : {order['cashier']}", rule,
             f"{'Item':<22}{'Qty':>4}{'Rate':>8}{'Amount':>10}"]
    for it in order["items"]:
        lines.append(f"{it['item_name'][:21]:<22}{it['quantity']:>4}{it['unit_price']:>8}{it['line_total']:>10}")
    lines += [rule, f"{'Subtotal':<30}{money(order['subtotal']):>14}"]
    return "\n".join(lines)
