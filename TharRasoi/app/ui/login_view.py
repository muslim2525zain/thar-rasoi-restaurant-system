"""Sign in and create-account screens."""
from __future__ import annotations

import customtkinter as ctk

from ..auth import AuthError, validate_password, validate_username
from ..config import APP_NAME, TAGLINE
from .theme import C, F
from .widgets import ArchArt, OrnamentRule, PasswordField, button, entry, field, label


class LoginView(ctk.CTkFrame):
    def __init__(self, parent, ctx, on_success, notice: str = ""):
        super().__init__(parent, fg_color=C.BG, corner_radius=0)
        self.ctx, self.on_success = ctx, on_success
        self.grid_columnconfigure(0, weight=5, uniform="cols")
        self.grid_columnconfigure(1, weight=4, uniform="cols")
        self.grid_rowconfigure(0, weight=1)

        art = ArchArt(self, bg=C.SIDEBAR, title=APP_NAME, subtitle=TAGLINE, photo_key="login")
        art.grid(row=0, column=0, sticky="nsew")

        right = ctk.CTkFrame(self, fg_color=C.BG, corner_radius=0)
        right.grid(row=0, column=1, sticky="nsew")
        right.grid_columnconfigure(0, weight=1)
        right.grid_rowconfigure(0, weight=1)
        self.form = ctk.CTkFrame(right, fg_color="transparent", width=380)
        self.form.grid(row=0, column=0)
        self._notice = notice
        self.show_login(notice=notice)

    # -------------------------------------------------------------------- helpers
    def _reset(self):
        for child in self.form.winfo_children():
            child.destroy()
        ctk.CTkFrame(self.form, fg_color="transparent", width=380, height=1).pack()   # fixes the form width

    def _message(self, text: str = "", kind: str = "error"):
        self.msg.configure(text=text, text_color=C.OK if kind == "ok" else C.DANGER)

    # ---------------------------------------------------------------- sign in view
    def show_login(self, notice: str = "", username: str = ""):
        self._reset()
        label(self.form, "Sign in", "title").pack(anchor="w")
        label(self.form, "Welcome back to the rasoi.", "body", C.MUTED).pack(anchor="w", pady=(2, 0))
        OrnamentRule(self.form, bg=C.BG).pack(anchor="w", pady=(10, 20))
        f, self.user_entry = field(self.form, "Username", placeholder="your username")
        f.pack(fill="x", pady=(0, 14))
        self.pass_field = PasswordField(self.form, "Password", "your password")
        self.pass_field.pack(fill="x")
        self.msg = label(self.form, notice, "small", C.OK if notice else C.DANGER, wraplength=360, justify="left",
                         anchor="w")
        self.msg.pack(fill="x", pady=(14, 6))
        if notice and "inactivity" in notice:
            self.msg.configure(text_color=C.GOLD_TEXT)
        self.submit = button(self.form, "Sign in", self._login, "gold", height=44)
        self.submit.pack(fill="x", pady=(4, 10))
        row = ctk.CTkFrame(self.form, fg_color="transparent")
        row.pack(fill="x")
        label(row, "New here?", "body", C.MUTED).pack(side="left")
        button(row, "Create an account", self.show_signup, "link", height=28, width=10).pack(side="left", padx=4)
        if username:
            self.user_entry.insert(0, username)
        for widget in (self.user_entry, self.pass_field.entry):
            widget.bind("<Return>", lambda _e: self._login())
        (self.pass_field.entry if username else self.user_entry).focus_set()

    def _login(self):
        username, password = self.user_entry.get(), self.pass_field.get()
        self.submit.configure(state="disabled", text="Signing in...")
        self._message("")

        def done(session):
            self.on_success(session)

        def failed(exc):
            self.submit.configure(state="normal", text="Sign in")
            self._message(str(exc) if isinstance(exc, AuthError) else f"Could not sign in: {exc}")
            self.pass_field.clear()

        self.ctx.run(lambda: self.ctx.auth.login(username, password), done, failed)

    # --------------------------------------------------------------- sign up view
    def show_signup(self):
        self._reset()
        label(self.form, "Create account", "title").pack(anchor="w")
        label(self.form, "Set up a login for the restaurant desk.", "body", C.MUTED).pack(anchor="w", pady=(2, 0))
        OrnamentRule(self.form, bg=C.BG).pack(anchor="w", pady=(10, 16))
        f, self.name_entry = field(self.form, "Full name", placeholder="e.g. Ayesha Khan")
        f.pack(fill="x", pady=(0, 12))
        f, self.reg_user = field(self.form, "Username", placeholder="3-20 letters, numbers, . or _")
        f.pack(fill="x", pady=(0, 12))
        self.reg_pass = PasswordField(self.form, "Password", "at least 8 characters")
        self.reg_pass.pack(fill="x", pady=(0, 4))
        self.rule = label(self.form, "Use 8+ characters with a letter and a number.", "small", C.MUTED, anchor="w")
        self.rule.pack(fill="x", pady=(0, 10))
        self.reg_confirm = PasswordField(self.form, "Confirm password", "type it again")
        self.reg_confirm.pack(fill="x")
        self.msg = label(self.form, "", "small", C.DANGER, wraplength=360, justify="left", anchor="w")
        self.msg.pack(fill="x", pady=(12, 4))
        self.submit = button(self.form, "Create account", self._signup, "gold", height=44)
        self.submit.pack(fill="x", pady=(4, 10))
        row = ctk.CTkFrame(self.form, fg_color="transparent")
        row.pack(fill="x")
        label(row, "Already registered?", "body", C.MUTED).pack(side="left")
        button(row, "Sign in", self.show_login, "link", height=28, width=10).pack(side="left", padx=4)
        self.reg_pass.entry.bind("<KeyRelease>", lambda _e: self._live_rule())
        self.reg_confirm.entry.bind("<Return>", lambda _e: self._signup())
        self.name_entry.focus_set()

    def _live_rule(self):
        pw = self.reg_pass.get()
        if not pw:
            self.rule.configure(text="Use 8+ characters with a letter and a number.", text_color=C.MUTED)
            return
        problem = validate_password(pw)
        self.rule.configure(text=problem or "Looks good.", text_color=C.DANGER if problem else C.OK)

    def _signup(self):
        name, user = self.name_entry.get(), self.reg_user.get().strip()
        pw, confirm = self.reg_pass.get(), self.reg_confirm.get()
        problem = (validate_username(user) if user else "Choose a username.")
        if not problem and len(" ".join(name.split())) < 2:
            problem = "Enter your full name."
        if problem:
            self._message(problem)
            return
        self.submit.configure(state="disabled", text="Creating...")
        self._message("")

        def done(_):
            self.show_login(notice="Account created. Sign in to continue.", username=user)

        def failed(exc):
            self.submit.configure(state="normal", text="Create account")
            self._message(str(exc))

        self.ctx.run(lambda: self.ctx.auth.register(user, name, pw, confirm), done, failed)
