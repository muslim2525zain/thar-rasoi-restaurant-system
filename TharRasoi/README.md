# Thar Rasoi: Restaurant Management System

Python desktop app (CustomTkinter + SQLite) that uses the original **8086 Assembly program** as its
real menu and billing engine.

## How the Assembly is integrated

`asm/thar_rasoi.asm` is your original program. `THAR.EXE` is a 16-bit DOS program, which 64-bit
Windows cannot run directly, so Python runs it inside **DOSBox**:

1. Python writes the keystrokes the program expects into `ORDER.IN`
   (`category 1-3`, `item 1-9`, `quantity 1-99`, Enter, then `1` = main menu / `2` = exit).
2. DOSBox runs `THAR.EXE < ORDER.IN > ORDER.OUT` (headless, in a temporary folder).
3. Python reads `ORDER.OUT` and parses what the Assembly program printed.

| Feature in the GUI | Where it comes from |
|---|---|
| Breakfast / Lunch / Dinner menus, dish names, prices | printed by `THAR.EXE` (its `.data` section) |
| Every line total (price x quantity) | `mul` in `THAR.EXE` |
| Bill subtotal | sum of the Assembly line totals; billing re-runs `THAR.EXE` for every line |

Python adds what the Assembly program never had: login, customers, order history, discount, payment
method, receipts, sales reports. Python never calculates a line total itself.

**One change to your Assembly file.** `qtyBuffer db 2,0,2 dup(?)` became `qtyBuffer db 3,0,3 dup(?)`.
DOS function 0Ah counts the Enter key inside the max-length byte, so `2` only allowed one digit and
quantities 10-99 could never be entered. The untouched original is in `asm/original/`.

## Look and photos

Warm cream pages, a rich brown sidebar and gold accents, with Georgia for names and headings and Segoe UI for
everything else. Colours and fonts live in one file (`app/ui/theme.py`).

Photos are optional and handled by `app/ui/images.py`: every photo is cropped to the same shape, given the same
rounded corners, resized once and cached. Where a photo is missing, a warm pattern tile with the dish's initial is
shown, so the layout never has holes. **No photos are bundled.** Add your own by following
`assets/images/README.md` (file names, and `python tools/prepare_images.py <folder>` to crop and shrink them).

## Project layout

```
TharRasoi/
  main.py                  start the app
  requirements.txt         customtkinter
  asm/
    thar_rasoi.asm         your program (one-line fix)
    original/              your original, unchanged
    build/THAR.EXE         assembled program used by the app
  app/
    asm_bridge.py          DOSBox + THAR.EXE integration
    database.py            SQLite (users, sessions, customers, orders, bills, sales)
    auth.py                PBKDF2 hashing, validation, lockout, sessions
    services.py            cart, orders, billing, receipt text
    context.py             shared state, background worker
    ui/                    theme, images, widgets, login, dashboard shell, pages (menu, orders, billing, sales, customers)
  tools/build_asm.py       rebuild THAR.EXE from the .asm
  tools/prepare_images.py  crop and shrink raw photos into assets/images/
  assets/images/           optional photos + README with the exact file names
  tests/                   backend tests and a GUI walkthrough
  data/                    thar_rasoi.db and receipts/ appear here after first run
```

## Setup (Windows, VS Code terminal)

1. Install **Python 3.10+** from python.org (tick "Add python.exe to PATH"; keep "tcl/tk" selected).
2. Install **DOSBox 0.74-3** from https://www.dosbox.com (default folder is fine).
3. In VS Code: File > Open Folder > `TharRasoi`, then open a terminal (Ctrl+`):

```powershell
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
python main.py
```

If PowerShell blocks `activate`, run `Set-ExecutionPolicy -Scope Process RemoteSigned` first, or use
`.venv\Scripts\activate.bat` in a Command Prompt terminal.

DOSBox is found automatically (PATH or the usual install folders). If it is installed somewhere else,
click **Locate DOSBox...** on the Welcome screen once, or put the path in `settings.json`:

```json
{ "dosbox_path": "D:\\Tools\\DOSBox-0.74-3\\DOSBox.exe" }
```

macOS / Linux: `pip install -r requirements.txt`, install DOSBox (`brew install dosbox` /
`sudo apt install dosbox python3-tk`), then `python3 main.py`.

First run: click **Create an account**, then sign in. All data is kept in `data/thar_rasoi.db`.

## Rebuilding THAR.EXE (optional)

`asm/build/THAR.EXE` is already assembled from `asm/thar_rasoi.asm`. If you edit the Assembly:

- **JWasm / UASM** (free, native): `python tools/build_asm.py` (add `--assembler path\to\uasm.exe` if not on PATH)
- **TASM** in DOSBox: `mount c "<project>\asm"`, `c:`, `tasm thar_rasoi.asm`, `tlink thar_rasoi.obj`
- **MASM** in DOSBox: `masm thar_rasoi.asm;` then `link thar_rasoi.obj;`
- **emu8086**: compile the `.asm`, save the `.exe`

Rename the result to `THAR.EXE` and place it in `asm/build/`. If you change the menu text or prices in the
`.asm`, the GUI picks them up automatically after you rebuild: the menu is read from the program.
Keep the keystroke flow (category, item, quantity, Enter, 1/2) and the `Total price:` line, because the bridge parses them.

## Tests

```powershell
python -m unittest tests.test_backend -v     # real THAR.EXE through DOSBox + database + auth
python tests/ui_walkthrough.py               # drives the real GUI end to end (opens the window)
```

On a Linux server without a display: `THAR_HEADLESS=1 python -m unittest tests.test_backend` and
`xvfb-run python tests/ui_walkthrough.py`.

## Notes

- Pages are built the first time you open them, and menu rows, photos and the cart list are cached or updated in
  place, so navigation stays quick.
- A DOSBox window may flash briefly while THAR.EXE runs (about one second per call).
- Passwords: PBKDF2-HMAC-SHA256, 240,000 iterations, random salt. 5 wrong attempts lock the account for 60 s.
  Sessions are stored in the database and end on logout, exit or after 30 idle minutes.
- Receipts are also saved as text files in `data/receipts/`.
