import csv
import io
import sqlite3
import unittest
from unittest.mock import patch
from urllib.parse import urlencode, urlsplit

import app as cashbook


class RekazTests(unittest.TestCase):
    def setUp(self):
        self.conn = sqlite3.connect(":memory:")
        self.conn.row_factory = sqlite3.Row
        self.connection_patch = patch.object(cashbook, "db_connect", return_value=self.conn)
        self.connection_patch.start()
        cashbook.init_db()
        self.conn.execute("INSERT INTO settings VALUES (1, 'unused', '2026-12-01')")
        self.csrf = "test-csrf"
        self.session = cashbook.sign_session({"authenticated": True})

    def tearDown(self):
        self.connection_patch.stop()
        self.conn.close()

    def request(self, target, data=None, authenticated=True):
        url = urlsplit(target)
        raw = urlencode(data or {}).encode("utf-8")
        cookies = f"cashbook_csrf={self.csrf}"
        if authenticated:
            cookies += f"; cashbook_session={self.session}"
        result = {}

        def start_response(status, headers):
            result["status"] = int(status.split()[0])
            result["headers"] = dict(headers)

        result["body"] = b"".join(cashbook.app({
            "PATH_INFO": url.path,
            "QUERY_STRING": url.query,
            "REQUEST_METHOD": "POST" if data is not None else "GET",
            "CONTENT_LENGTH": str(len(raw)),
            "wsgi.input": io.BytesIO(raw),
            "HTTP_COOKIE": cookies,
        }, start_response)).decode("utf-8-sig")
        return result

    def add(self, prefix, kind, amount, description, day="2026-12-01"):
        result = self.request(f"{prefix}/transactions/add", {
            "csrf_token": self.csrf, "txn_date": day,
            "description": description, "txn_type": kind, "amount": amount,
        })
        self.assertEqual(result["status"], 303)
        self.assertEqual(result["headers"]["Location"].split("?")[0], prefix or "/")

    def seed_ledgers(self):
        self.add("", "deposit", "1000", "BANK_ONLY")
        self.add("/cash", "receipt", "300", "CASH_ONLY")
        self.add("/rekaz", "deposit", "100", "REKAZ_OPENING", "2026-11-30")
        self.add("/rekaz", "deposit", "50", "REKAZ_DEPOSIT")
        self.add("/rekaz", "withdrawal", "20", "REKAZ_WITHDRAWAL", "2026-12-02")

    def test_navigation_and_independent_ledgers(self):
        self.seed_ledgers()
        for target, included, excluded in [
            ("/", "BANK_ONLY", ["CASH_ONLY", "REKAZ_OPENING"]),
            ("/rekaz", "REKAZ_OPENING", ["CASH_ONLY", "BANK_ONLY"]),
            ("/cash", "CASH_ONLY", ["BANK_ONLY", "REKAZ_OPENING"]),
        ]:
            with self.subTest(target=target):
                result = self.request(target)
                self.assertEqual(result["status"], 200)
                self.assertIn(included, result["body"])
                for description in excluded:
                    self.assertNotIn(description, result["body"])
        body = self.request("/rekaz")["body"]
        self.assertLess(body.index('href="/">البنك'), body.index('href="/rekaz">بنك ركائز'))
        self.assertLess(body.index('href="/rekaz">بنك ركائز'), body.index('href="/cash">الصندوق'))
        self.assertIn('<title>بنك ركائز', body)
        self.assertIn('action="/rekaz/transactions/add"', body)
        self.assertIn('href="/rekaz/transactions/1/edit"', body)
        self.assertIn('action="/rekaz/transactions/1/delete"', body)
        self.assertIn('href="/reports?account=rekaz"', body)
        self.assertIn('130.00 <small>ر.س', body)

    def test_edit_and_delete_stay_in_selected_bank(self):
        self.seed_ledgers()
        for prefix, account in [("/rekaz", "rekaz"), ("", "bank")]:
            with self.subTest(account=account):
                target = f"{prefix}/transactions/1/edit"
                edit_page = self.request(target)
                self.assertEqual(edit_page["status"], 200)
                self.assertIn(f'href="{prefix or "/"}">إلغاء', edit_page["body"])
                result = self.request(target, {
                    "csrf_token": self.csrf, "txn_date": "2026-11-29",
                    "description": "EDITED", "txn_type": "withdrawal", "amount": "10",
                })
                self.assertEqual(result["status"], 303)
                self.assertEqual(result["headers"]["Location"].split("?")[0], prefix or "/")
                self.assertEqual(cashbook.list_transactions(account=account)[0]["withdrawal_cents"], 1000)
                if account == "rekaz":
                    self.assertEqual(cashbook.opening_balance(), 100000)
                    self.assertEqual(cashbook.opening_balance(account="rekaz"), 2000)
                    balances = cashbook.rows_with_balances(cashbook.list_transactions(account="rekaz"))
                    self.assertEqual([balance for _, balance in balances], [-1000, 4000, 2000])
                deleted = self.request(f"{prefix}/transactions/1/delete", {"csrf_token": self.csrf})
                self.assertEqual(deleted["status"], 303)
                self.assertEqual(deleted["headers"]["Location"].split("?")[0], prefix or "/")
        self.assertEqual(cashbook.opening_balance(), 0)
        self.assertEqual(cashbook.opening_balance(account="rekaz"), 3000)
        self.assertEqual(cashbook.opening_cash_balance(), 30000)

    def test_daily_range_print_and_csv_reports(self):
        self.seed_ledgers()
        for mode, dates, opening in [
            ("daily", {"date": "2026-12-02"}, "150.00"),
            ("range", {"from_date": "2026-12-01", "to_date": "2026-12-02"}, "100.00"),
        ]:
            with self.subTest(mode=mode):
                query = urlencode({"account": "rekaz", "mode": mode, **dates})
                result = self.request("/reports?" + query)
                self.assertEqual(result["status"], 200)
                body = result["body"]
                self.assertIn('<option value="rekaz" selected>تقارير بنك ركائز</option>', body)
                self.assertEqual(body.count('name="account" value="rekaz"'), 2)
                self.assertIn(f'<span>الرصيد الافتتاحي</span><strong>{opening}</strong>', body)
                self.assertIn('<span>الرصيد الختامي</span><strong>130.00</strong>', body)
                self.assertIn('class="print-only"><h1>', body)
                self.assertIn(' — بنك ركائز</h1>', body)
                self.assertIn('/reports.csv?' + query, body)
                self.assertNotIn("BANK_ONLY", body)
                self.assertNotIn("CASH_ONLY", body)
                exported = self.request("/reports.csv?" + query)
                self.assertEqual(exported["status"], 200)
                self.assertIn('report-rekaz-', exported["headers"]["Content-Disposition"])
                rows = list(csv.reader(io.StringIO(exported["body"])))
                self.assertIn("بنك ركائز", rows[0][0])
                self.assertEqual(rows[1], ["الرصيد الافتتاحي", opening])
                self.assertEqual(rows[-1], ["الرصيد الختامي", "130.00"])
                self.assertIn("REKAZ_WITHDRAWAL", exported["body"])
                self.assertNotIn("REKAZ_OPENING", exported["body"])
                self.assertNotIn("BANK_ONLY", exported["body"])
                self.assertNotIn("CASH_ONLY", exported["body"])
        for account, description, closing in [("bank", "BANK_ONLY", "1,000.00"), ("cash", "CASH_ONLY", "300.00")]:
            query = urlencode({"account": account, "mode": "daily", "date": "2026-12-01"})
            for path in ["/reports", "/reports.csv"]:
                result = self.request(path + "?" + query)
                self.assertEqual(result["status"], 200)
                self.assertIn(description, result["body"])
                self.assertIn(closing, result["body"])
                self.assertNotIn("REKAZ_DEPOSIT", result["body"])

    def test_existing_database_keeps_bank_and_cash_data(self):
        self.add("", "deposit", "1000", "EXISTING_BANK")
        self.add("/cash", "receipt", "300", "EXISTING_CASH")
        self.conn.execute("DROP TABLE rekaz_transactions")
        cashbook.init_db()
        cashbook.init_db()
        self.assertEqual(cashbook.opening_balance(), 100000)
        self.assertEqual(cashbook.opening_cash_balance(), 30000)
        self.assertEqual(cashbook.list_transactions(account="rekaz"), [])
        self.assertTrue(cashbook.is_configured())

    def test_authentication_csrf_and_invalid_input(self):
        self.seed_ledgers()
        for target in ["/rekaz", "/rekaz/transactions/1/edit", "/reports?account=rekaz", "/reports.csv?account=rekaz"]:
            result = self.request(target, authenticated=False)
            self.assertEqual(result["headers"]["Location"], "/login")
        for target in ["/rekaz/transactions/add", "/rekaz/transactions/1/edit", "/rekaz/transactions/1/delete"]:
            self.assertEqual(self.request(target, {})["status"], 400)
        invalid = self.request("/rekaz/transactions/add", {
            "csrf_token": self.csrf, "txn_date": "2026-12-02",
            "description": "invalid", "txn_type": "deposit", "amount": "-1",
        })
        self.assertTrue(invalid["headers"]["Location"].startswith("/rekaz?"))
        self.assertEqual(cashbook.opening_balance(account="rekaz"), 13000)
        self.assertEqual(self.request("/rekaz/transactions/999/edit")["status"], 404)
        self.assertEqual(self.request("/reports.csv?account=rekaz&mode=range&from_date=2026-12-02&to_date=2026-12-01")["status"], 400)


if __name__ == "__main__":
    unittest.main()
