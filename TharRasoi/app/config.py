"""Paths, constants and the small JSON settings file."""
from __future__ import annotations

import json
import os
from pathlib import Path

APP_NAME = "Thar Rasoi"
TAGLINE = "Taste of Thar, straight from the rasoi"

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
DB_PATH = Path(os.environ.get("THAR_DB", DATA_DIR / "thar_rasoi.db"))
RECEIPT_DIR = DATA_DIR / "receipts"
ASM_DIR = BASE_DIR / "asm"
ASM_SOURCE = ASM_DIR / "thar_rasoi.asm"
ASM_EXE = ASM_DIR / "build" / "THAR.EXE"
SETTINGS_PATH = BASE_DIR / "settings.json"

IDLE_TIMEOUT_SECONDS = 30 * 60      # auto logout after 30 idle minutes
MAX_FAILED_LOGINS = 5
LOCKOUT_SECONDS = 60

DEFAULT_SETTINGS = {"dosbox_path": ""}


def load_settings() -> dict:
    data = dict(DEFAULT_SETTINGS)
    try:
        with open(SETTINGS_PATH, "r", encoding="utf-8") as fh:
            data.update(json.load(fh))
    except (OSError, ValueError):
        pass
    return data


def save_settings(settings: dict) -> None:
    with open(SETTINGS_PATH, "w", encoding="utf-8") as fh:
        json.dump(settings, fh, indent=2)
