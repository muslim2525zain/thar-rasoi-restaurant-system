"""End-to-end walkthrough of the real GUI: sign up, log in, build orders (priced by THAR.EXE),
bill them, check sales, customers and logout. Prints each result.

    python tests/ui_walkthrough.py            (needs a display; on Linux: xvfb-run python tests/ui_walkthrough.py)
    python tests/ui_walkthrough.py --shots out_folder      also saves screenshots (needs ImageMagick 'import')

A throwaway database is used, so your real data is not touched.
"""
import os, sys, time, subprocess, traceback
import tempfile; _tmp = tempfile.mkdtemp(); os.environ["THAR_DB"] = os.path.join(_tmp, "walkthrough.db")
os.environ.setdefault("THAR_HEADLESS", "1" if sys.platform.startswith("linux") else "")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from app.ui.app_window import TharRasoiApp
from app.ui.login_view import LoginView
from app.ui.shell import MainShell

app = TharRasoiApp()
app.geometry("1320x820+0+0")

def pump(sec=0.3, until=None, limit=25):
    end = time.time() + (limit if until else sec)
    while time.time() < end:
        app.update_idletasks(); app.update(); time.sleep(0.02)
        if until and until():
            return True
    return until is None

SHOTS = sys.argv[sys.argv.index("--shots") + 1] if "--shots" in sys.argv else None
if SHOTS:
    os.makedirs(SHOTS, exist_ok=True)

def shot(name):
    pump(0.4)
    if SHOTS:
        subprocess.run(["import", "-window", "root", os.path.join(SHOTS, name + ".png")], check=False)

def put(widget, text):
    widget.delete(0, "end"); widget.insert(0, text)

ctx = app.ctx
pump(0.5)
# ---- sign up with a bad password first, then a good one
app.view.show_signup(); pump(0.3)
v = app.view
put(v.name_entry, "Muslim Zain"); put(v.reg_user, "muslim")
put(v.reg_pass.entry, "weak"); put(v.reg_confirm.entry, "weak"); v._live_rule(); v._signup(); pump(1.5)
print("signup weak ->", repr(v.msg.cget("text")))
put(v.reg_pass.entry, "Secret123"); put(v.reg_confirm.entry, "Different9"); v._signup()
pump(1.5, until=lambda: "match" in v.msg.cget("text") or not v.submit.cget("state") == "disabled")
print("signup mismatch ->", repr(v.msg.cget("text")))
shot("02_signup_error")
put(v.reg_confirm.entry, "Secret123"); v._signup()
pump(until=lambda: isinstance(app.view, LoginView) and "created" in app.view.msg.cget("text"))
print("signup ok ->", repr(app.view.msg.cget("text")))
# ---- wrong login, then right login
v = app.view
v.pass_field.entry.insert(0, "WrongPass1"); v._login()
pump(until=lambda: "Incorrect" in v.msg.cget("text"))
print("login wrong ->", repr(v.msg.cget("text")))
v.pass_field.entry.insert(0, "Secret123"); v._login()
pump(until=lambda: isinstance(app.view, MainShell))
shell = app.view
print("logged in as", ctx.session.username, "token", ctx.session.token[:6] + "...")
pump(until=lambda: ctx.menu_state == "ready")
print("menu state:", ctx.menu_state, {k: len(v) for k, v in (ctx.menu or {}).items()})
shell.show("home"); shot("03_home")

# ---- menu pages
shell.show("breakfast"); pump(0.5)
pages = shell.pages
pages["breakfast"]._steppers[3].set(2); pages["breakfast"]._add(ctx.menu[1][2])      # Paneer Paratha x2
shot("04_breakfast")
shell.show("dinner"); pump(0.3)
pages["dinner"]._steppers[7].set(3); pages["dinner"]._add(ctx.menu[3][6])           # Moong Dal Khichdi x3
pump(0.3); shot("05_dinner")

# ---- customers: validation, add, edit
shell.show("customers"); pump(0.3)
cp = pages["customers"]
put(cp.name, "A"); cp._save(); print("customer invalid name ->", repr(cp.msg.cget("text")))
put(cp.name, "Ayesha Khan"); put(cp.phone, "abc"); cp._save(); print("customer bad phone ->", repr(cp.msg.cget("text")))
put(cp.phone, "0300-1234567"); put(cp.email, "ayesha@example.com"); cp.notes.insert("1.0", "Likes lassi"); cp._save()
put(cp.name, "Bilal Ahmed"); put(cp.phone, "0311-7654321"); cp._save()
pump(0.3); shot("06_customers")

# ---- orders: cart priced by the Assembly engine
shell.show("orders"); pump(0.3)
op = pages["orders"]
pump(until=lambda: ctx.cart.subtotal() is not None)
print("cart lines:", [(l.name, l.quantity, l.line_total) for l in ctx.cart.lines], "subtotal", ctx.cart.subtotal())
label_ayesha = [k for k in op._customers if k.startswith("Ayesha")][0]
op.customer_box.set(label_ayesha); op.type_tabs.set("Dine-in"); put(op.note_entry, "Table 4")
op.cat_tabs.set("Lunch"); op._render_menu(); pump(0.3)
op._steppers[1].set(10); op._add(ctx.menu[2][0])                                      # Roti x10 (two-digit qty)
pump(until=lambda: ctx.cart.subtotal() is not None)
print("cart after Roti x10:", [(l.name, l.quantity, l.line_total) for l in ctx.cart.lines], "subtotal", ctx.cart.subtotal())
shot("07_orders_new")
op._place(False)
pump(until=lambda: not ctx.cart.lines)
print("order placed; open orders:", len(ctx.db.list_orders("Open")))
# second order, place and bill
ctx.cart.add(ctx.menu[1][6], 2); ctx.cart.add(ctx.menu[1][7], 1)   # Lassi x2 + Chai x1
pump(until=lambda: ctx.cart.subtotal() is not None)
op.customer_box.set("Walk-in guest"); op.type_tabs.set("Takeaway")
op._place(True)
pump(until=lambda: shell.current == "billing")
pump(0.6)
bp = pages["billing"]
print("billing page shows order:", bp.order and bp.order["id"], "subtotal label", bp.sum_labels["sub"].cget("text"))
put(bp.discount, "10"); bp._update_totals(); bp.payment.set("Card")
print("preview total with 10% off:", bp.sum_labels["total"].cget("text"))
shot("08_billing")
bp._generate()
pump(until=lambda: bp.last_bill_id is not None)
pump(0.4); shot("09_receipt")
print("bill id", bp.last_bill_id)
print(bp.receipt_box.get("1.0", "end"))
# bill the first order too
bp._next_bill(); pump(0.3)
first = [o for o in ctx.db.list_orders("Open")][0]
bp.open_table.tree.selection_set(str(first["id"])); pump(0.3)
bp._generate(); pump(until=lambda: bp.receipt_view.winfo_ismapped())
pump(0.3)
# all orders list
shell.show("orders"); op.tabs.set("All orders"); op._switch("All orders"); pump(0.4); shot("10_orders_all")
# sales
shell.show("sales"); sp = pages["sales"]; sp.period.set("All time"); sp._load(); pump(0.5); shot("11_sales")
print("sales revenue:", sp.stats["revenue"][0].cget("text"), "bills:", sp.stats["bills"][0].cget("text"))
# home again with stats
shell.show("home"); pump(0.4); shot("12_home_after")
# logout / session
tok = ctx.session.token
app.logout(); pump(0.5)
print("after logout view:", type(app.view).__name__, "| session row:", ctx.db.get_session(tok)["end_reason"])
shot("13_after_logout")
app.destroy()
