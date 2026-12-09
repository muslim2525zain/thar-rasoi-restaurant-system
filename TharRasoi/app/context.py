"""Shared application state handed to every screen."""
from __future__ import annotations

import queue
import threading
import time
import tkinter as tk
import traceback
from typing import Callable

from .asm_bridge import AsmEngine, MenuItem
from .auth import AuthService, Session
from .config import ASM_EXE, DB_PATH, load_settings
from .database import Database
from .services import Cart, RestaurantService


class AppContext:
    def __init__(self, root):
        self.root = root
        settings = load_settings()
        self.db = Database(DB_PATH)
        self.auth = AuthService(self.db)
        self.engine = AsmEngine(ASM_EXE, settings.get("dosbox_path", ""))
        self.service = RestaurantService(self.db, self.engine)
        self.cart = Cart()
        self.session: Session | None = None

        self.menu: dict[int, list[MenuItem]] | None = None
        self.menu_state = "loading"          # loading | ready | error
        self.menu_message = "Reading the menus from the Assembly program..."
        self._menu_listeners: list[Callable[[], None]] = []

        self.toast: Callable[[str, str], None] = lambda message, kind="info": None
        self.navigate: Callable[[str], None] = lambda page: None
        self.pending_bill_order: int | None = None

        self._results: queue.Queue = queue.Queue()
        self._recalc_job = None
        self.cart.subscribe(self._schedule_recalc)
        self._poll()

    # ---------------------------------------------------------- background work
    def run(self, fn: Callable, ok: Callable | None = None, err: Callable | None = None) -> None:
        """Run fn in a worker thread. ok(value) / err(exc) are called on the UI thread.
        Without an err handler the error message is shown as a toast."""
        def work():
            try:
                self._results.put((ok, fn(), None, err))
            except Exception as exc:                      # noqa: BLE001 - reported to the user
                self._results.put((ok, None, exc, err))
        threading.Thread(target=work, daemon=True).start()

    run_safe = run

    def _poll(self) -> None:
        try:
            while True:
                ok, value, exc, err = self._results.get_nowait()
                try:
                    if exc is not None:
                        (err or (lambda e: self.toast(str(e) or e.__class__.__name__, "error")))(exc)
                    elif ok:
                        ok(value)
                except tk.TclError:
                    pass                                   # widget was destroyed meanwhile
                except Exception:                          # noqa: BLE001
                    traceback.print_exc()
        except queue.Empty:
            pass
        self.root.after(40, self._poll)

    # --------------------------------------------------------------------- menu
    def on_menu_change(self, fn: Callable[[], None]) -> None:
        self._menu_listeners.append(fn)

    def load_menu(self, force: bool = False) -> None:
        self.menu_state, self.menu_message = "loading", "Reading the menus from the Assembly program..."
        self._notify_menu()

        def done(menu):
            self.menu, self.menu_state, self.menu_message = menu, "ready", ""
            self._notify_menu()

        def failed(exc):
            self.menu, self.menu_state, self.menu_message = None, "error", str(exc)
            self._notify_menu()

        self.run_safe(lambda: self.engine.load_menu(force=force), done, failed)

    def _notify_menu(self) -> None:
        for fn in list(self._menu_listeners):
            try:
                fn()
            except tk.TclError:
                pass

    # --------------------------------------------------------- cart recalculation
    def _schedule_recalc(self) -> None:
        if self._recalc_job is not None:
            self.root.after_cancel(self._recalc_job)
        self._recalc_job = self.root.after(350, self._start_recalc) if self.cart.lines else None

    def _start_recalc(self) -> None:
        self._recalc_job = None
        version = self.cart.version
        lines = list(self.cart.lines)
        if not lines:
            return

        def done(totals):
            if version != self.cart.version:
                return                                     # the cart changed again; a newer run is coming
            for line, total in zip(lines, totals):
                line.line_total = total
            self.cart.totals_updated()

        def failed(exc):
            self.toast(f"Could not price the order: {exc}", "error")

        self.run_safe(lambda: self.service.price_cart(lines), done, failed)

    # ----------------------------------------------------------------- session
    def touch(self) -> None:
        if self.session:
            self.session.touch()
