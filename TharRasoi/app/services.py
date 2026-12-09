"""Order and billing logic. Line totals always come from the Assembly engine."""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import Callable

from .asm_bridge import CATEGORIES, AsmEngine, AsmError, MenuItem, OrderLine
from .database import Database, DatabaseError

PAYMENT_METHODS = ("Cash", "Card", "Online transfer")
ORDER_TYPES = ("Dine-in", "Takeaway")
MAX_QTY = 99


def money(amount: int) -> str:
    return f"{amount:,}/-"


@dataclass
class CartLine:
    category: int
    item: int
    name: str
    unit_price: int
    quantity: int
    line_total: int | None = None   # filled in by the Assembly engine


@dataclass
class Cart:
    lines: list[CartLine] = field(default_factory=list)
    version: int = 0
    _listeners: list[Callable[[], None]] = field(default_factory=list)
    _total_listeners: list[Callable[[], None]] = field(default_factory=list)

    def subscribe(self, fn: Callable[[], None]) -> None:
        """Called whenever the lines change (add / remove / quantity)."""
        self._listeners.append(fn)

    def subscribe_totals(self, fn: Callable[[], None]) -> None:
        """Called when the Assembly engine has filled in the line totals."""
        self._total_listeners.append(fn)

    def totals_updated(self) -> None:
        for fn in list(self._total_listeners):
            fn()

    def _changed(self) -> None:
        self.version += 1
        for fn in list(self._listeners):
            fn()

    def add(self, item: MenuItem, quantity: int) -> None:
        for line in self.lines:
            if line.category == item.category and line.item == item.number:
                line.quantity = min(MAX_QTY, line.quantity + quantity)
                line.line_total = None
                break
        else:
            self.lines.append(CartLine(item.category, item.number, item.name, item.price, min(MAX_QTY, quantity)))
        self._changed()

    def set_quantity(self, index: int, quantity: int) -> None:
        if quantity <= 0:
            self.remove(index)
            return
        self.lines[index].quantity = min(MAX_QTY, quantity)
        self.lines[index].line_total = None
        self._changed()

    def remove(self, index: int) -> None:
        del self.lines[index]
        self._changed()

    def clear(self) -> None:
        self.lines.clear()
        self._changed()

    @property
    def count(self) -> int:
        return sum(line.quantity for line in self.lines)

    def subtotal(self) -> int | None:
        if any(line.line_total is None for line in self.lines):
            return None
        return sum(line.line_total for line in self.lines)

    def asm_lines(self) -> list[OrderLine]:
        return [OrderLine(l.category, l.item, l.quantity) for l in self.lines]


def discount_amount(subtotal: int, pct: int) -> int:
    return (subtotal * pct + 50) // 100


class RestaurantService:
    def __init__(self, db: Database, engine: AsmEngine):
        self.db, self.engine = db, engine

    def price_cart(self, lines: list[CartLine]) -> list[int]:
        return self.engine.price_lines([OrderLine(l.category, l.item, l.quantity) for l in lines])

    def place_order(self, user_id: int, customer_id: int | None, order_type: str,
                    table_note: str, lines: list[CartLine]) -> tuple[int, int]:
        if not lines:
            raise AsmError("The order is empty.")
        totals = self.price_cart(lines)
        items = [{"category": l.category, "item_no": l.item, "item_name": l.name,
                  "unit_price": l.unit_price, "quantity": l.quantity, "line_total": t}
                 for l, t in zip(lines, totals)]
        return self.db.create_order(user_id, customer_id, order_type, table_note, items), sum(totals)

    def generate_bill(self, order_id: int, user_id: int, discount_pct: int, payment_method: str) -> int:
        if payment_method not in PAYMENT_METHODS:
            raise DatabaseError("Choose a payment method.")
        if not 0 <= discount_pct <= 100:
            raise DatabaseError("Discount must be between 0 and 100.")
        order = self.db.get_order(order_id)
        if order is None or not order["items"]:
            raise DatabaseError("Order not found.")
        # Billing re-prices every line through THAR.EXE: the bill uses the Assembly totals.
        totals = self.engine.price_lines(
            [OrderLine(i["category"], i["item_no"], i["quantity"]) for i in order["items"]])
        items = [dict(i, line_total=t) for i, t in zip(order["items"], totals)]
        subtotal = sum(totals)
        discount = discount_amount(subtotal, discount_pct)
        return self.db.create_bill(order_id, user_id, items, subtotal, discount_pct, discount,
                                   subtotal - discount, payment_method)

    def receipt_text(self, bill_id: int) -> str:
        bill = self.db.get_bill(bill_id)
        if bill is None:
            raise DatabaseError("Bill not found.")
        return build_receipt(bill)


def build_receipt(bill: dict, width: int = 46) -> str:
    rule = "-" * width
    when = datetime.strptime(bill["paid_at"], "%Y-%m-%d %H:%M:%S").strftime("%d %b %Y  %I:%M %p")
    kind = bill["order_type"] + (f" ({bill['table_note']})" if bill["table_note"] else "")
    rows = [
        "THAR RASOI".center(width),
        "Taste of Thar, straight from the rasoi".center(width),
        rule,
        f"Bill   : TR-{bill['id']:05d}",
        f"Order  : ORD-{bill['order_id']:04d}   {kind}",
        f"Date   : {when}",
        f"Guest  : {bill['customer_name']}",
        f"Cashier: {bill['cashier']}",
        rule,
        f"{'Item':<24}{'Qty':>4}{'Rate':>8}{'Amount':>10}",
    ]
    for it in bill["items"]:
        name = it["item_name"][:23]
        rows.append(f"{name:<24}{it['quantity']:>4}{it['unit_price']:>8}{it['line_total']:>10}")
    rows += [rule, f"{'Subtotal':<30}{money(bill['subtotal']):>16}"]
    if bill["discount_amount"]:
        label = f"Discount ({bill['discount_pct']}%)"
        rows.append(f"{label:<30}{'-' + money(bill['discount_amount']):>16}")
    rows += [f"{'TOTAL':<30}{money(bill['total']):>16}", rule,
             f"Paid by: {bill['payment_method']}",
             "Item totals calculated by the 8086 engine.",
             "", "Thank you for visiting Thar Rasoi!".center(width)]
    return "\n".join(rows)
