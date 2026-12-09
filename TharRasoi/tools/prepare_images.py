"""Turn raw photos into the small, evenly cropped JPEGs the app uses.

    python tools/prepare_images.py path/to/raw_photos          process every photo in the folder
    python tools/prepare_images.py --list                      show the expected file names

File names decide the target: hero, login, breakfast, lunch, dinner, or a dish name
(for example "Aloo Paratha.jpg" or "aloo-paratha.png"). Anything else is reported and skipped.
Requires Pillow (already installed with the app).
"""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

from PIL import Image, ImageOps

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "assets" / "images"
SOURCE = ROOT / "asm" / "thar_rasoi.asm"
EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp", ".bmp", ".tif", ".tiff"}
SPECIAL = {"hero": (1280, 720), "login": (800, 1000), "breakfast": (960, 540), "lunch": (960, 540),
           "dinner": (960, 540)}
DISH_SIZE = (800, 450)


def slug(name: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")


def dish_slugs() -> dict[str, str]:
    """Dish names as printed by the Assembly program's .data section (slug -> name)."""
    text = SOURCE.read_text(encoding="utf-8", errors="replace")
    names = re.findall(r"^[bld]\d db 13,10,'\d\.\s+(.+?)\s+\d+/-\$'", text, re.M)
    return {slug(n): n for n in names}


def convert(path: Path, target: Path, size: tuple[int, int]) -> int:
    with Image.open(path) as raw:
        image = ImageOps.exif_transpose(raw).convert("RGB")
    image = ImageOps.fit(image, size, Image.LANCZOS, centering=(0.5, 0.5))
    target.parent.mkdir(parents=True, exist_ok=True)
    image.save(target, "JPEG", quality=82, optimize=True, progressive=True)
    return target.stat().st_size


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("folder", nargs="?", help="folder with raw photos")
    parser.add_argument("--list", action="store_true", help="print the expected names and exit")
    args = parser.parse_args()
    dishes = dish_slugs()
    if args.list or not args.folder:
        print("Special:", ", ".join(SPECIAL))
        print("Dishes :", ", ".join(dishes))
        return 0
    folder = Path(args.folder)
    if not folder.is_dir():
        print(f"Not a folder: {folder}")
        return 1
    done, skipped = 0, []
    for path in sorted(folder.iterdir()):
        if path.suffix.lower() not in EXTENSIONS:
            continue
        key = slug(path.stem)
        if key in SPECIAL:
            target, size = OUT / f"{key}.jpg", SPECIAL[key]
        elif key in dishes:
            target, size = OUT / "dishes" / f"{key}.jpg", DISH_SIZE
        else:
            skipped.append(path.name)
            continue
        try:
            kb = convert(path, target, size) / 1024
        except OSError as exc:
            print(f"  FAILED  {path.name}: {exc}")
            continue
        print(f"  ok      {path.name} -> {target.relative_to(ROOT)} ({kb:.0f} KB)")
        done += 1
    for name in skipped:
        print(f"  skipped {name}: name does not match a known image (run with --list)")
    print(f"{done} image(s) written. Restart the app to see them.")
    return 0 if done or not skipped else 1


if __name__ == "__main__":
    sys.exit(main())
