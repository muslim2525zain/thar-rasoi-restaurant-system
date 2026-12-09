"""Dashboard shell: sidebar navigation, lazy page creation, idle timeout and logout."""
from __future__ import annotations

import time
from tkinter import messagebox

import customtkinter as ctk

from ..config import APP_NAME, IDLE_TIMEOUT_SECONDS, TAGLINE
from .theme import C, F, ICONS
from .widgets import Badge, DiamondBand, label

NAV = [
    ("home", "Welcome", "home"),
    ("breakfast", "Breakfast Menu", "breakfast"),
    ("lunch", "Lunch Menu", "lunch"),
    ("dinner", "Dinner Menu", "dinner"),
    ("orders", "Order Management", "orders"),
    ("billing", "Billing System", "billing"),
    ("sales", "Sales Summary", "sales"),
    ("customers", "Customer Information", "customers"),
]
DIVIDE_AFTER = {"home", "dinner"}          # thin rules that group the navigation


def _nav_text(icon: str, text: str) -> str:
    """Pad after the icon so every label starts at the same x, whatever the glyph width is."""
    font = F("nav")
    pad = max(2, round((34 - font.measure(icon)) / max(1, font.measure(" "))))
    return icon + " " * pad + text


class LazyPages(dict):
    """Pages are built the first time they are opened, which makes start-up much faster."""

    def __init__(self, factories):
        super().__init__()
        self._factories = factories

    def __missing__(self, key):
        page = self._factories[key]()
        self[key] = page
        return page

    def __contains__(self, key):
        return key in self._factories


def _factories(shell, ctx, parent):
    # imported here so a page's code (and its images) is only loaded when it is first opened
    def make(module, cls, *args):
        def build():
            mod = __import__(f"app.ui.pages.{module}", fromlist=[cls])
            return getattr(mod, cls)(parent, ctx, shell, *args)
        return build

    return {
        "home": make("home", "HomePage"),
        "breakfast": make("menu", "MenuPage", 1),
        "lunch": make("menu", "MenuPage", 2),
        "dinner": make("menu", "MenuPage", 3),
        "orders": make("orders", "OrdersPage"),
        "billing": make("billing", "BillingPage"),
        "sales": make("sales", "SalesPage"),
        "customers": make("customers", "CustomersPage"),
    }


class MainShell(ctk.CTkFrame):
    def __init__(self, parent, ctx, on_logout, on_exit):
        super().__init__(parent, fg_color=C.BG, corner_radius=0)
        self.ctx, self.on_logout, self.on_exit = ctx, on_logout, on_exit
        self.grid_columnconfigure(1, weight=1)
        self.grid_rowconfigure(0, weight=1)
        self.current: str | None = None
        self._last_db_touch = 0.0
        ctx.navigate = self.show

        self._build_sidebar()
        self.content = ctk.CTkFrame(self, fg_color=C.BG, corner_radius=0)
        self.content.grid(row=0, column=1, sticky="nsew")
        self.content.grid_columnconfigure(0, weight=1)
        self.content.grid_rowconfigure(0, weight=1)
        self.pages = LazyPages(_factories(self, ctx, self.content))
        self.show("home")

        for sequence in ("<Any-KeyPress>", "<Any-ButtonPress>", "<Motion>"):
            self.winfo_toplevel().bind_all(sequence, self._activity, add="+")
        self.after(15000, self._check_idle)

    # ------------------------------------------------------------------ sidebar
    def _build_sidebar(self):
        side = ctk.CTkFrame(self, fg_color=C.SIDEBAR, corner_radius=0, width=256)
        side.grid(row=0, column=0, sticky="nsw")
        side.grid_propagate(False)
        side.grid_columnconfigure(0, weight=1)
        side.grid_rowconfigure(30, weight=1)

        brand = ctk.CTkFrame(side, fg_color="transparent")
        brand.grid(row=0, column=0, sticky="ew", padx=24, pady=(28, 0))
        label(brand, APP_NAME, "title", "#FBF1DC").pack(anchor="w")
        label(brand, TAGLINE, "small", C.SIDEBAR_MUTED, wraplength=200, justify="left").pack(anchor="w", pady=(2, 0))
        DiamondBand(side, C.SIDEBAR, C.GOLD_ON_DARK, "#7A5A33").grid(row=1, column=0, sticky="ew", padx=24, pady=(16, 14))

        self.nav_buttons: dict[str, ctk.CTkButton] = {}
        self.nav_bars: dict[str, ctk.CTkFrame] = {}
        row_no = 2
        for key, text, icon in NAV:
            row = ctk.CTkFrame(side, fg_color="transparent")
            row.grid(row=row_no, column=0, sticky="ew", padx=(12, 16), pady=1)
            row.grid_columnconfigure(1, weight=1)
            bar = ctk.CTkFrame(row, fg_color="transparent", width=4, height=28, corner_radius=2)
            bar.grid(row=0, column=0, padx=(0, 6))
            btn = ctk.CTkButton(row, text=_nav_text(ICONS[icon], text), anchor="w", height=42, corner_radius=10,
                                fg_color="transparent", hover_color=C.SIDEBAR_HOVER, text_color=C.SIDEBAR_TEXT,
                                font=F("nav"), command=lambda k=key: self.show(k))
            btn.grid(row=0, column=1, sticky="ew")
            self.nav_buttons[key], self.nav_bars[key] = btn, bar
            row_no += 1
            if key in DIVIDE_AFTER:
                ctk.CTkFrame(side, fg_color=C.SIDEBAR_LINE, height=1).grid(
                    row=row_no, column=0, sticky="ew", padx=28, pady=8)
                row_no += 1

        foot = ctk.CTkFrame(side, fg_color="transparent")
        foot.grid(row=31, column=0, sticky="ew", padx=18, pady=(8, 20))
        session = self.ctx.session
        user = ctk.CTkFrame(foot, fg_color=C.SIDEBAR_HOVER, corner_radius=12)
        user.pack(fill="x", pady=(0, 10))
        user.grid_columnconfigure(1, weight=1)
        initial = (session.full_name or session.username)[:1].upper()
        Badge(user, initial, 38, C.GOLD, C.ON_GOLD).grid(row=0, column=0, rowspan=2, padx=(12, 10), pady=10)
        label(user, session.full_name, "bodyb", "#FBF1DC", anchor="w", wraplength=150, justify="left").grid(
            row=0, column=1, sticky="w", pady=(10, 0))
        label(user, f"@{session.username}", "small", C.SIDEBAR_MUTED, anchor="w").grid(
            row=1, column=1, sticky="w", pady=(0, 10))
        ctk.CTkButton(foot, text=f"{ICONS['logout']}   Log out", command=self.on_logout, height=36, corner_radius=10,
                      fg_color="transparent", hover_color=C.SIDEBAR_HOVER, text_color=C.SIDEBAR_TEXT,
                      border_width=1, border_color=C.SIDEBAR_LINE, font=F("button")).pack(fill="x", pady=(0, 8))
        ctk.CTkButton(foot, text=f"{ICONS['exit']}   Exit Application", command=self._exit, height=36,
                      corner_radius=10, fg_color="transparent", hover_color="#5A2E22", text_color="#F2A98F",
                      border_width=1, border_color="#8A4A36", font=F("button")).pack(fill="x")

    # --------------------------------------------------------------- navigation
    def show(self, key: str) -> None:
        if key not in self.pages:
            return
        page = self.pages[key]
        previous = self.pages.get(self.current) if self.current else None   # .get never builds a page
        if previous is not None and self.current != key:
            previous.grid_remove()                                          # hidden pages take no layout time
        for name, btn in self.nav_buttons.items():
            active = name == key
            btn.configure(fg_color=C.SIDEBAR_ACTIVE if active else "transparent",
                          text_color=C.GOLD_ON_DARK if active else C.SIDEBAR_TEXT)
            self.nav_bars[name].configure(fg_color=C.GOLD if active else "transparent")
        page.grid(row=0, column=0, sticky="nsew")
        self.current = key
        page.on_show()

    def _exit(self):
        if messagebox.askyesno(APP_NAME, "Exit Thar Rasoi? You will be logged out.", parent=self.winfo_toplevel()):
            self.on_exit()

    # --------------------------------------------------------- session handling
    def _activity(self, _event=None):
        self.ctx.touch()
        now = time.time()
        if self.ctx.session and now - self._last_db_touch > 60:
            self._last_db_touch = now
            self.ctx.run(lambda s=self.ctx.session: self.ctx.auth.touch(s), None, lambda e: None)

    def _check_idle(self):
        session = self.ctx.session
        if session and session.is_expired(IDLE_TIMEOUT_SECONDS):
            self.on_logout("timeout")
            return
        self.after(15000, self._check_idle)
