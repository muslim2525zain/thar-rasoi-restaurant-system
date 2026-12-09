"""SQLite storage: users, sessions, customers, orders, bills and sales history.

Every call opens its own short-lived connection, so the class is safe to use
from the UI thread and from worker threads at the same time.
"""
from __future__ import annotations

import secrets
import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator, Sequence

SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    username TEXT NOT NULL UNIQUE COLLATE NOCASE,
    full_name TEXT NOT NULL,
    password_hash TEXT NOT NULL,
    salt TEXT NOT NULL,
    iterations INTEGER NOT NULL,
    failed_attempts INTEGER NOT NULL DEFAULT 0,
    locked_until REAL NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL DEFAULT (datetime('now','localtime')),
    last_login TEXT
);
CREATE TABLE IF NOT EXISTS sessions (
    token TEXT PRIMARY KEY,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    started_at TEXT NOT NULL DEFAULT (datetime('now','localtime')),
    last_seen TEXT NOT NULL DEFAULT (datetime('now','localtime')),
    ended_at TEXT,
    end_reason TEXT
);
CREATE TABLE IF NOT EXISTS customers (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    phone TEXT NOT NULL DEFAULT '',
    email TEXT NOT NULL DEFAULT '',
    notes TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL DEFAULT (datetime('now','localtime'))
);
CREATE TABLE IF NOT EXISTS orders (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER REFERENCES users(id) ON DELETE SET NULL,
    customer_id INTEGER REFERENCES customers(id) ON DELETE SET NULL,
    order_type TEXT NOT NULL DEFAULT 'Dine-in',
    table_note TEXT NOT NULL DEFAULT '',
    status TEXT NOT NULL DEFAULT 'Open' CHECK (status IN ('Open','Billed','Cancelled')),
    subtotal INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL DEFAULT (datetime('now','localtime'))
);
CREATE TABLE IF NOT EXISTS order_items (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    order_id INTEGER NOT NULL REFERENCES orders(id) ON DELETE CASCADE,
    category INTEGER NOT NULL,
    item_no INTEGER NOT NULL,
    item_name TEXT NOT NULL,
    unit_price INTEGER NOT NULL,
    quantity INTEGER NOT NULL,
    line_total INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS bills (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    order_id INTEGER NOT NULL UNIQUE REFERENCES orders(id),
    user_id INTEGER REFERENCES users(id) ON DELETE SET NULL,
    subtotal INTEGER NOT NULL,
    discount_pct INTEGER NOT NULL DEFAULT 0,
    discount_amount INTEGER NOT NULL DEFAULT 0,
    total INTEGER NOT NULL,
    payment_method TEXT NOT NULL,
    paid_at TEXT NOT NULL DEFAULT (datetime('now','localtime'))
);
CREATE TABLE IF NOT EXISTS sales (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    bill_id INTEGER NOT NULL REFERENCES bills(id) ON DELETE CASCADE,
    sold_at TEXT NOT NULL,
    category INTEGER NOT NULL,
    item_name TEXT NOT NULL,
    quantity INTEGER NOT NULL,
    amount INTEGER NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_orders_status ON orders(status);
CREATE INDEX IF NOT EXISTS idx_orders_customer ON orders(customer_id);
CREATE INDEX IF NOT EXISTS idx_items_order ON order_items(order_id);
CREATE INDEX IF NOT EXISTS idx_sales_date ON sales(sold_at);
CREATE INDEX IF NOT EXISTS idx_bills_paid ON bills(paid_at);
"""

RANGES = {
    "today": "date({col}) = date('now','localtime')",
    "week": "date({col}) >= date('now','localtime','-6 days')",
    "month": "strftime('%Y-%m', {col}) = strftime('%Y-%m', 'now','localtime')",
    "all": "1=1",
}


class DatabaseError(Exception):
    pass


def _rows(cursor: sqlite3.Cursor) -> list[dict]:
    return [dict(r) for r in cursor.fetchall()]


class Database:
    def __init__(self, path: Path | str):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.tx() as conn:
            conn.executescript(SCHEMA)

    # ------------------------------------------------------------------ plumbing
    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.path, timeout=15)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON")
        return conn

    @contextmanager
    def tx(self) -> Iterator[sqlite3.Connection]:
        conn = self._connect()
        try:
            yield conn
            conn.commit()
        except sqlite3.Error as exc:
            conn.rollback()
            raise DatabaseError(str(exc)) from exc
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    # --------------------------------------------------------------------- users
    def count_users(self) -> int:
        with self.tx() as c:
            return c.execute("SELECT COUNT(*) FROM users").fetchone()[0]

    def create_user(self, username: str, full_name: str, pw_hash: str, salt: str, iterations: int) -> int:
        try:
            with self.tx() as c:
                cur = c.execute(
                    "INSERT INTO users(username, full_name, password_hash, salt, iterations) VALUES (?,?,?,?,?)",
                    (username, full_name, pw_hash, salt, iterations))
                return cur.lastrowid
        except DatabaseError as exc:
            if "UNIQUE" in str(exc).upper():
                raise DatabaseError("That username is already taken.") from exc
            raise

    def get_user(self, username: str) -> dict | None:
        with self.tx() as c:
            row = c.execute("SELECT * FROM users WHERE username = ?", (username,)).fetchone()
            return dict(row) if row else None

    def record_login_success(self, user_id: int) -> None:
        with self.tx() as c:
            c.execute("UPDATE users SET failed_attempts=0, locked_until=0, "
                      "last_login=datetime('now','localtime') WHERE id=?", (user_id,))

    def record_login_failure(self, user_id: int, max_attempts: int, lock_seconds: int, now: float) -> float:
        """Count a failed login; returns locked_until (0 when not locked)."""
        with self.tx() as c:
            attempts = c.execute("SELECT failed_attempts FROM users WHERE id=?", (user_id,)).fetchone()[0] + 1
            locked_until = 0.0
            if attempts >= max_attempts:
                locked_until, attempts = now + lock_seconds, 0
            c.execute("UPDATE users SET failed_attempts=?, locked_until=? WHERE id=?",
                      (attempts, locked_until, user_id))
            return locked_until

    # ------------------------------------------------------------------ sessions
    def create_session(self, user_id: int) -> str:
        token = secrets.token_urlsafe(32)
        with self.tx() as c:
            c.execute("INSERT INTO sessions(token, user_id) VALUES (?,?)", (token, user_id))
        return token

    def touch_session(self, token: str) -> None:
        with self.tx() as c:
            c.execute("UPDATE sessions SET last_seen=datetime('now','localtime') WHERE token=? AND ended_at IS NULL",
                      (token,))

    def end_session(self, token: str, reason: str) -> None:
        with self.tx() as c:
            c.execute("UPDATE sessions SET ended_at=datetime('now','localtime'), end_reason=? "
                      "WHERE token=? AND ended_at IS NULL", (reason, token))

    def get_session(self, token: str) -> dict | None:
        with self.tx() as c:
            row = c.execute("SELECT * FROM sessions WHERE token=?", (token,)).fetchone()
            return dict(row) if row else None

    # ----------------------------------------------------------------- customers
    def add_customer(self, name: str, phone: str = "", email: str = "", notes: str = "") -> int:
        with self.tx() as c:
            return c.execute("INSERT INTO customers(name, phone, email, notes) VALUES (?,?,?,?)",
                             (name, phone, email, notes)).lastrowid

    def update_customer(self, customer_id: int, name: str, phone: str, email: str, notes: str) -> None:
        with self.tx() as c:
            c.execute("UPDATE customers SET name=?, phone=?, email=?, notes=? WHERE id=?",
                      (name, phone, email, notes, customer_id))

    def delete_customer(self, customer_id: int) -> None:
        with self.tx() as c:
            c.execute("DELETE FROM customers WHERE id=?", (customer_id,))

    def list_customers(self, search: str = "") -> list[dict]:
        like = f"%{search.strip()}%"
        with self.tx() as c:
            return _rows(c.execute(
                """SELECT c.*, COUNT(DISTINCT b.id) AS bills, COALESCE(SUM(b.total),0) AS spent
                   FROM customers c
                   LEFT JOIN orders o ON o.customer_id = c.id AND o.status = 'Billed'
                   LEFT JOIN bills b ON b.order_id = o.id
                   WHERE c.name LIKE ? OR c.phone LIKE ? OR c.email LIKE ?
                   GROUP BY c.id ORDER BY c.name COLLATE NOCASE""", (like, like, like)))

    # -------------------------------------------------------------------- orders
    def create_order(self, user_id: int | None, customer_id: int | None, order_type: str,
                     table_note: str, items: Sequence[dict]) -> int:
        subtotal = sum(i["line_total"] for i in items)
        with self.tx() as c:
            order_id = c.execute(
                "INSERT INTO orders(user_id, customer_id, order_type, table_note, subtotal) VALUES (?,?,?,?,?)",
                (user_id, customer_id, order_type, table_note, subtotal)).lastrowid
            c.executemany(
                "INSERT INTO order_items(order_id, category, item_no, item_name, unit_price, quantity, line_total) "
                "VALUES (?,?,?,?,?,?,?)",
                [(order_id, i["category"], i["item_no"], i["item_name"], i["unit_price"],
                  i["quantity"], i["line_total"]) for i in items])
            return order_id

    _ORDER_SELECT = """SELECT o.*, COALESCE(c.name, 'Walk-in') AS customer_name,
                              COALESCE(u.username, '-') AS cashier,
                              (SELECT COALESCE(SUM(quantity),0) FROM order_items WHERE order_id=o.id) AS item_count
                       FROM orders o
                       LEFT JOIN customers c ON c.id = o.customer_id
                       LEFT JOIN users u ON u.id = o.user_id"""

    def list_orders(self, status: str | None = None, limit: int = 300) -> list[dict]:
        with self.tx() as c:
            if status:
                return _rows(c.execute(self._ORDER_SELECT + " WHERE o.status=? ORDER BY o.id DESC LIMIT ?",
                                       (status, limit)))
            return _rows(c.execute(self._ORDER_SELECT + " ORDER BY o.id DESC LIMIT ?", (limit,)))

    def get_order(self, order_id: int) -> dict | None:
        with self.tx() as c:
            row = c.execute(self._ORDER_SELECT + " WHERE o.id=?", (order_id,)).fetchone()
            if not row:
                return None
            order = dict(row)
            order["items"] = _rows(c.execute("SELECT * FROM order_items WHERE order_id=? ORDER BY id", (order_id,)))
            return order

    def cancel_order(self, order_id: int) -> None:
        with self.tx() as c:
            cur = c.execute("UPDATE orders SET status='Cancelled' WHERE id=? AND status='Open'", (order_id,))
            if cur.rowcount == 0:
                raise DatabaseError("Only open orders can be cancelled.")

    # --------------------------------------------------------------------- bills
    def create_bill(self, order_id: int, user_id: int | None, items: Sequence[dict], subtotal: int,
                    discount_pct: int, discount_amount: int, total: int, payment_method: str) -> int:
        """Atomically: refresh order lines, insert bill + sales rows, mark order Billed."""
        with self.tx() as c:
            status = c.execute("SELECT status FROM orders WHERE id=?", (order_id,)).fetchone()
            if status is None:
                raise DatabaseError("Order not found.")
            if status[0] != "Open":
                raise DatabaseError(f"Order is already {status[0].lower()}.")
            for item in items:
                c.execute("UPDATE order_items SET line_total=? WHERE id=?", (item["line_total"], item["id"]))
            bill_id = c.execute(
                "INSERT INTO bills(order_id, user_id, subtotal, discount_pct, discount_amount, total, payment_method) "
                "VALUES (?,?,?,?,?,?,?)",
                (order_id, user_id, subtotal, discount_pct, discount_amount, total, payment_method)).lastrowid
            paid_at = c.execute("SELECT paid_at FROM bills WHERE id=?", (bill_id,)).fetchone()[0]
            # Sales rows keep the Assembly line totals (before discount); the bill row holds the discount.
            c.executemany(
                "INSERT INTO sales(bill_id, sold_at, category, item_name, quantity, amount) VALUES (?,?,?,?,?,?)",
                [(bill_id, paid_at, i["category"], i["item_name"], i["quantity"], i["line_total"]) for i in items])
            c.execute("UPDATE orders SET status='Billed', subtotal=? WHERE id=?", (subtotal, order_id))
            return bill_id

    def get_bill(self, bill_id: int) -> dict | None:
        with self.tx() as c:
            row = c.execute(
                """SELECT b.*, o.order_type, o.table_note, o.created_at AS order_created,
                          COALESCE(cu.name,'Walk-in') AS customer_name, COALESCE(u.username,'-') AS cashier
                   FROM bills b JOIN orders o ON o.id=b.order_id
                   LEFT JOIN customers cu ON cu.id=o.customer_id
                   LEFT JOIN users u ON u.id=b.user_id WHERE b.id=?""", (bill_id,)).fetchone()
            if not row:
                return None
            bill = dict(row)
            bill["items"] = _rows(c.execute("SELECT * FROM order_items WHERE order_id=? ORDER BY id",
                                            (bill["order_id"],)))
            return bill

    # ------------------------------------------------------------------- reports
    def sales_report(self, period: str = "today") -> dict:
        bills_where = RANGES[period].format(col="b.paid_at")
        sales_where = RANGES[period].format(col="s.sold_at")
        with self.tx() as c:
            totals = dict(c.execute(
                f"""SELECT COUNT(*) AS bills, COALESCE(SUM(b.total),0) AS revenue,
                           COALESCE(SUM(b.discount_amount),0) AS discounts
                    FROM bills b WHERE {bills_where}""").fetchone())
            totals["average"] = totals["revenue"] // totals["bills"] if totals["bills"] else 0
            items_sold = c.execute(f"SELECT COALESCE(SUM(s.quantity),0) FROM sales s WHERE {sales_where}").fetchone()[0]
            totals["items_sold"] = items_sold
            by_category = _rows(c.execute(
                f"""SELECT s.category, SUM(s.amount) AS amount, SUM(s.quantity) AS quantity
                    FROM sales s WHERE {sales_where} GROUP BY s.category ORDER BY s.category"""))
            top_items = _rows(c.execute(
                f"""SELECT s.item_name, SUM(s.quantity) AS quantity, SUM(s.amount) AS amount
                    FROM sales s WHERE {sales_where}
                    GROUP BY s.item_name ORDER BY quantity DESC, amount DESC LIMIT 8"""))
            recent = _rows(c.execute(
                f"""SELECT b.id, b.order_id, b.paid_at, b.total, b.payment_method,
                           COALESCE(cu.name,'Walk-in') AS customer_name
                    FROM bills b JOIN orders o ON o.id=b.order_id
                    LEFT JOIN customers cu ON cu.id=o.customer_id
                    WHERE {bills_where} ORDER BY b.id DESC LIMIT 200"""))
        return {"totals": totals, "by_category": by_category, "top_items": top_items, "recent": recent}

    def dashboard_counts(self) -> dict:
        with self.tx() as c:
            return {
                "open_orders": c.execute("SELECT COUNT(*) FROM orders WHERE status='Open'").fetchone()[0],
                "customers": c.execute("SELECT COUNT(*) FROM customers").fetchone()[0],
                "today_revenue": c.execute(
                    "SELECT COALESCE(SUM(total),0) FROM bills WHERE date(paid_at)=date('now','localtime')").fetchone()[0],
                "today_bills": c.execute(
                    "SELECT COUNT(*) FROM bills WHERE date(paid_at)=date('now','localtime')").fetchone()[0],
            }
