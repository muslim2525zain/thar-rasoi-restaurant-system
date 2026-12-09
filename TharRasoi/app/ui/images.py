"""Photo handling: one place that loads, crops, rounds, caches and (if needed) fakes images.

* Real photos live in  assets/images/  (see assets/images/README.md for the file names).
* A missing photo falls back to a warm Rajasthani-pattern tile, so layouts never have holes.
* Every image is cropped to the same aspect ratio, given the same rounded corners and cached,
  so nothing is decoded or resized twice.
"""
from __future__ import annotations

import re
from collections import OrderedDict
from pathlib import Path

import customtkinter as ctk
from PIL import Image, ImageDraw, ImageFont, ImageOps

from ..config import BASE_DIR

IMAGE_DIR = BASE_DIR / "assets" / "images"
DISH_DIR = IMAGE_DIR / "dishes"
EXTENSIONS = (".jpg", ".jpeg", ".png", ".webp")
TILE_SIZE = (560, 350)
SOURCE_MAX = 960            # longest edge kept in memory for a decoded photo
CACHE_LIMIT = 160           # resized images kept before the oldest are dropped

# warm gradients for the fallback tiles: (top, bottom)
TILE_COLOURS = {
    "breakfast": ("#E9C27A", "#C98A3B"),
    "lunch": ("#D98E5F", "#A9532B"),
    "dinner": ("#8A5A3A", "#4A2C1B"),
    "hero": ("#D9A55A", "#7A4A28"),
    "login": ("#8A5A3A", "#3A2315"),
    "default": ("#DDB87A", "#A9743B"),
}
_SERIF_FILES = ("georgia.ttf", "Georgia.ttf", "GeorgiaBold.ttf", "DejaVuSerif-Bold.ttf", "DejaVuSerif.ttf",
                "Gelasio-Bold.ttf", "LiberationSerif-Bold.ttf")


def slug(name: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")


def _hex(colour: str) -> tuple[int, int, int]:
    return tuple(int(colour[i:i + 2], 16) for i in (1, 3, 5))  # type: ignore[return-value]


_fonts: dict[int, object] = {}


def _font(size: int):
    if size not in _fonts:
        _fonts[size] = _load_font(size)
    return _fonts[size]


def _load_font(size: int):
    for name in _SERIF_FILES:
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            continue
    return ImageFont.load_default(size)


class ImageStore:
    """Loads and caches images. Create one per app."""

    def __init__(self):
        self._sources: dict[str, Image.Image | None] = {}
        self._resized: OrderedDict[tuple, ctk.CTkImage] = OrderedDict()
        self._masks: dict[tuple, Image.Image] = {}
        self._bases: dict[str, Image.Image] = {}
        self._arches: dict[tuple, Image.Image] = {}
        self._index: dict[str, Path] | None = None

    # ------------------------------------------------------------ file lookup
    def _scan(self) -> dict[str, Path]:
        """One directory listing instead of many failed file lookups."""
        if self._index is None:
            self._index = {}
            for folder, prefix in ((IMAGE_DIR, ""), (DISH_DIR, "dishes/")):
                if folder.is_dir():
                    for path in sorted(folder.iterdir()):
                        if path.suffix.lower() in EXTENSIONS:
                            self._index.setdefault(prefix + path.stem.lower(), path)
        return self._index

    def has_photo(self, key: str) -> bool:
        return key.lower() in self._scan()

    def rescan(self) -> None:
        self._index = None
        self._sources.clear()
        self._resized.clear()

    # ----------------------------------------------------------------- source
    def _source(self, key: str, group: str = "default", label: str = "") -> Image.Image:
        """Decoded photo for `key`, or a generated tile when there is no photo file."""
        has_file = key.lower() in self._scan()
        cache_key = key if has_file else f"tile:{group}:{label}"
        cached = self._sources.get(cache_key)
        if cached is not None:
            return cached
        image = None
        if has_file:
            try:
                with Image.open(self._scan()[key.lower()]) as raw:
                    raw.draft("RGB", (SOURCE_MAX, SOURCE_MAX))     # fast, low-memory JPEG decode
                    image = ImageOps.exif_transpose(raw).convert("RGB")
                    image.thumbnail((SOURCE_MAX, SOURCE_MAX), Image.LANCZOS)
            except (OSError, ValueError):
                image = None
        if image is None:
            image = self._tile(group, label)
        self._sources[cache_key] = image
        return image

    def _tile_base(self, group: str) -> Image.Image:
        """Gradient + lattice + ring for one colour group, drawn once and reused for every dish."""
        if group in self._bases:
            return self._bases[group]
        w, h = TILE_SIZE
        top, bottom = TILE_COLOURS.get(group, TILE_COLOURS["default"])
        mask = Image.linear_gradient("L").resize((w, h))
        base = Image.composite(Image.new("RGB", (w, h), bottom), Image.new("RGB", (w, h), top), mask)
        over = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        d = ImageDraw.Draw(over)
        step = 42
        for row, y in enumerate(range(-step, h + step, step // 2)):
            for x in range(-step, w + step, step):
                cx = x + (step // 2 if row % 2 else 0)
                d.polygon([(cx, y - 11), (cx + 11, y), (cx, y + 11), (cx - 11, y)], outline=(255, 244, 220, 70))
        d.ellipse([w / 2 - 92, h / 2 - 92, w / 2 + 92, h / 2 + 92], outline=(255, 244, 220, 150), width=3)
        d.ellipse([w / 2 - 76, h / 2 - 76, w / 2 + 76, h / 2 + 76], fill=(255, 244, 220, 36))
        base = Image.alpha_composite(base.convert("RGBA"), over).convert("RGB")
        self._bases[group] = base
        return base

    def _tile(self, group: str, label: str) -> Image.Image:
        """Fallback artwork: warm gradient, jali (lattice) pattern and the dish initial."""
        image = self._tile_base(group).copy()
        letter = (label or "")[:1].upper()
        if letter:
            w, h = TILE_SIZE
            font = _font(118)
            d = ImageDraw.Draw(image)
            box = d.textbbox((0, 0), letter, font=font)
            d.text(((w - (box[2] - box[0])) / 2 - box[0], (h - (box[3] - box[1])) / 2 - box[1] - 5), letter,
                   font=font, fill=(255, 247, 232))
        return image

    # ----------------------------------------------------------------- masks
    def _mask(self, w: int, h: int, radius: int, corners: str) -> Image.Image:
        key = (w, h, radius, corners)
        if key not in self._masks:
            scale = 3                                   # draw big, shrink: smooth edges
            big = Image.new("L", (w * scale, h * scale), 0)
            d = ImageDraw.Draw(big)
            r = radius * scale
            d.rounded_rectangle([0, 0, w * scale - 1, h * scale - 1], radius=r, fill=255)
            if corners == "top":                        # square off the bottom corners
                d.rectangle([0, h * scale // 2, w * scale - 1, h * scale - 1], fill=255)
            self._masks[key] = big.resize((w, h), Image.LANCZOS)
        return self._masks[key]

    # ------------------------------------------------------------------- public
    def image(self, key: str, width: int, height: int, radius: int = 14, corners: str = "all",
              group: str = "default", label: str = "", scale: float = 1.0) -> ctk.CTkImage:
        """A CTkImage of exactly width x height (cover-cropped), with rounded corners.
        `group` / `label` only matter when there is no photo file and a tile is drawn instead."""
        width, height = max(8, int(width)), max(8, int(height))
        cache_key = (key, group, label, width, height, radius, corners, round(scale, 2))
        hit = self._resized.get(cache_key)
        if hit is not None:
            self._resized.move_to_end(cache_key)
            return hit
        pw, ph = max(8, round(width * scale)), max(8, round(height * scale))      # physical pixels
        fitted = ImageOps.fit(self._source(key, group, label), (pw, ph), Image.LANCZOS, centering=(0.5, 0.45))
        rgba = fitted.convert("RGBA")
        if radius:
            rgba.putalpha(self._mask(pw, ph, round(radius * scale), corners))
        image = ctk.CTkImage(light_image=rgba, dark_image=rgba, size=(width, height))
        self._resized[cache_key] = image
        while len(self._resized) > CACHE_LIMIT:
            self._resized.popitem(last=False)
        return image

    def arch(self, key: str, width: int, height: int, group: str = "default") -> Image.Image:
        """RGBA photo clipped to an arched (jharokha) window, for the login artwork."""
        cache_key = ("arch", key, group, width, height)
        if cache_key in self._arches:
            return self._arches[cache_key]
        fitted = ImageOps.fit(self._source(key, group), (width, height), Image.BILINEAR).convert("RGBA")
        scale = 2
        big = Image.new("L", (width * scale, height * scale), 0)
        d = ImageDraw.Draw(big)
        d.pieslice([0, 0, width * scale - 1, width * scale - 1], 180, 360, fill=255)
        d.rectangle([0, width * scale // 2, width * scale - 1, height * scale - 1], fill=255)
        fitted.putalpha(big.resize((width, height), Image.BILINEAR))
        if len(self._arches) > 6:
            self._arches.clear()
        self._arches[cache_key] = fitted
        return fitted
