"""
Bridge between Python and the real 8086 program (THAR.EXE).

How it works
------------
THAR.EXE is a 16-bit DOS program, so it is executed inside DOSBox. Python:

  1. writes the keystrokes the program expects into  ORDER.IN
  2. starts DOSBox, which runs   THAR.EXE < ORDER.IN > ORDER.OUT
  3. reads ORDER.OUT and parses what the Assembly program printed.

Everything the GUI shows as a menu item, a price or a line total was printed by
the Assembly program. Python never calculates a line total itself.

Keystroke protocol of THAR.EXE (taken from the source):
    <category 1-3> <item 1-9> <quantity 1-99> <Enter>   then  1 = main menu / 2 = exit
"""
from __future__ import annotations

import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable, Sequence

CATEGORIES = {1: "Breakfast", 2: "Lunch", 3: "Dinner"}
MAX_OUTPUT_BYTES = 512 * 1024
MENU_MARKER = "*** Choose your food from the menu ***"


class AsmError(Exception):
    """The Assembly program could not be run or returned something unexpected."""


class AsmNotAvailable(AsmError):
    """DOSBox or THAR.EXE is missing."""


@dataclass(frozen=True)
class MenuItem:
    category: int
    number: int
    name: str
    price: int


@dataclass(frozen=True)
class OrderLine:
    category: int
    item: int
    quantity: int

    def validate(self) -> None:
        if self.category not in CATEGORIES:
            raise AsmError(f"Invalid category {self.category!r} (expected 1-3).")
        if not 1 <= self.item <= 9:
            raise AsmError(f"Invalid item number {self.item!r} (expected 1-9).")
        if not 1 <= self.quantity <= 99:
            raise AsmError(f"Invalid quantity {self.quantity!r} (expected 1-99).")


def _windows_candidates() -> list[Path]:
    roots = [os.environ.get("ProgramFiles(x86)"), os.environ.get("ProgramFiles"),
             os.environ.get("LOCALAPPDATA")]
    names = ["DOSBox-0.74-3", "DOSBox-0.74-2", "DOSBox-0.74", "DOSBox", "DOSBox-X",
             "DOSBox Staging", "dosbox-staging"]
    exes = ["DOSBox.exe", "dosbox-x.exe", "dosbox.exe"]
    out = []
    for root in filter(None, roots):
        for name in names:
            for exe in exes:
                out.append(Path(root) / name / exe)
    return out


def find_dosbox(configured: str = "") -> Path | None:
    """Return the DOSBox executable, or None. Order: setting, env var, PATH, usual folders."""
    for candidate in (configured, os.environ.get("THAR_DOSBOX", "")):
        if candidate and Path(candidate).is_file():
            return Path(candidate)
    for name in ("dosbox", "dosbox-x", "dosbox-staging", "DOSBox"):
        found = shutil.which(name)
        if found:
            return Path(found)
    extra: list[Path] = []
    if sys.platform.startswith("win"):
        extra = _windows_candidates()
    elif sys.platform == "darwin":
        extra = [Path("/Applications/DOSBox.app/Contents/MacOS/DOSBox"),
                 Path("/Applications/dosbox-x.app/Contents/MacOS/dosbox-x")]
    for path in extra:
        if path.is_file():
            return path
    return None


class AsmEngine:
    """Runs THAR.EXE through DOSBox. Safe to call from worker threads."""

    def __init__(self, exe_path: Path, dosbox_path: str = "", timeout: float = 30.0):
        self.exe_path = Path(exe_path)
        self.dosbox_path = dosbox_path
        self.timeout = timeout
        self._lock = threading.Lock()
        self._menu: dict[int, list[MenuItem]] | None = None

    # ------------------------------------------------------------------ status
    def dosbox(self) -> Path | None:
        return find_dosbox(self.dosbox_path)

    def status(self) -> tuple[bool, str]:
        if not self.exe_path.is_file():
            return False, f"THAR.EXE not found at {self.exe_path}. Run: python tools/build_asm.py"
        if self.dosbox() is None:
            return False, ("DOSBox not found. Install DOSBox 0.74-3, then use 'Locate DOSBox...' on the "
                           "Welcome screen (or set dosbox_path in settings.json).")
        return True, "Assembly engine ready (THAR.EXE via DOSBox)"

    def set_dosbox_path(self, path: str) -> None:
        self.dosbox_path = path

    # ------------------------------------------------------------- low level run
    def run_keystrokes(self, keystrokes: str) -> str:
        """Feed raw keystrokes to THAR.EXE and return everything it printed."""
        ok, message = self.status()
        if not ok:
            raise AsmNotAvailable(message)
        dosbox = self.dosbox()
        assert dosbox is not None

        with self._lock:
            work = Path(tempfile.mkdtemp(prefix="tharasm_"))
            try:
                return self._run_in(work, dosbox, keystrokes)
            finally:
                shutil.rmtree(work, ignore_errors=True)

    def _run_in(self, work: Path, dosbox: Path, keystrokes: str) -> str:
        shutil.copyfile(self.exe_path, work / "THAR.EXE")
        (work / "ORDER.IN").write_bytes(keystrokes.encode("latin-1"))
        conf = work / "RUN.CONF"
        conf.write_text(
            "[sdl]\nfullscreen=false\noutput=surface\n"
            "[mixer]\nnosound=true\n"
            "[midi]\nmpu401=none\n"
            "[cpu]\ncycles=fixed 30000\n"
            "[autoexec]\n@echo off\n"
            f'mount c "{work}"\n'
            "c:\n"
            "THAR.EXE < ORDER.IN > ORDER.OUT\n"
            "exit\n",
            encoding="utf-8",
        )
        cmd = [str(dosbox), "-conf", str(conf)]
        kwargs: dict = {}
        env = os.environ.copy()
        env.setdefault("SDL_AUDIODRIVER", "dummy")
        if os.environ.get("THAR_HEADLESS"):
            env["SDL_VIDEODRIVER"] = "dummy"
        if sys.platform.startswith("win"):
            cmd.append("-noconsole")
            startup = subprocess.STARTUPINFO()
            startup.dwFlags |= subprocess.STARTF_USESHOWWINDOW
            startup.wShowWindow = 7  # SW_SHOWMINNOACTIVE: do not steal focus
            kwargs["startupinfo"] = startup
            kwargs["creationflags"] = 0x08000000  # CREATE_NO_WINDOW
        try:
            proc = subprocess.Popen(cmd, cwd=work, env=env, stdout=subprocess.DEVNULL,
                                    stderr=subprocess.DEVNULL, **kwargs)
        except OSError as exc:
            raise AsmNotAvailable(f"Could not start DOSBox: {exc}") from exc
        try:
            proc.wait(timeout=self.timeout)
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.wait()
            raise AsmError("The Assembly program did not finish in time (DOSBox was stopped).")

        out_file = work / "ORDER.OUT"
        if not out_file.is_file():
            raise AsmError("The Assembly program produced no output.")
        if out_file.stat().st_size > MAX_OUTPUT_BYTES:
            raise AsmError("The Assembly program produced unexpected output.")
        return out_file.read_bytes().decode("latin-1").replace("\r", "")

    # ------------------------------------------------------------- high level
    @staticmethod
    def _stream(lines: Sequence[OrderLine]) -> str:
        parts = []
        for index, line in enumerate(lines):
            line.validate()
            last = index == len(lines) - 1
            parts.append(f"{line.category}{line.item}{line.quantity}\r{'2' if last else '1'}")
        return "".join(parts)

    def price_lines(self, lines: Sequence[OrderLine]) -> list[int]:
        """Line totals computed by the Assembly program (one DOSBox run for all lines)."""
        lines = list(lines)
        if not lines:
            return []
        text = self.run_keystrokes(self._stream(lines))
        if "Invalid Entry" in text:
            raise AsmError("The Assembly program rejected the input.")
        if "Thank you for visiting Thar Rasoi" not in text:
            raise AsmError("The Assembly program did not exit cleanly.")
        totals = [int(n) for n in re.findall(r"Total price:\s*(\d+)\s*/-", text)]
        if len(totals) != len(lines):
            raise AsmError(f"Expected {len(lines)} totals from the Assembly program, got {len(totals)}.")
        return totals

    def load_menu(self, force: bool = False) -> dict[int, list[MenuItem]]:
        """Menus exactly as printed by THAR.EXE (names and prices come from its .data section)."""
        if self._menu is not None and not force:
            return self._menu
        probe = [OrderLine(c, 1, 1) for c in CATEGORIES]
        text = self.run_keystrokes(self._stream(probe))
        blocks = text.split(MENU_MARKER)[1:]
        if len(blocks) != len(CATEGORIES):
            raise AsmError("Could not read the menus from the Assembly program.")
        menu: dict[int, list[MenuItem]] = {}
        for category, block in zip(CATEGORIES, blocks):
            block = block.split("Enter your order")[0]
            found = re.findall(r"^(\d)\.\s+(.+?)\s+(\d+)/-\s*$", block, re.M)
            if len(found) != 9:
                raise AsmError(f"Expected 9 {CATEGORIES[category]} items, found {len(found)}.")
            menu[category] = [MenuItem(category, int(n), name.strip(), int(price)) for n, name, price in found]
        self._menu = menu
        return menu

    def menu(self) -> dict[int, list[MenuItem]]:
        return self.load_menu()
