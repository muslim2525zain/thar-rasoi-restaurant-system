"""Backend tests. They run the REAL THAR.EXE through DOSBox.

Run:  python -m unittest tests.test_backend -v
(On a machine without a display set THAR_HEADLESS=1 so DOSBox uses a dummy video driver.)
"""
import os
import tempfile
import time
import unittest
from pathlib import Path

from app.asm_bridge import AsmEngine, AsmError, MenuItem, OrderLine
from app.auth import AuthError, AuthService, hash_password, verify_password
from app.config import ASM_EXE, load_settings
from app.database import Database, DatabaseError
from app.services import Cart, RestaurantService, discount_amount


def make_engine() -> AsmEngine:
    return AsmEngine(ASM_EXE, load_settings().get("dosbox_path", ""))


class AsmTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.engine = make_engine()
        ok, msg = cls.engine.status()
        if not ok:
            raise unittest.SkipTest(msg)

    def test_menu_comes_from_assembly(self):
        menu = self.engine.load_menu(force=True)
        self.assertEqual([len(menu[c]) for c in (1, 2, 3)], [9, 9, 9])
        self.assertEqual((menu[1][0].name, menu[1][0].price), ("Aloo Paratha", 60))
        self.assertEqual((menu[1][2].name, menu[1][2].price), ("Paneer Paratha", 80))
        self.assertEqual((menu[2][2].name, menu[2][2].price), ("Bajra Roti", 40))
        self.assertEqual((menu[3][5].name, menu[3][5].price), ("Paaper", 20))
        self.assertEqual((menu[3][6].name, menu[3][6].price), ("Moong Dal Khichdi", 60))

    def test_totals_single_and_two_digit(self):
        self.assertEqual(self.engine.price_lines([OrderLine(1, 1, 5)]), [300])
        self.assertEqual(self.engine.price_lines([OrderLine(1, 3, 25)]), [2000])
        self.assertEqual(self.engine.price_lines([OrderLine(1, 3, 99)]), [7920])
        self.assertEqual(self.engine.price_lines([OrderLine(1, 3, 10)]), [800])

    def test_many_lines_one_run(self):
        lines = [OrderLine(1, 7, 2), OrderLine(2, 9, 99), OrderLine(3, 7, 1), OrderLine(3, 6, 12),
                 OrderLine(2, 1, 1)]
        self.assertEqual(self.engine.price_lines(lines), [100, 2970, 60, 240, 20])

    def test_every_menu_item_matches_its_price(self):
        menu = self.engine.load_menu()
        lines = [OrderLine(c, i.number, 3) for c in (1, 2, 3) for i in menu[c]]
        totals = self.engine.price_lines(lines)
        self.assertEqual(totals, [i.price * 3 for c in (1, 2, 3) for i in menu[c]])

    def test_rejects_bad_input_before_running(self):
        for bad in (OrderLine(0, 1, 1), OrderLine(4, 1, 1), OrderLine(1, 0, 1), OrderLine(1, 10, 1),
                    OrderLine(1, 1, 0), OrderLine(1, 1, 100)):
            with self.assertRaises(AsmError):
                self.engine.price_lines([bad])

    def test_missing_exe_is_reported(self):
        eng = AsmEngine(Path("/nonexistent/THAR.EXE"))
        self.assertFalse(eng.status()[0])
        with self.assertRaises(AsmError):
            eng.price_lines([OrderLine(1, 1, 1)])


class AuthTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.db = Database(Path(self.tmp.name) / "t.db")
        self.auth = AuthService(self.db)

    def tearDown(self):
        self.tmp.cleanup()

    def test_hash_and_verify(self):
        h, s, n = hash_password("Secret123")
        self.assertTrue(verify_password("Secret123", h, s, n))
        self.assertFalse(verify_password("secret123", h, s, n))
        self.assertNotEqual(hash_password("Secret123")[0], h)   # random salt

    def test_register_validation(self):
        for args in (("ab", "Zain Ali", "Secret123", "Secret123"), ("zain", "Z", "Secret123", "Secret123"),
                     ("zain", "Zain Ali", "short1", "short1"), ("zain", "Zain Ali", "onlyletters", "onlyletters"),
                     ("zain", "Zain Ali", "Secret123", "Different1"), ("bad name", "Zain Ali", "Secret123", "Secret123")):
            with self.assertRaises(AuthError):
                self.auth.register(*args)

    def test_register_login_logout_and_duplicate(self):
        self.auth.register("zain", "Muslim Zain", "Secret123", "Secret123")
        with self.assertRaises(AuthError):
            self.auth.register("ZAIN", "Other Person", "Secret123", "Secret123")
        session = self.auth.login("Zain", "Secret123")
        self.assertEqual(session.display_name, "Muslim")
        self.assertIsNone(self.db.get_session(session.token)["ended_at"])
        self.auth.logout(session)
        self.assertEqual(self.db.get_session(session.token)["end_reason"], "logout")
        stored = self.db.get_user("zain")
        self.assertNotIn("Secret123", stored["password_hash"])
        self.assertEqual(len(stored["salt"]), 32)

    def test_wrong_password_and_lockout(self):
        self.auth.register("zain", "Muslim Zain", "Secret123", "Secret123")
        for _ in range(4):
            with self.assertRaisesRegex(AuthError, "Incorrect"):
                self.auth.login("zain", "wrong")
        with self.assertRaisesRegex(AuthError, "Locked|Too many"):
            self.auth.login("zain", "wrong")
        with self.assertRaisesRegex(AuthError, "Too many"):
            self.auth.login("zain", "Secret123")          # correct password, still locked
        with self.assertRaisesRegex(AuthError, "Incorrect"):
            self.auth.login("nobody", "whatever1")

    def test_idle_expiry(self):
        self.auth.register("zain", "Muslim Zain", "Secret123", "Secret123")
        s = self.auth.login("zain", "Secret123")
        self.assertFalse(s.is_expired(60))
        s.last_activity -= 120
        self.assertTrue(s.is_expired(60))


class FlowTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.engine = make_engine()
        ok, msg = cls.engine.status()
        if not ok:
            raise unittest.SkipTest(msg)

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.path = Path(self.tmp.name) / "t.db"
        self.db = Database(self.path)
        self.auth = AuthService(self.db)
        self.auth.register("zain", "Muslim Zain", "Secret123", "Secret123")
        self.session = self.auth.login("zain", "Secret123")
        self.svc = RestaurantService(self.db, self.engine)
        self.menu = self.engine.load_menu()

    def tearDown(self):
        self.tmp.cleanup()

    def test_customer_crud(self):
        cid = self.db.add_customer("Ayesha Khan", "0300-1234567", "a@x.com", "Likes lassi")
        self.db.add_customer("Bilal", "0311-0000000")
        self.assertEqual(len(self.db.list_customers()), 2)
        self.assertEqual(self.db.list_customers("ayesha")[0]["phone"], "0300-1234567")
        self.db.update_customer(cid, "Ayesha K.", "0300-1", "", "")
        self.assertEqual(self.db.list_customers("K.")[0]["name"], "Ayesha K.")
        self.db.delete_customer(cid)
        self.assertEqual(len(self.db.list_customers()), 1)

    def test_cart_merge_and_cap(self):
        cart = Cart()
        item = self.menu[1][0]
        cart.add(item, 2)
        cart.add(item, 3)
        self.assertEqual((len(cart.lines), cart.lines[0].quantity), (1, 5))
        cart.add(item, 99)
        self.assertEqual(cart.lines[0].quantity, 99)
        cart.set_quantity(0, 0)
        self.assertEqual(cart.lines, [])

    def test_order_bill_sales_and_persistence(self):
        cid = self.db.add_customer("Ayesha Khan", "0300")
        cart = Cart()
        cart.add(self.menu[1][2], 2)    # Paneer Paratha 80 x2 = 160
        cart.add(self.menu[3][6], 3)    # Moong Dal Khichdi 60 x3 = 180
        order_id, total = self.svc.place_order(self.session.user_id, cid, "Dine-in", "Table 4", cart.lines)
        self.assertEqual(total, 340)
        order = self.db.get_order(order_id)
        self.assertEqual((order["status"], order["customer_name"], order["item_count"]), ("Open", "Ayesha Khan", 5))
        self.assertEqual([i["line_total"] for i in order["items"]], [160, 180])

        bill_id = self.svc.generate_bill(order_id, self.session.user_id, 10, "Cash")
        bill = self.db.get_bill(bill_id)
        self.assertEqual((bill["subtotal"], bill["discount_amount"], bill["total"]), (340, 34, 306))
        self.assertEqual(self.db.get_order(order_id)["status"], "Billed")
        with self.assertRaises(DatabaseError):
            self.svc.generate_bill(order_id, self.session.user_id, 0, "Cash")     # already billed
        with self.assertRaises(DatabaseError):
            self.db.cancel_order(order_id)

        report = self.db.sales_report("today")
        self.assertEqual((report["totals"]["bills"], report["totals"]["revenue"], report["totals"]["items_sold"]),
                         (1, 306, 5))
        self.assertEqual({r["category"]: r["amount"] for r in report["by_category"]}, {1: 160, 3: 180})
        self.assertEqual(self.db.list_customers("Ayesha")[0]["spent"], 306)

        text = self.svc.receipt_text(bill_id)
        for needle in ("THAR RASOI", "Paneer Paratha", "Moong Dal Khichdi", "340/-", "-34/-", "306/-", "Cash", "Table 4"):
            self.assertIn(needle, text)

        # data must survive closing and reopening
        db2 = Database(self.path)
        self.assertEqual(db2.sales_report("all")["totals"]["revenue"], 306)
        self.assertIsNotNone(db2.get_user("zain"))
        self.assertEqual(db2.count_users(), 1)

    def test_cancel_open_order(self):
        cart = Cart()
        cart.add(self.menu[2][0], 1)
        oid, _ = self.svc.place_order(self.session.user_id, None, "Takeaway", "", cart.lines)
        self.db.cancel_order(oid)
        self.assertEqual(self.db.get_order(oid)["status"], "Cancelled")
        self.assertEqual(self.db.get_order(oid)["customer_name"], "Walk-in")
        self.assertEqual(self.db.list_orders("Open"), [])

    def test_discount_rounding(self):
        self.assertEqual(discount_amount(340, 10), 34)
        self.assertEqual(discount_amount(155, 10), 16)   # 15.5 rounds up
        self.assertEqual(discount_amount(100, 0), 0)
        self.assertEqual(discount_amount(100, 100), 100)


if __name__ == "__main__":
    unittest.main()
