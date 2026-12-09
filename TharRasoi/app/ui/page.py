"""Base class for the screens shown inside the dashboard."""
from __future__ import annotations

import customtkinter as ctk

from .theme import C
from .widgets import OrnamentRule, label


class Page(ctk.CTkFrame):
    title = ""
    subtitle = ""

    def __init__(self, parent, ctx, shell):
        super().__init__(parent, fg_color=C.BG, corner_radius=0)
        self.ctx, self.shell = ctx, shell
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(1, weight=1)

        head = ctk.CTkFrame(self, fg_color="transparent")
        head.grid(row=0, column=0, sticky="ew", padx=34, pady=(22, 12))
        head.grid_columnconfigure(0, weight=1)
        self.title_label = label(head, self.title, "title", C.TEXT)
        self.title_label.grid(row=0, column=0, sticky="w")
        self.subtitle_label = label(head, self.subtitle, "body", C.MUTED)
        self.subtitle_label.grid(row=1, column=0, sticky="w", pady=(1, 0))
        OrnamentRule(head, bg=C.BG).grid(row=2, column=0, sticky="w", pady=(10, 0))
        self.actions = ctk.CTkFrame(head, fg_color="transparent", width=1, height=1)
        self.actions.grid(row=0, column=1, rowspan=2, sticky="e")

        self.body = ctk.CTkFrame(self, fg_color="transparent")
        self.body.grid(row=1, column=0, sticky="nsew", padx=34, pady=(0, 26))

    def on_show(self) -> None:
        """Called every time the page becomes visible."""
