"""Warm cream, earthy brown and gold design tokens, fonts and shared ttk styling."""
from __future__ import annotations

from tkinter import font as tkfont
from tkinter import ttk
from types import SimpleNamespace

import customtkinter as ctk

C = SimpleNamespace(
    # surfaces
    BG="#F6EEE0",            # page background: warm cream
    BG_ALT="#EFE4D0",        # quiet strips
    CARD="#FFFBF4",          # cards
    FIELD="#F4EAD9",         # inputs and nested panels
    BORDER="#E3D3B7",
    # sidebar (rich earthy brown)
    SIDEBAR="#3A2315",
    SIDEBAR_HOVER="#4B2E1B",
    SIDEBAR_ACTIVE="#5C3B22",
    SIDEBAR_TEXT="#EADCC4",
    SIDEBAR_MUTED="#B9A488",
    SIDEBAR_LINE="#5A3C28",
    # text
    TEXT="#33231A",
    MUTED="#7A6552",
    # accents
    BROWN="#6B4226",         # primary buttons, selected states
    BROWN_HOVER="#82522F",
    GOLD="#C99A3B",          # fills: badges, active bar, gold buttons
    GOLD_HOVER="#D9AE57",
    GOLD_TEXT="#94661A",     # gold used as text on cream (4.5:1)
    GOLD_ON_DARK="#E4B964",  # gold used as text on the brown sidebar
    GOLD_SOFT="#F3E3BC",     # pale gold tint
    ON_GOLD="#2E1B0E",
    ON_BROWN="#FFF6E6",
    TERRACOTTA="#B4532A",
    SAGE="#53794B",
    SAGE_SOFT="#E3EDDA",
    DANGER="#A8452A",
    DANGER_HOVER="#923A22",
    DANGER_SOFT="#F6DDD3",
    OK="#46703F",
)

ICONS = {
    "home": "\u2302", "breakfast": "\u2615", "lunch": "\u2600", "dinner": "\u263E",
    "orders": "\u2630", "billing": "\u25A3", "sales": "\u2726", "customers": "\u263A",
    "exit": "\u2715", "logout": "\u21E5",
}

_SERIF = ("Georgia", "Gelasio", "Cambria", "Palatino Linotype", "DejaVu Serif", "Times New Roman")
_SANS = ("Segoe UI", "Inter", "Helvetica Neue", "Helvetica", "DejaVu Sans", "Arial")
_MONO = ("Consolas", "Cascadia Mono", "DejaVu Sans Mono", "Courier New")

_fam: dict[str, str] = {}
_cache: dict[str, ctk.CTkFont] = {}


def setup_fonts(root) -> None:
    available = set(tkfont.families(root))

    def pick(options):
        return next((f for f in options if f in available), options[-1])

    _fam.update(serif=pick(_SERIF), sans=pick(_SANS), mono=pick(_MONO))


def family(kind: str) -> str:
    return _fam[kind]


# Type scale: serif for names and headings, sans for everything with numbers.
_SPEC = {
    "display": ("serif", 34, "bold"), "title": ("serif", 28, "bold"), "heading": ("serif", 19, "bold"),
    "item": ("serif", 16, "bold"), "number": ("sans", 27, "bold"), "price": ("sans", 15, "bold"),
    "body": ("sans", 13, "normal"), "bodyb": ("sans", 13, "bold"), "nav": ("sans", 14, "normal"),
    "navb": ("sans", 14, "bold"), "small": ("sans", 11, "normal"), "smallb": ("sans", 11, "bold"),
    "mono": ("mono", 12, "normal"), "button": ("sans", 13, "bold"),
}


def F(kind: str) -> ctk.CTkFont:
    """Named font. Created lazily because fonts need a running Tk root."""
    if kind not in _cache:
        fam, size, weight = _SPEC[kind]
        _cache[kind] = ctk.CTkFont(family=_fam[fam], size=size, weight=weight)
    return _cache[kind]


def style_ttk(root) -> None:
    style = ttk.Style(root)
    style.theme_use("clam")
    sans = _fam["sans"]
    style.configure("Thar.Treeview", background=C.CARD, fieldbackground=C.CARD, foreground=C.TEXT,
                    rowheight=36, borderwidth=0, relief="flat", font=(sans, 11))
    style.configure("Thar.Treeview.Heading", background=C.FIELD, foreground=C.BROWN, relief="flat",
                    borderwidth=0, font=(sans, 10, "bold"), padding=(8, 9))
    style.map("Thar.Treeview", background=[("selected", C.GOLD_SOFT)], foreground=[("selected", C.TEXT)])
    style.map("Thar.Treeview.Heading", background=[("active", C.FIELD)])
    style.layout("Thar.Treeview", [("Treeview.treearea", {"sticky": "nswe"})])
