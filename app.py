"""دفتر إيداع وسحب سحابي بسيط — يعتمد على مكتبات Python القياسية فقط."""

from __future__ import annotations

import base64
import csv
import hashlib
import hmac
import html
import io
import json
import os
import secrets
import sqlite3
from datetime import date, datetime
from http import HTTPStatus
from http.cookies import SimpleCookie
from pathlib import Path
from typing import Callable, Iterable
from urllib.parse import parse_qs, quote, urlencode
from wsgiref.simple_server import make_server

APP_NAME = "دفتر الإيداع والسحب"
BASE_DIR = Path(__file__).resolve().parent
DATABASE_PATH = Path(os.getenv("DATABASE_PATH", BASE_DIR / "data" / "cashbook.db"))
SECRET_KEY = os.getenv("SECRET_KEY", "development-secret-change-this").encode("utf-8")
COOKIE_SECURE = os.getenv("COOKIE_SECURE", "0") == "1"
MAX_BODY = 1024 * 1024
BANK_TABLES = {"bank": "transactions", "rekaz": "rekaz_transactions"}
ACCOUNT_TITLES = {"bank": "البنك", "rekaz": "بنك ركائز", "cash": "الصندوق"}

CSS = r"""
:root{--bg:#f4f7fa;--card:#fff;--text:#1b2836;--muted:#687786;--primary:#17324d;--border:#dfe6ec;--green:#13795b;--red:#b42318;--shadow:0 10px 30px rgba(23,50,77,.08)}
*{box-sizing:border-box}body{margin:0;font-family:Tahoma,Arial,sans-serif;background:var(--bg);color:var(--text);line-height:1.6}.container{width:min(1180px,calc(100% - 28px));margin-inline:auto}.topbar{background:var(--primary);color:#fff;box-shadow:var(--shadow)}.nav-row{min-height:66px;display:flex;align-items:center;justify-content:space-between;gap:20px}.brand{color:#fff;font-weight:800;text-decoration:none;font-size:1.15rem}nav{display:flex;align-items:center;gap:18px;flex-wrap:wrap}nav a,.link-button{color:#e8eef4;text-decoration:none;background:none;border:0;font:inherit;cursor:pointer;padding:0}.inline-form{display:inline;margin:0}main.container{padding-block:30px}.hero{background:linear-gradient(135deg,#17324d,#244e74);color:#fff;border-radius:20px;padding:28px;display:grid;grid-template-columns:1.2fr 1fr;gap:22px;align-items:center;margin-bottom:22px;box-shadow:var(--shadow)}.eyebrow{color:#cedae5;font-size:.95rem}.balance{font-size:clamp(2.2rem,7vw,4rem);margin:6px 0 0;line-height:1.15}.balance small{font-size:1rem;font-weight:400}.summary-grid{display:grid;gap:12px;grid-template-columns:repeat(2,1fr)}.summary-card{background:rgba(255,255,255,.10);border:1px solid rgba(255,255,255,.16);border-radius:14px;padding:16px}.summary-card span{display:block;color:#dce6ee;font-size:.86rem}.summary-card strong{display:block;margin-top:5px;font-size:1.35rem}.card,.auth-card{background:var(--card);border:1px solid var(--border);border-radius:18px;padding:24px;box-shadow:var(--shadow);margin-bottom:22px}.auth-card{max-width:460px;margin:8vh auto 0}.narrow{max-width:650px;margin-inline:auto}h1,h2,h3{margin-top:0}.muted{color:var(--muted)}.form-grid{display:grid;gap:16px}.single{grid-template-columns:1fr}.transaction-form{grid-template-columns:1fr 2fr 1fr 1fr auto;align-items:end}label{display:grid;gap:7px;font-weight:700;font-size:.92rem}input,select{width:100%;border:1px solid #cfd9e2;border-radius:10px;padding:11px 12px;background:#fff;color:var(--text);font:inherit}input:focus,select:focus{outline:3px solid rgba(23,50,77,.12);border-color:var(--primary)}button,.primary,.secondary{border-radius:10px;padding:10px 16px;font:inherit;font-weight:800;cursor:pointer;text-decoration:none;display:inline-flex;justify-content:center;align-items:center;border:1px solid transparent}.primary{background:var(--primary);color:#fff}.secondary{background:#fff;color:var(--primary);border-color:#bdcad6}.section-head{display:flex;justify-content:space-between;align-items:center;gap:14px;margin-bottom:14px}.section-head h2{margin:0}.table-wrap{overflow-x:auto;border:1px solid var(--border);border-radius:12px}table{width:100%;border-collapse:collapse;min-width:720px}th,td{text-align:right;padding:12px 14px;border-bottom:1px solid var(--border)}th{background:#f1f5f8;color:#3c5062;white-space:nowrap}tbody tr:last-child td{border-bottom:0}.money{direction:ltr;text-align:right;font-variant-numeric:tabular-nums}.positive{color:var(--green)}.negative{color:var(--red)}.actions{display:flex;align-items:center;gap:12px;white-space:nowrap}.actions a{color:var(--primary)}.actions form{margin:0}.danger-link{background:none;border:0;padding:0;color:var(--red);font-weight:700}.empty{text-align:center;color:var(--muted);padding:30px}.flash{border-radius:10px;padding:11px 14px;margin-bottom:16px;border:1px solid transparent}.flash.success{background:#eaf7f1;color:var(--green);border-color:#bfe6d4}.flash.error{background:#fff0ee;color:var(--red);border-color:#f1c1bb}.button-row{display:flex;gap:10px;flex-wrap:wrap}.report-filters{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:18px}.filter-box{border:1px solid var(--border);border-radius:14px;padding:18px;display:grid;gap:12px;align-content:start}.report-summary{display:grid;grid-template-columns:repeat(5,minmax(0,1fr));gap:10px;margin-bottom:16px}.report-summary div{border:1px solid var(--border);background:#f8fafc;border-radius:12px;padding:13px}.report-summary span{display:block;color:var(--muted);font-size:.82rem}.report-summary strong{display:block;margin-top:4px;font-variant-numeric:tabular-nums}.footer{color:var(--muted);text-align:center;padding-bottom:25px;font-size:.85rem}.print-only{display:none}@media(max-width:880px){.hero{grid-template-columns:1fr}.transaction-form{grid-template-columns:1fr 1fr}.transaction-form .wide{grid-column:1/-1}.report-summary{grid-template-columns:repeat(2,1fr)}}@media(max-width:620px){.nav-row{align-items:flex-start;padding-block:14px;flex-direction:column}nav{gap:12px}.summary-grid,.transaction-form,.report-filters{grid-template-columns:1fr}.section-head{align-items:flex-start;flex-direction:column}.card{padding:16px}}@media print{body{background:#fff;color:#000;font-size:12px}.no-print,.topbar,.footer{display:none!important}.print-only{display:block}main.container{width:100%;padding:0}.card{box-shadow:none;border:0;padding:0}.report-summary{grid-template-columns:repeat(5,1fr)}.table-wrap{overflow:visible;border-color:#777}table{min-width:0}th,td{border-color:#aaa;padding:7px}}
"""


def db_connect() -> sqlite3.Connection:
    DATABASE_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DATABASE_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db() -> None:
    with db_connect() as conn:
        conn.executescript(
            """
            PRAGMA journal_mode=WAL;
            CREATE TABLE IF NOT EXISTS settings (
                id INTEGER PRIMARY KEY CHECK (id = 1),
                password_hash TEXT NOT NULL,
                created_at TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS transactions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                txn_date TEXT NOT NULL,
                description TEXT NOT NULL,
                deposit_cents INTEGER NOT NULL DEFAULT 0,
                withdrawal_cents INTEGER NOT NULL DEFAULT 0,
                created_at TEXT NOT NULL,
                CHECK (deposit_cents >= 0),
                CHECK (withdrawal_cents >= 0),
                CHECK ((deposit_cents > 0 AND withdrawal_cents = 0) OR (withdrawal_cents > 0 AND deposit_cents = 0))
            );
            CREATE INDEX IF NOT EXISTS idx_transactions_date ON transactions(txn_date);
            CREATE TABLE IF NOT EXISTS rekaz_transactions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                txn_date TEXT NOT NULL,
                description TEXT NOT NULL,
                deposit_cents INTEGER NOT NULL DEFAULT 0,
                withdrawal_cents INTEGER NOT NULL DEFAULT 0,
                created_at TEXT NOT NULL,
                CHECK (deposit_cents >= 0),
                CHECK (withdrawal_cents >= 0),
                CHECK ((deposit_cents > 0 AND withdrawal_cents = 0) OR (withdrawal_cents > 0 AND deposit_cents = 0))
            );
            CREATE INDEX IF NOT EXISTS idx_rekaz_transactions_date ON rekaz_transactions(txn_date);
            CREATE TABLE IF NOT EXISTS cash_transactions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                txn_date TEXT NOT NULL,
                description TEXT NOT NULL,
                receipt_cents INTEGER NOT NULL DEFAULT 0,
                payment_cents INTEGER NOT NULL DEFAULT 0,
                created_at TEXT NOT NULL,
                CHECK (receipt_cents >= 0),
                CHECK (payment_cents >= 0),
                CHECK ((receipt_cents > 0 AND payment_cents = 0) OR (payment_cents > 0 AND receipt_cents = 0))
            );
            CREATE INDEX IF NOT EXISTS idx_cash_transactions_date ON cash_transactions(txn_date);
            """
        )


def password_hash(password: str) -> str:
    salt = secrets.token_bytes(16)
    derived = hashlib.scrypt(password.encode("utf-8"), salt=salt, n=2**14, r=8, p=1)
    return f"{base64.urlsafe_b64encode(salt).decode()}${base64.urlsafe_b64encode(derived).decode()}"


def verify_password(stored: str, password: str) -> bool:
    try:
        salt_b64, hash_b64 = stored.split("$", 1)
        salt = base64.urlsafe_b64decode(salt_b64.encode())
        expected = base64.urlsafe_b64decode(hash_b64.encode())
        actual = hashlib.scrypt(password.encode("utf-8"), salt=salt, n=2**14, r=8, p=1)
        return hmac.compare_digest(actual, expected)
    except Exception:
        return False


def b64(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def unb64(data: str) -> bytes:
    return base64.urlsafe_b64decode(data + "=" * (-len(data) % 4))


def sign_session(payload: dict) -> str:
    raw = json.dumps(payload, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
    encoded = b64(raw)
    sig = b64(hmac.new(SECRET_KEY, encoded.encode("ascii"), hashlib.sha256).digest())
    return f"{encoded}.{sig}"


def read_session(value: str | None) -> dict:
    if not value or "." not in value:
        return {}
    encoded, sig = value.rsplit(".", 1)
    expected = b64(hmac.new(SECRET_KEY, encoded.encode("ascii"), hashlib.sha256).digest())
    if not hmac.compare_digest(sig, expected):
        return {}
    try:
        return json.loads(unb64(encoded).decode("utf-8"))
    except Exception:
        return {}


def parse_cookies(environ) -> dict[str, str]:
    cookie = SimpleCookie()
    cookie.load(environ.get("HTTP_COOKIE", ""))
    return {key: morsel.value for key, morsel in cookie.items()}


def cookie_header(name: str, value: str, max_age: int | None = None) -> str:
    parts = [f"{name}={value}", "Path=/", "HttpOnly" if name == "cashbook_session" else "", "SameSite=Lax"]
    if COOKIE_SECURE:
        parts.append("Secure")
    if max_age is not None:
        parts.append(f"Max-Age={max_age}")
    return "; ".join(part for part in parts if part)


def parse_form(environ) -> dict[str, str]:
    try:
        length = int(environ.get("CONTENT_LENGTH") or 0)
    except ValueError:
        length = 0
    if length > MAX_BODY:
        raise ValueError("حجم الطلب كبير جدًا.")
    raw = environ["wsgi.input"].read(length).decode("utf-8") if length else ""
    parsed = parse_qs(raw, keep_blank_values=True)
    return {key: values[-1] for key, values in parsed.items()}


def query_params(environ) -> dict[str, str]:
    parsed = parse_qs(environ.get("QUERY_STRING", ""), keep_blank_values=True)
    return {key: values[-1] for key, values in parsed.items()}


def response(start_response, body: str | bytes, status=200, headers=None, content_type="text/html; charset=utf-8"):
    if isinstance(body, str):
        body = body.encode("utf-8")
    header_list = [("Content-Type", content_type), ("Content-Length", str(len(body))), ("X-Content-Type-Options", "nosniff"), ("X-Frame-Options", "DENY"), ("Referrer-Policy", "same-origin")]
    header_list.extend(headers or [])
    start_response(f"{status} {HTTPStatus(status).phrase}", header_list)
    return [body]


def redirect(start_response, location: str, cookies: list[str] | None = None):
    headers = [("Location", location)]
    for item in cookies or []:
        headers.append(("Set-Cookie", item))
    return response(start_response, b"", 303, headers)


def esc(value) -> str:
    return html.escape(str(value), quote=True)


def money(cents: int) -> str:
    return f"{cents / 100:,.2f}"


def today_iso() -> str:
    return date.today().isoformat()


def parse_date(value: str, label="التاريخ") -> str:
    try:
        return datetime.strptime(value, "%Y-%m-%d").date().isoformat()
    except (TypeError, ValueError):
        raise ValueError(f"{label} غير صحيح.")


def parse_amount_to_cents(value: str) -> int:
    try:
        clean = value.strip().replace(",", "")
        amount = round(float(clean) * 100)
    except Exception:
        raise ValueError("أدخل مبلغًا صحيحًا.")
    if amount <= 0:
        raise ValueError("يجب أن يكون المبلغ أكبر من صفر.")
    if amount > 99_999_999_999_999:
        raise ValueError("المبلغ أكبر من الحد المسموح.")
    return amount


def is_configured() -> bool:
    with db_connect() as conn:
        return conn.execute("SELECT 1 FROM settings WHERE id=1").fetchone() is not None


def current_flash(params: dict[str, str]) -> str:
    msg = params.get("msg")
    kind = params.get("kind", "success")
    if not msg:
        return ""
    return f'<div class="flash {"error" if kind == "error" else "success"}">{esc(msg)}</div>'


def page(title: str, content: str, authenticated: bool, csrf: str, params=None) -> str:
    nav = ""
    if authenticated:
        nav = f"""
        <nav>
          <a href="/">البنك</a><a href="/rekaz">بنك ركائز</a><a href="/cash">الصندوق</a><a href="/reports">التقارير</a><a href="/settings/password">الإعدادات</a>
          <form action="/logout" method="post" class="inline-form"><input type="hidden" name="csrf_token" value="{esc(csrf)}"><button class="link-button">خروج</button></form>
        </nav>"""
    flash = current_flash(params or {})
    return f"""<!doctype html><html lang="ar" dir="rtl"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta name="theme-color" content="#17324d"><title>{esc(title)} — {APP_NAME}</title><link rel="stylesheet" href="/static/style.css"></head><body>
<header class="topbar no-print"><div class="container nav-row"><a href="/" class="brand">{APP_NAME}</a>{nav}</div></header>
<main class="container">{flash}{content}</main><footer class="container footer no-print">جميع البيانات محفوظة في قاعدة بيانات التطبيق.</footer></body></html>"""


def csrf_ok(form: dict[str, str], cookies: dict[str, str]) -> bool:
    return bool(form.get("csrf_token") and cookies.get("cashbook_csrf") and hmac.compare_digest(form["csrf_token"], cookies["cashbook_csrf"]))


def require_auth(session_data: dict, start_response):
    if not is_configured():
        return redirect(start_response, "/setup")
    if not session_data.get("authenticated"):
        return redirect(start_response, "/login")
    return None


def list_transactions(start: str | None = None, end: str | None = None, account: str = "bank"):
    sql = f"SELECT * FROM {BANK_TABLES[account]}"
    values: list[str] = []
    where = []
    if start:
        where.append("txn_date >= ?")
        values.append(start)
    if end:
        where.append("txn_date <= ?")
        values.append(end)
    if where:
        sql += " WHERE " + " AND ".join(where)
    sql += " ORDER BY txn_date, id"
    with db_connect() as conn:
        return conn.execute(sql, values).fetchall()


def list_cash_transactions(start: str | None = None, end: str | None = None):
    sql = "SELECT * FROM cash_transactions"
    values: list[str] = []
    where = []
    if start:
        where.append("txn_date >= ?")
        values.append(start)
    if end:
        where.append("txn_date <= ?")
        values.append(end)
    if where:
        sql += " WHERE " + " AND ".join(where)
    sql += " ORDER BY txn_date, id"
    with db_connect() as conn:
        return conn.execute(sql, values).fetchall()


def opening_cash_balance(before: str | None = None) -> int:
    sql = "SELECT COALESCE(SUM(receipt_cents),0)-COALESCE(SUM(payment_cents),0) FROM cash_transactions"
    values = []
    if before:
        sql += " WHERE txn_date < ?"
        values.append(before)
    with db_connect() as conn:
        return int(conn.execute(sql, values).fetchone()[0])


def cash_rows_with_balances(rows, opening=0):
    balance = opening
    result = []
    for row in rows:
        balance += row["receipt_cents"] - row["payment_cents"]
        result.append((row, balance))
    return result


def cash_rows_html(rows_with_balance, actions=True) -> str:
    output = []
    for row, balance in rows_with_balance:
        receipt = money(row["receipt_cents"]) if row["receipt_cents"] else "—"
        payment = money(row["payment_cents"]) if row["payment_cents"] else "—"
        action = ""
        if actions:
            action = f'''<td class="actions no-print"><a href="/cash/transactions/{row['id']}/edit">تعديل</a><form action="/cash/transactions/{row['id']}/delete" method="post" onsubmit="return confirm('هل تريد حذف حركة الصندوق؟')"><input type="hidden" name="csrf_token" value="CSRF_PLACEHOLDER"><button class="danger-link">حذف</button></form></td>'''
        output.append(f"<tr><td>{esc(row['txn_date'].replace('-', '/'))}</td><td>{esc(row['description'])}</td><td class='money positive'>{receipt}</td><td class='money negative'>{payment}</td><td class='money'><strong>{money(balance)}</strong></td>{action}</tr>")
    colspan = 6 if actions else 5
    return "".join(output) or f'<tr><td class="empty" colspan="{colspan}">لا توجد حركات صندوق حتى الآن.</td></tr>'


def opening_balance(before: str | None = None, account: str = "bank") -> int:
    sql = f"SELECT COALESCE(SUM(deposit_cents),0)-COALESCE(SUM(withdrawal_cents),0) FROM {BANK_TABLES[account]}"
    values = []
    if before:
        sql += " WHERE txn_date < ?"
        values.append(before)
    with db_connect() as conn:
        return int(conn.execute(sql, values).fetchone()[0])


def rows_with_balances(rows, opening=0):
    balance = opening
    result = []
    for row in rows:
        balance += row["deposit_cents"] - row["withdrawal_cents"]
        result.append((row, balance))
    return result


def operation_rows_html(rows_with_balance, actions=True, prefix="") -> str:
    output = []
    for row, balance in rows_with_balance:
        dep = money(row["deposit_cents"]) if row["deposit_cents"] else "—"
        wd = money(row["withdrawal_cents"]) if row["withdrawal_cents"] else "—"
        action = ""
        if actions:
            action = f'''<td class="actions no-print"><a href="{prefix}/transactions/{row['id']}/edit">تعديل</a><form action="{prefix}/transactions/{row['id']}/delete" method="post" onsubmit="return confirm('هل تريد حذف العملية؟')"><input type="hidden" name="csrf_token" value="CSRF_PLACEHOLDER"><button class="danger-link">حذف</button></form></td>'''
        output.append(f"<tr><td>{esc(row['txn_date'].replace('-', '/'))}</td><td>{esc(row['description'])}</td><td class='money positive'>{dep}</td><td class='money negative'>{wd}</td><td class='money'><strong>{money(balance)}</strong></td>{action}</tr>")
    colspan = 6 if actions else 5
    return "".join(output) or f'<tr><td colspan="{colspan}" class="empty">لا توجد عمليات.</td></tr>'


def app(environ, start_response):
    init_db()
    path = environ.get("PATH_INFO", "/")
    method = environ.get("REQUEST_METHOD", "GET").upper()
    cookies = parse_cookies(environ)
    session_data = read_session(cookies.get("cashbook_session"))
    params = query_params(environ)
    csrf = cookies.get("cashbook_csrf") or secrets.token_urlsafe(24)
    set_csrf = not cookies.get("cashbook_csrf")

    def html_response(content, status=200, extra_headers=None):
        headers = list(extra_headers or [])
        if set_csrf:
            headers.append(("Set-Cookie", cookie_header("cashbook_csrf", csrf, 60 * 60 * 24 * 365)))
        return response(start_response, content, status, headers)

    if path == "/static/style.css" and method == "GET":
        return response(start_response, CSS, 200, content_type="text/css; charset=utf-8")
    if path == "/health" and method == "GET":
        return response(start_response, '{"status":"ok"}', 200, content_type="application/json; charset=utf-8")

    if path == "/setup":
        if is_configured():
            return redirect(start_response, "/login")
        if method == "POST":
            form = parse_form(environ)
            if not csrf_ok(form, cookies):
                return html_response("رمز الحماية غير صالح.", 400)
            password, confirm = form.get("password", ""), form.get("confirm_password", "")
            if len(password) < 6:
                return redirect(start_response, "/setup?" + urlencode({"msg": "كلمة المرور يجب ألا تقل عن 6 أحرف.", "kind": "error"}))
            if password != confirm:
                return redirect(start_response, "/setup?" + urlencode({"msg": "تأكيد كلمة المرور غير مطابق.", "kind": "error"}))
            with db_connect() as conn:
                conn.execute("INSERT INTO settings(id,password_hash,created_at) VALUES(1,?,?)", (password_hash(password), datetime.utcnow().isoformat()))
            sess = cookie_header("cashbook_session", sign_session({"authenticated": True}), 60 * 60 * 24 * 30)
            return redirect(start_response, "/?" + urlencode({"msg": "تم إعداد التطبيق بنجاح."}), [sess])
        body = f'''<section class="auth-card"><h1>إعداد التطبيق لأول مرة</h1><p class="muted">أنشئ كلمة مرور خاصة بك.</p><form method="post" class="form-grid single"><input type="hidden" name="csrf_token" value="{esc(csrf)}"><label>كلمة المرور<input type="password" name="password" minlength="6" required autofocus></label><label>تأكيد كلمة المرور<input type="password" name="confirm_password" minlength="6" required></label><button class="primary">إنشاء وبدء الاستخدام</button></form></section>'''
        return html_response(page("إعداد التطبيق", body, False, csrf, params))

    if path == "/login":
        if not is_configured():
            return redirect(start_response, "/setup")
        if session_data.get("authenticated"):
            return redirect(start_response, "/")
        if method == "POST":
            form = parse_form(environ)
            if not csrf_ok(form, cookies):
                return html_response("رمز الحماية غير صالح.", 400)
            with db_connect() as conn:
                stored = conn.execute("SELECT password_hash FROM settings WHERE id=1").fetchone()[0]
            if verify_password(stored, form.get("password", "")):
                sess = cookie_header("cashbook_session", sign_session({"authenticated": True}), 60 * 60 * 24 * 30)
                return redirect(start_response, "/", [sess])
            return redirect(start_response, "/login?" + urlencode({"msg": "كلمة المرور غير صحيحة.", "kind": "error"}))
        body = f'''<section class="auth-card"><h1>تسجيل الدخول</h1><form method="post" class="form-grid single"><input type="hidden" name="csrf_token" value="{esc(csrf)}"><label>كلمة المرور<input type="password" name="password" required autofocus></label><button class="primary">دخول</button></form></section>'''
        return html_response(page("تسجيل الدخول", body, False, csrf, params))

    if path == "/logout" and method == "POST":
        form = parse_form(environ)
        if not csrf_ok(form, cookies):
            return html_response("رمز الحماية غير صالح.", 400)
        return redirect(start_response, "/login", [cookie_header("cashbook_session", "", 0)])

    auth_redirect = require_auth(session_data, start_response)
    if auth_redirect:
        return auth_redirect


    if path == "/cash" and method == "GET":
        txns = list_cash_transactions()
        total_receipts = sum(r["receipt_cents"] for r in txns)
        total_payments = sum(r["payment_cents"] for r in txns)
        balance = total_receipts - total_payments
        rows = cash_rows_with_balances(txns)
        rows.reverse()
        table_rows = cash_rows_html(rows).replace("CSRF_PLACEHOLDER", esc(csrf))
        body = f'''
<section class="hero"><div><span class="eyebrow">الرصيد الحالي للصندوق</span><h1 class="balance">{money(balance)} <small>ر.س</small></h1></div><div class="summary-grid"><div class="summary-card"><span>إجمالي المقبوضات</span><strong>{money(total_receipts)}</strong></div><div class="summary-card"><span>إجمالي المدفوعات</span><strong>{money(total_payments)}</strong></div></div></section>
<section class="card no-print"><h2>إضافة حركة صندوق</h2><form action="/cash/transactions/add" method="post" class="form-grid transaction-form"><input type="hidden" name="csrf_token" value="{esc(csrf)}"><label>التاريخ<input type="date" name="txn_date" value="{today_iso()}" required></label><label class="wide">البيان<input type="text" name="description" maxlength="250" placeholder="مثال: قبض مبيعات نقدية" required></label><label>نوع الحركة<select name="txn_type"><option value="receipt">قبض</option><option value="payment">صرف</option></select></label><label>المبلغ<input type="number" name="amount" min="0.01" step="0.01" required></label><button class="primary">حفظ الحركة</button></form></section>
<section class="card"><div class="section-head"><h2>حركات الصندوق</h2><a class="secondary no-print" href="/reports?account=cash">تقارير الصندوق</a></div><div class="table-wrap"><table><thead><tr><th>التاريخ</th><th>البيان</th><th>قبض</th><th>صرف</th><th>الرصيد</th><th class="no-print">إجراء</th></tr></thead><tbody>{table_rows}</tbody></table></div></section>'''
        return html_response(page("الصندوق", body, True, csrf, params))

    if path == "/cash/transactions/add" and method == "POST":
        form = parse_form(environ)
        if not csrf_ok(form, cookies):
            return html_response("رمز الحماية غير صالح.", 400)
        try:
            txn_date = parse_date(form.get("txn_date", ""))
            description = form.get("description", "").strip()
            if not description:
                raise ValueError("البيان مطلوب.")
            if len(description) > 250:
                raise ValueError("البيان طويل جدًا.")
            txn_type = form.get("txn_type")
            if txn_type not in {"receipt", "payment"}:
                raise ValueError("نوع حركة الصندوق غير صحيح.")
            cents = parse_amount_to_cents(form.get("amount", ""))
            receipt, payment = (cents, 0) if txn_type == "receipt" else (0, cents)
            with db_connect() as conn:
                conn.execute("INSERT INTO cash_transactions(txn_date,description,receipt_cents,payment_cents,created_at) VALUES(?,?,?,?,?)", (txn_date, description, receipt, payment, datetime.utcnow().isoformat()))
            return redirect(start_response, "/cash?" + urlencode({"msg": "تمت إضافة حركة الصندوق."}))
        except ValueError as exc:
            return redirect(start_response, "/cash?" + urlencode({"msg": str(exc), "kind": "error"}))

    if path.startswith("/cash/transactions/"):
        parts = path.strip("/").split("/")
        if len(parts) == 4 and parts[0] == "cash" and parts[1] == "transactions" and parts[2].isdigit():
            txn_id = int(parts[2])
            action = parts[3]
            with db_connect() as conn:
                txn = conn.execute("SELECT * FROM cash_transactions WHERE id=?", (txn_id,)).fetchone()
            if not txn:
                return html_response(page("غير موجود", "<section class='card'><h1>حركة الصندوق غير موجودة.</h1></section>", True, csrf), 404)
            if action == "delete" and method == "POST":
                form = parse_form(environ)
                if not csrf_ok(form, cookies):
                    return html_response("رمز الحماية غير صالح.", 400)
                with db_connect() as conn:
                    conn.execute("DELETE FROM cash_transactions WHERE id=?", (txn_id,))
                return redirect(start_response, "/cash?" + urlencode({"msg": "تم حذف حركة الصندوق."}))
            if action == "edit":
                if method == "POST":
                    form = parse_form(environ)
                    if not csrf_ok(form, cookies):
                        return html_response("رمز الحماية غير صالح.", 400)
                    try:
                        txn_date = parse_date(form.get("txn_date", ""))
                        description = form.get("description", "").strip()
                        if not description:
                            raise ValueError("البيان مطلوب.")
                        txn_type = form.get("txn_type")
                        if txn_type not in {"receipt", "payment"}:
                            raise ValueError("نوع حركة الصندوق غير صحيح.")
                        cents = parse_amount_to_cents(form.get("amount", ""))
                        receipt, payment = (cents, 0) if txn_type == "receipt" else (0, cents)
                        with db_connect() as conn:
                            conn.execute("UPDATE cash_transactions SET txn_date=?,description=?,receipt_cents=?,payment_cents=? WHERE id=?", (txn_date, description, receipt, payment, txn_id))
                        return redirect(start_response, "/cash?" + urlencode({"msg": "تم تحديث حركة الصندوق."}))
                    except ValueError as exc:
                        return redirect(start_response, f"/cash/transactions/{txn_id}/edit?" + urlencode({"msg": str(exc), "kind": "error"}))
                amount = txn["receipt_cents"] or txn["payment_cents"]
                receipt_selected = "selected" if txn["receipt_cents"] else ""
                payment_selected = "selected" if txn["payment_cents"] else ""
                body = f'''<section class="card narrow"><h1>تعديل حركة الصندوق</h1><form method="post" class="form-grid single"><input type="hidden" name="csrf_token" value="{esc(csrf)}"><label>التاريخ<input type="date" name="txn_date" value="{esc(txn['txn_date'])}" required></label><label>البيان<input type="text" name="description" value="{esc(txn['description'])}" maxlength="250" required></label><label>نوع الحركة<select name="txn_type"><option value="receipt" {receipt_selected}>قبض</option><option value="payment" {payment_selected}>صرف</option></select></label><label>المبلغ<input type="number" name="amount" min="0.01" step="0.01" value="{amount/100:.2f}" required></label><div class="button-row"><button class="primary">حفظ التعديل</button><a class="secondary" href="/cash">إلغاء</a></div></form></section>'''
                return html_response(page("تعديل حركة الصندوق", body, True, csrf, params))

    bank_account = "rekaz" if path == "/rekaz" or path.startswith("/rekaz/") else "bank"
    bank_prefix = "/rekaz" if bank_account == "rekaz" else ""
    bank_home = bank_prefix or "/"
    bank_path = path[len(bank_prefix):] or "/"
    bank_table = BANK_TABLES[bank_account]
    bank_title = ACCOUNT_TITLES[bank_account]

    if bank_path == "/" and method == "GET":
        txns = list_transactions(account=bank_account)
        total_dep = sum(r["deposit_cents"] for r in txns)
        total_wd = sum(r["withdrawal_cents"] for r in txns)
        balance = total_dep - total_wd
        rows = rows_with_balances(txns)
        rows.reverse()
        table_rows = operation_rows_html(rows, prefix=bank_prefix).replace("CSRF_PLACEHOLDER", esc(csrf))
        body = f'''
<section class="hero"><div><span class="eyebrow">الرصيد الحالي{" — " + bank_title if bank_account == "rekaz" else ""}</span><h1 class="balance">{money(balance)} <small>ر.س</small></h1></div><div class="summary-grid"><div class="summary-card"><span>إجمالي الإيداعات</span><strong>{money(total_dep)}</strong></div><div class="summary-card"><span>إجمالي المسحوبات</span><strong>{money(total_wd)}</strong></div></div></section>
<section class="card no-print"><h2>إضافة عملية</h2><form action="{bank_prefix}/transactions/add" method="post" class="form-grid transaction-form"><input type="hidden" name="csrf_token" value="{esc(csrf)}"><label>التاريخ<input type="date" name="txn_date" value="{today_iso()}" required></label><label class="wide">البيان<input type="text" name="description" maxlength="250" placeholder="مثال: مبيعات اليوم" required></label><label>النوع<select name="txn_type"><option value="deposit">إيداع</option><option value="withdrawal">سحب</option></select></label><label>المبلغ<input type="number" name="amount" min="0.01" step="0.01" required></label><button class="primary">حفظ العملية</button></form></section>
<section class="card"><div class="section-head"><h2>سجل العمليات</h2><a class="secondary no-print" href="/reports?account={bank_account}">عرض التقارير</a></div><div class="table-wrap"><table><thead><tr><th>التاريخ</th><th>البيان</th><th>إيداع</th><th>سحب</th><th>الرصيد</th><th class="no-print">إجراء</th></tr></thead><tbody>{table_rows}</tbody></table></div></section>'''
        return html_response(page(bank_title, body, True, csrf, params))

    if bank_path == "/transactions/add" and method == "POST":
        form = parse_form(environ)
        if not csrf_ok(form, cookies):
            return html_response("رمز الحماية غير صالح.", 400)
        try:
            txn_date = parse_date(form.get("txn_date", ""))
            description = form.get("description", "").strip()
            if not description:
                raise ValueError("البيان مطلوب.")
            if len(description) > 250:
                raise ValueError("البيان طويل جدًا.")
            txn_type = form.get("txn_type")
            if txn_type not in {"deposit", "withdrawal"}:
                raise ValueError("نوع العملية غير صحيح.")
            cents = parse_amount_to_cents(form.get("amount", ""))
            dep, wd = (cents, 0) if txn_type == "deposit" else (0, cents)
            with db_connect() as conn:
                conn.execute(f"INSERT INTO {bank_table}(txn_date,description,deposit_cents,withdrawal_cents,created_at) VALUES(?,?,?,?,?)", (txn_date, description, dep, wd, datetime.utcnow().isoformat()))
            return redirect(start_response, bank_home + "?" + urlencode({"msg": "تمت إضافة العملية."}))
        except ValueError as exc:
            return redirect(start_response, bank_home + "?" + urlencode({"msg": str(exc), "kind": "error"}))

    if bank_path.startswith("/transactions/"):
        parts = bank_path.strip("/").split("/")
        if len(parts) == 3 and parts[0] == "transactions" and parts[1].isdigit():
            txn_id = int(parts[1])
            action = parts[2]
            with db_connect() as conn:
                txn = conn.execute(f"SELECT * FROM {bank_table} WHERE id=?", (txn_id,)).fetchone()
            if not txn:
                return html_response(page("غير موجود", "<section class='card'><h1>العملية غير موجودة.</h1></section>", True, csrf), 404)
            if action == "delete" and method == "POST":
                form = parse_form(environ)
                if not csrf_ok(form, cookies):
                    return html_response("رمز الحماية غير صالح.", 400)
                with db_connect() as conn:
                    conn.execute(f"DELETE FROM {bank_table} WHERE id=?", (txn_id,))
                return redirect(start_response, bank_home + "?" + urlencode({"msg": "تم حذف العملية."}))
            if action == "edit":
                if method == "POST":
                    form = parse_form(environ)
                    if not csrf_ok(form, cookies):
                        return html_response("رمز الحماية غير صالح.", 400)
                    try:
                        txn_date = parse_date(form.get("txn_date", ""))
                        description = form.get("description", "").strip()
                        if not description:
                            raise ValueError("البيان مطلوب.")
                        txn_type = form.get("txn_type")
                        if txn_type not in {"deposit", "withdrawal"}:
                            raise ValueError("نوع العملية غير صحيح.")
                        cents = parse_amount_to_cents(form.get("amount", ""))
                        dep, wd = (cents, 0) if txn_type == "deposit" else (0, cents)
                        with db_connect() as conn:
                            conn.execute(f"UPDATE {bank_table} SET txn_date=?,description=?,deposit_cents=?,withdrawal_cents=? WHERE id=?", (txn_date, description, dep, wd, txn_id))
                        return redirect(start_response, bank_home + "?" + urlencode({"msg": "تم تحديث العملية."}))
                    except ValueError as exc:
                        return redirect(start_response, f"{bank_prefix}/transactions/{txn_id}/edit?" + urlencode({"msg": str(exc), "kind": "error"}))
                amount = txn["deposit_cents"] or txn["withdrawal_cents"]
                dep_selected = "selected" if txn["deposit_cents"] else ""
                wd_selected = "selected" if txn["withdrawal_cents"] else ""
                edit_title = "تعديل العملية" + (f" — {bank_title}" if bank_account == "rekaz" else "")
                body = f'''<section class="card narrow"><h1>{edit_title}</h1><form method="post" class="form-grid single"><input type="hidden" name="csrf_token" value="{esc(csrf)}"><label>التاريخ<input type="date" name="txn_date" value="{esc(txn['txn_date'])}" required></label><label>البيان<input type="text" name="description" value="{esc(txn['description'])}" maxlength="250" required></label><label>النوع<select name="txn_type"><option value="deposit" {dep_selected}>إيداع</option><option value="withdrawal" {wd_selected}>سحب</option></select></label><label>المبلغ<input type="number" name="amount" min="0.01" step="0.01" value="{amount/100:.2f}" required></label><div class="button-row"><button class="primary">حفظ التعديل</button><a class="secondary" href="{bank_home}">إلغاء</a></div></form></section>'''
                return html_response(page(edit_title, body, True, csrf, params))

    if path == "/reports" and method == "GET":
        data_html = ""
        account = params.get("account", "bank")
        if account not in ACCOUNT_TITLES:
            account = "bank"
        if params.get("mode"):
            try:
                is_cash = account == "cash"
                mode = params.get("mode", "daily")
                if mode == "range":
                    start = parse_date(params.get("from_date", ""), "تاريخ البداية")
                    end = parse_date(params.get("to_date", ""), "تاريخ النهاية")
                    if start > end:
                        raise ValueError("تاريخ البداية يجب أن يسبق تاريخ النهاية.")
                    title = f"تقرير من {start.replace('-', '/')} إلى {end.replace('-', '/')}"
                else:
                    start = end = parse_date(params.get("date", today_iso()))
                    title = f"التقرير اليومي ليوم {start.replace('-', '/')}"
                    mode = "daily"
                txns = list_cash_transactions(start, end) if is_cash else list_transactions(start, end, account=account)
                opening = opening_cash_balance(start) if is_cash else opening_balance(start, account=account)
                rows = cash_rows_with_balances(txns, opening) if is_cash else rows_with_balances(txns, opening)
                dep = sum(r["receipt_cents"] for r in txns) if is_cash else sum(r["deposit_cents"] for r in txns)
                wd = sum(r["payment_cents"] for r in txns) if is_cash else sum(r["withdrawal_cents"] for r in txns)
                closing = opening + dep - wd
                query = urlencode({"account": account, "mode": mode, "date": start} if mode == "daily" else {"account": account, "mode": mode, "from_date": start, "to_date": end})
                report_rows = cash_rows_html(rows, actions=False) if is_cash else operation_rows_html(rows, actions=False)
                account_title = ACCOUNT_TITLES[account]
                data_html = f'''<section class="card"><div class="section-head no-print"><div><h2>{esc(title)} — {account_title}</h2><p class="muted">للحفظ PDF اختر “طباعة / PDF”.</p></div><div class="button-row"><button class="secondary" onclick="window.print()">طباعة / PDF</button><a class="secondary" href="/reports.csv?{query}">تنزيل CSV</a></div></div><div class="print-only"><h1>{esc(title)} — {account_title}</h1></div><div class="report-summary"><div><span>الرصيد الافتتاحي</span><strong>{money(opening)}</strong></div><div><span>{"المقبوضات" if is_cash else "الإيداعات"}</span><strong>{money(dep)}</strong></div><div><span>{"المدفوعات" if is_cash else "المسحوبات"}</span><strong>{money(wd)}</strong></div><div><span>صافي الحركة</span><strong>{money(dep-wd)}</strong></div><div><span>الرصيد الختامي</span><strong>{money(closing)}</strong></div></div><div class="table-wrap"><table><thead><tr><th>التاريخ</th><th>البيان</th><th>{"قبض" if is_cash else "إيداع"}</th><th>{"صرف" if is_cash else "سحب"}</th><th>الرصيد</th></tr></thead><tbody>{report_rows}</tbody></table></div></section>'''
            except ValueError as exc:
                data_html = f'<div class="flash error">{esc(exc)}</div>'
        daily_date = esc(params.get("date", today_iso()))
        from_date = esc(params.get("from_date", today_iso()))
        to_date = esc(params.get("to_date", today_iso()))
        account_options = "".join(
            f'<option value="{key}" {"selected" if account == key else ""}>تقارير {label}</option>'
            for key, label in ACCOUNT_TITLES.items()
        )
        body = f'''<section class="card no-print"><h1>التقارير</h1><div class="filter-box" style="margin-bottom:18px"><label>القسم<select onchange="window.location.href='/reports?account='+this.value">{account_options}</select></label></div><div class="report-filters"><form method="get" class="filter-box"><input type="hidden" name="account" value="{account}"><input type="hidden" name="mode" value="daily"><h3>تقرير يومي</h3><label>اختر اليوم<input type="date" name="date" value="{daily_date}" required></label><button class="primary">عرض التقرير</button></form><form method="get" class="filter-box"><input type="hidden" name="account" value="{account}"><input type="hidden" name="mode" value="range"><h3>من تاريخ إلى تاريخ</h3><label>من<input type="date" name="from_date" value="{from_date}" required></label><label>إلى<input type="date" name="to_date" value="{to_date}" required></label><button class="primary">عرض التقرير</button></form></div></section>{data_html}'''
        return html_response(page("التقارير", body, True, csrf, params))

    if path == "/reports.csv" and method == "GET":
        try:
            mode = params.get("mode", "daily")
            if mode == "range":
                start = parse_date(params.get("from_date", ""), "تاريخ البداية")
                end = parse_date(params.get("to_date", ""), "تاريخ النهاية")
                if start > end:
                    raise ValueError("تاريخ البداية يجب أن يسبق تاريخ النهاية.")
                title = f"تقرير من {start} إلى {end}"
            else:
                start = end = parse_date(params.get("date", today_iso()))
                title = f"التقرير اليومي {start}"
            account = params.get("account", "bank")
            if account not in ACCOUNT_TITLES:
                account = "bank"
            is_cash = account == "cash"
            txns = list_cash_transactions(start, end) if is_cash else list_transactions(start, end, account=account)
            opening = opening_cash_balance(start) if is_cash else opening_balance(start, account=account)
            rows = cash_rows_with_balances(txns, opening) if is_cash else rows_with_balances(txns, opening)
            dep = sum(r["receipt_cents"] for r in txns) if is_cash else sum(r["deposit_cents"] for r in txns)
            wd = sum(r["payment_cents"] for r in txns) if is_cash else sum(r["withdrawal_cents"] for r in txns)
            stream = io.StringIO()
            writer = csv.writer(stream)
            writer.writerow([f"{title} — {ACCOUNT_TITLES[account]}"]); writer.writerow(["الرصيد الافتتاحي", money(opening)]); writer.writerow([])
            writer.writerow(["التاريخ", "البيان", "قبض" if is_cash else "إيداع", "صرف" if is_cash else "سحب", "الرصيد"])
            for row, bal in rows:
                first = row["receipt_cents"] if is_cash else row["deposit_cents"]
                second = row["payment_cents"] if is_cash else row["withdrawal_cents"]
                writer.writerow([row["txn_date"], row["description"], money(first) if first else "", money(second) if second else "", money(bal)])
            writer.writerow([]); writer.writerow(["إجمالي الإيداعات", money(dep)]); writer.writerow(["إجمالي المسحوبات", money(wd)]); writer.writerow(["صافي الحركة", money(dep-wd)]); writer.writerow(["الرصيد الختامي", money(opening+dep-wd)])
            data = ("\ufeff" + stream.getvalue()).encode("utf-8")
            filename = f"report-{account}-{start}-{end}.csv"
            return response(start_response, data, 200, [("Content-Disposition", f'attachment; filename="{filename}"')], "text/csv; charset=utf-8")
        except ValueError as exc:
            return html_response(page("خطأ", f"<section class='card'><h1>{esc(exc)}</h1></section>", True, csrf), 400)

    if path == "/settings/password":
        if method == "POST":
            form = parse_form(environ)
            if not csrf_ok(form, cookies):
                return html_response("رمز الحماية غير صالح.", 400)
            with db_connect() as conn:
                stored = conn.execute("SELECT password_hash FROM settings WHERE id=1").fetchone()[0]
            current, new, confirm = form.get("current_password", ""), form.get("new_password", ""), form.get("confirm_password", "")
            if not verify_password(stored, current):
                msg = "كلمة المرور الحالية غير صحيحة."
            elif len(new) < 6:
                msg = "كلمة المرور الجديدة يجب ألا تقل عن 6 أحرف."
            elif new != confirm:
                msg = "تأكيد كلمة المرور الجديدة غير مطابق."
            else:
                with db_connect() as conn:
                    conn.execute("UPDATE settings SET password_hash=? WHERE id=1", (password_hash(new),))
                return redirect(start_response, "/?" + urlencode({"msg": "تم تغيير كلمة المرور."}))
            return redirect(start_response, "/settings/password?" + urlencode({"msg": msg, "kind": "error"}))
        body = f'''<section class="card narrow"><h1>تغيير كلمة المرور</h1><form method="post" class="form-grid single"><input type="hidden" name="csrf_token" value="{esc(csrf)}"><label>كلمة المرور الحالية<input type="password" name="current_password" required></label><label>كلمة المرور الجديدة<input type="password" name="new_password" minlength="6" required></label><label>تأكيد كلمة المرور الجديدة<input type="password" name="confirm_password" minlength="6" required></label><button class="primary">حفظ كلمة المرور</button></form></section>'''
        return html_response(page("تغيير كلمة المرور", body, True, csrf, params))

    return html_response(page("غير موجود", "<section class='card'><h1>الصفحة غير موجودة.</h1></section>", bool(session_data.get("authenticated")), csrf), 404)


if __name__ == "__main__":
    init_db()
    host = os.getenv("HOST", "0.0.0.0")
    port = int(os.getenv("PORT", "5000"))
    print(f"{APP_NAME}: http://{host}:{port}")
    with make_server(host, port, app) as server:
        server.serve_forever()
