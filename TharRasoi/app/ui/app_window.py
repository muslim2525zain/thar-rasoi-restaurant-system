"""Main window: owns the context, the toast and the login <-> dashboard switch."""
from __future__ import annotations

import customtkinter as ctk

from ..config import APP_NAME
from .login_view import LoginView
from .shell import MainShell
from .theme import C, F, setup_fonts, style_ttk
from ..context import AppContext


class TharRasoiApp(ctk.CTk):
    def __init__(self):
        super().__init__(fg_color=C.BG)
        ctk.set_appearance_mode("light")
        setup_fonts(self)
        style_ttk(self)
        self.title(f"{APP_NAME} - Restaurant Management")
        self.minsize(1060, 660)
        # fit smaller laptop screens (e.g. 1366x768) as well as large monitors
        width = min(1320, self.winfo_screenwidth() - 40)
        height = min(820, self.winfo_screenheight() - 90)
        x = max(0, (self.winfo_screenwidth() - width) // 2)
        y = max(0, (self.winfo_screenheight() - height) // 2 - 20)
        self.geometry(f"{width}x{height}+{x}+{y}")
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(0, weight=1)

        self.ctx = AppContext(self)
        self.ctx.toast = self.toast
        self.view = None
        self._toast_job = None
        self._toast = ctk.CTkLabel(self, text="", font=F("bodyb"), corner_radius=10, padx=18, pady=12,
                                   text_color=C.TEXT, fg_color=C.FIELD, wraplength=520)
        self.protocol("WM_DELETE_WINDOW", self.quit_app)
        self.ctx.load_menu()                    # runs THAR.EXE once to read the menus
        self.show_login()

    # ------------------------------------------------------------------ views
    def _swap(self, view):
        if self.view is not None:
            self.view.destroy()
        self.view = view
        view.grid(row=0, column=0, sticky="nsew")
        self._toast.lift()

    def show_login(self, notice: str = ""):
        self.ctx.session = None
        self.ctx.cart.lines.clear()
        self._swap(LoginView(self, self.ctx, self._signed_in, notice))

    def _signed_in(self, session):
        self.ctx.session = session
        self._swap(MainShell(self, self.ctx, self.logout, self.quit_app))

    def logout(self, reason: str = "logout"):
        session = self.ctx.session
        if session:
            self.ctx.auth.logout(session, reason)
        notice = "You were signed out after 30 minutes of inactivity." if reason == "timeout" else ""
        self.show_login(notice)

    def quit_app(self):
        session = self.ctx.session
        if session:
            try:
                self.ctx.auth.logout(session, "exit")
            except Exception:                    # noqa: BLE001 - closing anyway
                pass
        self.destroy()

    # ------------------------------------------------------------------ toast
    def toast(self, message: str, kind: str = "info"):
        colours = {"info": (C.SIDEBAR, C.SIDEBAR_TEXT), "ok": (C.OK, "#F4FFF0"),
                   "error": (C.DANGER, "#FFF2EC")}
        bg, fg = colours.get(kind, colours["info"])
        self._toast.configure(text=message, fg_color=bg, text_color=fg)
        self._toast.place(relx=0.5, rely=0.0, x=126 if self.ctx.session else 0, y=16, anchor="n")
        self._toast.lift()
        if self._toast_job:
            self.after_cancel(self._toast_job)
        self._toast_job = self.after(4500 if kind == "error" else 3200, self._toast.place_forget)
