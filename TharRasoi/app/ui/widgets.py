"""Reusable building blocks: cards, buttons, form fields, tables, steppers, photos and ornaments."""
from __future__ import annotations

import math
import tkinter as tk
from tkinter import ttk
from typing import Callable, Sequence

import customtkinter as ctk
from PIL import ImageTk

from .images import ImageStore
from .theme import C, F, family

STORE = ImageStore()          # one shared photo cache for the whole app


# --------------------------------------------------------------------------- basics
def card(parent, **kw) -> ctk.CTkFrame:
    opts = dict(fg_color=C.CARD, corner_radius=14, border_width=1, border_color=C.BORDER)
    opts.update(kw)
    return ctk.CTkFrame(parent, **opts)


def panel(parent, **kw) -> ctk.CTkFrame:
    opts = dict(fg_color=C.FIELD, corner_radius=10)
    opts.update(kw)
    return ctk.CTkFrame(parent, **opts)


def label(parent, text="", font="body", color=C.TEXT, **kw) -> ctk.CTkLabel:
    return ctk.CTkLabel(parent, text=text, font=F(font), text_color=color, **kw)


def button(parent, text, command=None, kind="primary", width=0, height=38, **kw) -> ctk.CTkButton:
    palette = {
        "primary": dict(fg_color=C.BROWN, hover_color=C.BROWN_HOVER, text_color=C.ON_BROWN),
        "gold": dict(fg_color=C.GOLD, hover_color=C.GOLD_HOVER, text_color=C.ON_GOLD),
        "ghost": dict(fg_color="transparent", hover_color=C.FIELD, text_color=C.BROWN,
                      border_width=1, border_color=C.BORDER),
        "danger": dict(fg_color="transparent", hover_color=C.DANGER_SOFT, text_color=C.DANGER,
                       border_width=1, border_color=C.DANGER),
        "link": dict(fg_color="transparent", hover_color=C.FIELD, text_color=C.GOLD_TEXT),
    }[kind]
    opts = dict(corner_radius=10, font=F("button"), height=height, **palette)
    if width:
        opts["width"] = width
    opts.update(kw)
    return ctk.CTkButton(parent, text=text, command=command, **opts)


def entry(parent, placeholder="", show="", width=200, **kw) -> ctk.CTkEntry:
    opts = dict(placeholder_text=placeholder, show=show, width=width, height=40, corner_radius=10,
                fg_color=C.FIELD, border_color=C.BORDER, border_width=1, text_color=C.TEXT,
                placeholder_text_color=C.MUTED, font=F("body"))
    opts.update(kw)
    return ctk.CTkEntry(parent, **opts)


def segmented(parent, values: Sequence[str], command: Callable[[str], None] | None = None, **kw):
    opts = dict(values=list(values), command=command, fg_color=C.FIELD, selected_color=C.GOLD,
                selected_hover_color=C.GOLD_HOVER, unselected_color=C.FIELD,
                unselected_hover_color=C.BORDER, text_color=C.TEXT, font=F("bodyb"), height=36,
                corner_radius=10, border_width=2)
    opts.update(kw)
    return ctk.CTkSegmentedButton(parent, **opts)


def combo(parent, values: Sequence[str], command=None, width=240, **kw) -> ctk.CTkComboBox:
    opts = dict(values=list(values), command=command, width=width, height=40, corner_radius=10,
                fg_color=C.FIELD, border_color=C.BORDER, border_width=1, button_color=C.BROWN,
                button_hover_color=C.BROWN_HOVER, text_color=C.TEXT, font=F("body"),
                dropdown_fg_color=C.CARD, dropdown_text_color=C.TEXT,
                dropdown_hover_color=C.GOLD_SOFT, dropdown_font=F("body"), state="readonly")
    opts.update(kw)
    return ctk.CTkComboBox(parent, **opts)


def field(parent, title: str, **entry_kw):
    """A titled entry. Returns (frame, entry)."""
    frame = ctk.CTkFrame(parent, fg_color="transparent")
    label(frame, title, "smallb", C.MUTED).pack(anchor="w", pady=(0, 4))
    e = entry(frame, width=10, **entry_kw)
    e.pack(fill="x")
    return frame, e


class PasswordField(ctk.CTkFrame):
    """Entry with a show/hide toggle."""

    def __init__(self, parent, title: str, placeholder: str = ""):
        super().__init__(parent, fg_color="transparent")
        label(self, title, "smallb", C.MUTED).pack(anchor="w", pady=(0, 4))
        row = ctk.CTkFrame(self, fg_color="transparent")
        row.pack(fill="x")
        row.grid_columnconfigure(0, weight=1)
        self.entry = entry(row, placeholder, show="\u2022", width=10)
        self.entry.grid(row=0, column=0, sticky="ew")
        self._shown = False
        self.toggle = button(row, "Show", self._toggle, "ghost", width=64, height=40)
        self.toggle.grid(row=0, column=1, padx=(8, 0))

    def _toggle(self) -> None:
        self._shown = not self._shown
        self.entry.configure(show="" if self._shown else "\u2022")
        self.toggle.configure(text="Hide" if self._shown else "Show")

    def get(self) -> str:
        return self.entry.get()

    def clear(self) -> None:
        self.entry.delete(0, "end")


class Stepper(ctk.CTkFrame):
    """Quantity control, 1-99."""

    def __init__(self, parent, value: int = 1, command: Callable[[int], None] | None = None, minimum=1):
        super().__init__(parent, fg_color=C.FIELD, corner_radius=10, border_width=1, border_color=C.BORDER)
        self.value, self.command, self.minimum = value, command, minimum
        kw = dict(width=30, height=28, corner_radius=8, fg_color="transparent", hover_color=C.BORDER,
                  text_color=C.BROWN, font=F("bodyb"))
        self.minus = ctk.CTkButton(self, text="\u2212", command=lambda: self.bump(-1), **kw)
        self.plus = ctk.CTkButton(self, text="+", command=lambda: self.bump(1), **kw)
        self.text = label(self, str(value), "bodyb", width=30)
        self.minus.grid(row=0, column=0, padx=(2, 0), pady=2)
        self.text.grid(row=0, column=1)
        self.plus.grid(row=0, column=2, padx=(0, 2), pady=2)

    def bump(self, delta: int) -> None:
        new = max(self.minimum, min(99, self.value + delta))
        if new != self.value:
            self.set(new)
            if self.command:
                self.command(new)

    def set(self, value: int) -> None:
        self.value = value
        self.text.configure(text=str(value))

    def get(self) -> int:
        return self.value


# ----------------------------------------------------------------------------- table
class Table(ctk.CTkFrame):
    """Styled ttk.Treeview with a scrollbar. columns = [(key, heading, width, anchor)]."""

    def __init__(self, parent, columns: Sequence[tuple], height: int = 8, on_select=None, on_double=None,
                 empty: str = "Nothing here yet."):
        super().__init__(parent, fg_color=C.CARD, corner_radius=10, border_width=1, border_color=C.BORDER)
        self._empty = label(self, empty, "body", C.MUTED, fg_color=C.CARD)
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(0, weight=1)
        keys = [c[0] for c in columns]
        self.tree = ttk.Treeview(self, columns=keys, show="headings", style="Thar.Treeview",
                                 selectmode="browse", height=height)
        for key, heading, width, anchor in columns:
            self.tree.heading(key, text=heading, anchor=anchor)
            self.tree.column(key, width=width, minwidth=40, anchor=anchor, stretch=True)
        self.tree.tag_configure("odd", background=C.CARD)
        self.tree.tag_configure("even", background="#FAF2E4")
        bar = ctk.CTkScrollbar(self, command=self.tree.yview, fg_color=C.CARD, width=12,
                               button_color=C.BORDER, button_hover_color=C.GOLD)
        self.tree.configure(yscrollcommand=bar.set)
        self.tree.grid(row=0, column=0, sticky="nsew", padx=(2, 0), pady=2)
        bar.grid(row=0, column=1, sticky="ns", padx=(2, 3), pady=4)
        self._empty.place(relx=0.5, rely=0.5, anchor="center")
        if on_select:
            self.tree.bind("<<TreeviewSelect>>", lambda _e: on_select(self.selected()))
        if on_double:
            self.tree.bind("<Double-1>", lambda _e: on_double(self.selected()))

    def set_rows(self, rows: Sequence[Sequence], iids: Sequence | None = None, keep_selection=True) -> None:
        previous = self.selected() if keep_selection else None
        self.tree.delete(*self.tree.get_children())
        for index, row in enumerate(rows):
            iid = str(iids[index]) if iids is not None else str(index)
            self.tree.insert("", "end", iid=iid, values=list(row), tags=("even" if index % 2 else "odd",))
        if previous is not None and self.tree.exists(previous):
            self.tree.selection_set(previous)
        if rows:
            self._empty.place_forget()
        else:
            self._empty.place(relx=0.5, rely=0.5, anchor="center")

    def selected(self) -> str | None:
        sel = self.tree.selection()
        return sel[0] if sel else None

    def clear_selection(self) -> None:
        self.tree.selection_remove(self.tree.selection())


# ------------------------------------------------------------------------- photos
class PhotoFrame(ctk.CTkFrame):
    """A photo that always has the same aspect ratio and rounded corners, whatever width it is given.

    The image is re-rendered only when the width changes (debounced), and every rendered size is
    cached, so resizing the window stays smooth.
    """

    def __init__(self, parent, key: str, aspect: float = 16 / 10, radius: int = 14, corners: str = "all",
                 group: str = "default", label_text: str = "", max_width: int = 720, bg: str = C.CARD, **kw):
        super().__init__(parent, fg_color="transparent", width=1, height=1, **kw)
        self.key, self.aspect, self.radius, self.corners = key, aspect, radius, corners
        self.group, self.label_text, self.max_width = group, label_text, max_width
        self._shown_width = 0
        self._job = None
        self._picture = ctk.CTkLabel(self, text="", fg_color=bg)      # bg shows through the rounded corners
        self._picture.place(relx=0.5, y=0, anchor="n")
        self.bind("<Configure>", self._on_configure)

    def _scale(self) -> float:
        try:
            return float(self._get_widget_scaling())
        except Exception:                                     # noqa: BLE001
            return 1.0

    def _on_configure(self, event) -> None:
        if self._job is None:
            self._job = self.after(40, self._render)

    def _render(self) -> None:
        self._job = None
        scale = self._scale()
        width = int(self.winfo_width() / scale)
        width = min(self.max_width, width)
        if width < 48 or width == self._shown_width:
            return
        self._shown_width = width
        height = round(width / self.aspect)
        self._picture.configure(image=STORE.image(self.key, width, height, self.radius, self.corners,
                                                  self.group, self.label_text, scale))
        self.configure(height=height)


# ---------------------------------------------------------------------- ornaments
def _diamond(canvas: tk.Canvas, x: float, y: float, r: float, fill: str) -> None:
    canvas.create_polygon(x, y - r, x + r, y, x, y + r, x - r, y, fill=fill, outline="")


class OrnamentRule(tk.Canvas):
    """A short gold rule with a centre diamond, used under page titles."""

    def __init__(self, parent, bg: str = C.BG, width: int = 110, colour: str = C.GOLD):
        super().__init__(parent, width=width, height=12, bg=bg, highlightthickness=0, bd=0)
        mid = width / 2
        self.create_line(0, 6, mid - 10, 6, fill=colour, width=1)
        self.create_line(mid + 10, 6, width, 6, fill=colour, width=1)
        _diamond(self, mid, 6, 5, colour)


class DiamondBand(tk.Canvas):
    """A row of small diamonds (a traditional border motif)."""

    def __init__(self, parent, bg: str, colour: str, alt: str, height: int = 16):
        super().__init__(parent, height=height, bg=bg, highlightthickness=0, bd=0)
        self._colour, self._alt, self._width = colour, alt, 0
        self.bind("<Configure>", self._draw)

    def _draw(self, event) -> None:
        if event.width == self._width:
            return
        self._width = event.width
        self.delete("all")
        spacing = 18
        count = max(1, event.width // spacing)
        start = (event.width - (count - 1) * spacing) / 2
        mid = int(self["height"]) / 2
        for n in range(count):
            _diamond(self, start + n * spacing, mid, 3.5, self._colour if n % 2 == 0 else self._alt)


# ------------------------------------------------------------------------- arch art
def draw_arch(canvas: tk.Canvas, width: int, height: int, title: str | None = None,
              subtitle: str | None = None, photo_key: str | None = None) -> None:
    """A jharokha-style arch. With a photo it frames the photo; without, a desert sun and dunes."""
    canvas.delete("all")
    if width < 80 or height < 160:
        return
    text_room = 118 if title else 34
    aw = min(width - 80, int((height - text_room - 30) * 0.80))
    top, bottom = 26, height - text_room
    cx = width / 2
    rings = ((0, 2, C.GOLD_ON_DARK), (14, 1, "#A87E36"), (28, 1, "#6E4E32"))
    for inset, w, col in rings:
        half = aw / 2 - inset
        y_top = top + inset
        canvas.create_arc(cx - half, y_top, cx + half, y_top + 2 * half, start=0, extent=180, style="arc",
                          outline=col, width=w)
        canvas.create_line(cx - half, y_top + half, cx - half, bottom, fill=col, width=w)
        canvas.create_line(cx + half, y_top + half, cx + half, bottom, fill=col, width=w)
    inner = aw / 2 - 28
    ix0, ix1 = cx - inner, cx + inner
    top_in = top + 28
    mid_y = top_in + inner
    if photo_key and STORE.has_photo(photo_key):
        w_img, h_img = int(inner * 2) - 2, int(bottom - top_in) - 2
        art = STORE.arch(photo_key, w_img, h_img, "login")
        canvas._photo = ImageTk.PhotoImage(art)                    # keep a reference
        canvas.create_image(cx, top_in + 1, image=canvas._photo, anchor="n")
    else:
        sun_r = inner * 0.34
        sun_y = mid_y - inner * 0.18
        canvas.create_oval(cx - sun_r * 1.5, sun_y - sun_r * 1.5, cx + sun_r * 1.5, sun_y + sun_r * 1.5,
                           outline="#7A583A", width=1)
        canvas.create_oval(cx - sun_r, sun_y - sun_r, cx + sun_r, sun_y + sun_r, fill=C.GOLD, outline="")
        span = bottom - mid_y
        steps = 40
        for k, (colour, freq, phase, amp) in enumerate((("#6B4630", 1.3, 0.4, 16), ("#8A5C38", 1.0, 2.1, 20),
                                                        ("#4A2D1B", 1.6, 4.0, 14))):
            base = mid_y + span * (0.36 + 0.2 * k)
            pts = []
            for n in range(steps + 1):
                x = ix0 + (ix1 - ix0) * n / steps
                y = base + amp * math.sin(2 * math.pi * freq * n / steps + phase) + 6 * math.sin(7 * n / steps + k)
                pts += [x, min(y, bottom - 2)]
            pts += [ix1 - 1, bottom - 1, ix0 + 1, bottom - 1]
            canvas.create_polygon(pts, fill=colour, outline="")
    canvas.create_line(cx - aw / 2 - 12, bottom, cx + aw / 2 + 12, bottom, fill=C.GOLD_ON_DARK, width=2)
    spacing = 22
    count = int((aw + 24) // spacing)
    start = cx - (count - 1) * spacing / 2
    for n in range(count):
        _diamond(canvas, start + n * spacing, bottom + 14, 4, C.GOLD_ON_DARK if n % 2 == 0 else "#A87E36")
    if title:
        canvas.create_text(cx, bottom + 54, text=title, fill="#FBF1DC", font=(family("serif"), 31, "bold"))
    if subtitle:
        canvas.create_text(cx, bottom + 86, text=subtitle, fill=C.SIDEBAR_MUTED, font=(family("sans"), 11),
                           width=width - 60)


class ArchArt(tk.Canvas):
    def __init__(self, parent, bg: str = C.SIDEBAR, title: str | None = None, subtitle: str | None = None,
                 photo_key: str | None = None, **kw):
        super().__init__(parent, bg=bg, highlightthickness=0, bd=0, **kw)
        self._size = (0, 0)
        self._args = (title, subtitle, photo_key)
        self._job = None
        self.bind("<Configure>", self._on_configure)

    def _on_configure(self, event) -> None:
        if (event.width, event.height) != self._size:
            self._size = (event.width, event.height)
            if self._job is None:                       # redraw once the window stops moving
                self._job = self.after(60, self._redraw)

    def _redraw(self) -> None:
        self._job = None
        draw_arch(self, self._size[0], self._size[1], *self._args)


class Badge(ctk.CTkFrame):
    """A round chip with a glyph or letter in it."""

    def __init__(self, parent, text: str, size: int = 34, fg: str = C.GOLD_SOFT, color: str = C.GOLD_TEXT,
                 font: str = "bodyb"):
        super().__init__(parent, width=size, height=size, corner_radius=size // 2, fg_color=fg)
        self.grid_propagate(False)
        self.pack_propagate(False)
        self.text = ctk.CTkLabel(self, text=text, font=F(font), text_color=color, fg_color="transparent")
        self.text.place(relx=0.5, rely=0.5, anchor="center")


def stat_card(parent, title: str, value: str = "-", note: str = "", icon: str = ""):
    """KPI card. Returns (frame, value_label, note_label)."""
    frame = card(parent)
    frame.grid_columnconfigure(0, weight=1)
    label(frame, title, "smallb", C.MUTED).grid(row=0, column=0, sticky="w", padx=(18, 4), pady=(16, 0))
    if icon:
        Badge(frame, icon).grid(row=0, column=1, rowspan=2, sticky="ne", padx=(4, 14), pady=(12, 0))
    value_label = label(frame, value, "number", C.TEXT)
    value_label.grid(row=1, column=0, sticky="w", padx=18, pady=(0, 0))
    note_label = label(frame, note, "small", C.MUTED)
    note_label.grid(row=2, column=0, columnspan=2, sticky="w", padx=18, pady=(0, 14))
    return frame, value_label, note_label
