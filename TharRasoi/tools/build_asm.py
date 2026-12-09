"""Assemble asm/thar_rasoi.asm into asm/build/THAR.EXE.

Works with JWasm or UASM (free MASM-compatible assemblers that run natively on Windows,
Linux and macOS and write a DOS .exe directly). If neither is found, the script prints the
equivalent TASM / MASM commands to run inside DOSBox.

    python tools/build_asm.py
    python tools/build_asm.py --assembler "C:\\tools\\uasm\\uasm64.exe"
"""
from __future__ import annotations

import argparse
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SOURCE = ROOT / "asm" / "thar_rasoi.asm"
TARGET = ROOT / "asm" / "build" / "THAR.EXE"
CANDIDATES = ("jwasm", "jwasm.exe", "uasm", "uasm.exe", "uasm64", "uasm64.exe", "uasm32.exe")

MANUAL = """
No JWasm/UASM found. Build inside DOSBox with the assembler you already use:

  Mount the project's asm folder, e.g.   mount c "{asm}"   then   c:

  TASM :  tasm thar_rasoi.asm
          tlink thar_rasoi.obj
  MASM :  masm thar_rasoi.asm;
          link thar_rasoi.obj;

Rename the result to THAR.EXE and copy it to:  {target}
(emu8086 users: compile the .asm there and save the .exe as THAR.EXE in the same folder.)
"""


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--assembler", help="path to jwasm/uasm")
    args = parser.parse_args()

    exe = args.assembler or next((shutil.which(n) for n in CANDIDATES if shutil.which(n)), None)
    if not exe:
        print(MANUAL.format(asm=SOURCE.parent, target=TARGET))
        return 1
    TARGET.parent.mkdir(parents=True, exist_ok=True)
    cmd = [exe, "-mz", f"-Fo{TARGET}", str(SOURCE)]
    print(" ".join(cmd))
    try:
        result = subprocess.run(cmd, text=True, capture_output=True)
    except OSError as exc:
        print(f"Could not start the assembler: {exc}")
        print(MANUAL.format(asm=SOURCE.parent, target=TARGET))
        return 1
    sys.stdout.write(result.stdout)
    sys.stderr.write(result.stderr)
    if result.returncode != 0 or not TARGET.is_file():
        print("Assembly failed.")
        return result.returncode or 1
    if TARGET.read_bytes()[:2] != b"MZ":
        print("The output is not a DOS .exe (missing MZ header).")
        return 1
    print(f"OK: {TARGET} ({TARGET.stat().st_size} bytes)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
