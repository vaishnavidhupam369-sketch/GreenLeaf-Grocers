"""Data-access and business logic: users, products, billing."""
import sqlite3
from datetime import datetime, date
from werkzeug.security import generate_password_hash
from utils import ValidationError

# ---------- users ----------
def get_user(db, user_id):
    return db.execute("SELECT * FROM users WHERE user_id=?", (user_id,)).fetchone()


def get_user_by_name(db, username):
    return db.execute("SELECT * FROM users WHERE username=?", (username,)).fetchone()


def create_user(db, username, password, role):
    if role not in ("admin", "cashier"):
        raise ValidationError("Role must be admin or cashier.")
    if not username or len(password) < 6:
        raise ValidationError("Username required and password needs 6+ characters.")
    try:
        cur = db.execute("INSERT INTO users (username, password_hash, role) VALUES (?,?,?)",
                         (username, generate_password_hash(password), role))
        db.commit()
        return cur.lastrowid
    except sqlite3.IntegrityError:
        raise ValidationError("That username already exists.")


# ---------- products ----------
def list_products(db, search="", category=""):
    sql = ("SELECT p.*, s.name AS supplier FROM products p "
           "LEFT JOIN suppliers s ON s.supplier_id = p.supplier_id WHERE 1=1")
    args = []
    if search:
        sql += " AND (p.name LIKE ? OR p.category LIKE ?)"
        args += [f"%{search}%"] * 2
    if category:
        sql += " AND p.category = ?"
        args.append(category)
    return db.execute(sql + " ORDER BY p.name", args).fetchall()


def categories(db):
    return [r[0] for r in db.execute("SELECT DISTINCT category FROM products ORDER BY 1")]


def list_suppliers(db):
    return db.execute("SELECT * FROM suppliers ORDER BY name").fetchall()


def get_product(db, pid):
    return db.execute("SELECT * FROM products WHERE product_id=?", (pid,)).fetchone()


def sellable_products(db):
    today = date.today().isoformat()
    return db.execute("SELECT * FROM products WHERE stock_qty > 0 AND "
                      "(expiry_date IS NULL OR expiry_date >= ?) ORDER BY name", (today,)).fetchall()


_COLS = ("name", "category", "unit_price", "stock_qty", "reorder_level", "expiry_date", "supplier_id")


def add_product(db, d):
    try:
        cur = db.execute(f"INSERT INTO products ({','.join(_COLS)}) VALUES ({','.join('?'*7)})",
                         [d[c] for c in _COLS])
        db.commit()
        return cur.lastrowid
    except sqlite3.IntegrityError as e:
        db.rollback()
        if "UNIQUE" in str(e):
            raise ValidationError("A product with this name already exists.")
        raise ValidationError("Invalid product data (check supplier and values).")


def update_product(db, pid, d):
    try:
        db.execute("UPDATE products SET " + ",".join(f"{c}=?" for c in _COLS) + " WHERE product_id=?",
                   [d[c] for c in _COLS] + [pid])
        db.commit()
    except sqlite3.IntegrityError as e:
        db.rollback()
        raise ValidationError("A product with this name already exists."
                              if "UNIQUE" in str(e) else "Invalid product data.")


def delete_product(db, pid):
    used = db.execute("SELECT COUNT(*) FROM sale_items WHERE product_id=?", (pid,)).fetchone()[0]
    if used:
        raise ValidationError("This product has sales history and cannot be deleted. "
                              "Set its stock to 0 instead.")
    db.execute("DELETE FROM products WHERE product_id=?", (pid,))
    db.commit()


def import_products(db, rows):
    added, errors = 0, []
    for r in rows:
        try:
            add_product(db, r)
            added += 1
        except ValidationError as e:
            errors.append(f"{r['name']}: {e}")
    return added, errors


# ---------- billing ----------
def create_sale(db, user_id, items, discount_pct=0, when=None):
    """Create a bill and deduct stock atomically. items = [(product_id, qty), ...].
    Raises ValidationError (nothing is saved) on any problem."""
    if not items:
        raise ValidationError("Add at least one item to the bill.")
    if not 0 <= discount_pct <= 100:
        raise ValidationError("Discount must be between 0 and 100%.")
    merged = {}
    for pid, qty in items:
        if qty < 1:
            raise ValidationError("Quantity must be at least 1.")
        merged[pid] = merged.get(pid, 0) + qty

    when = when or datetime.now()
    today = date.today().isoformat()
    lines, subtotal = [], 0.0
    for pid, qty in merged.items():
        p = get_product(db, pid)
        if p is None:
            raise ValidationError("Selected product does not exist.")
        if p["expiry_date"] and p["expiry_date"] < today:
            raise ValidationError(f"{p['name']} has expired and cannot be sold.")
        if qty > p["stock_qty"]:
            raise ValidationError(f"Only {p['stock_qty']} unit(s) of {p['name']} in stock.")
        lines.append((pid, qty, p["unit_price"]))
        subtotal += qty * p["unit_price"]
    total = round(subtotal * (1 - discount_pct / 100), 2)

    try:
        cur = db.execute(
            "INSERT INTO sales (sale_date, sale_time, user_id, discount_pct, total_amount) VALUES (?,?,?,?,?)",
            (when.strftime("%Y-%m-%d"), when.strftime("%H:%M:%S"), user_id, discount_pct, total))
        sale_id = cur.lastrowid
        for pid, qty, price in lines:
            upd = db.execute("UPDATE products SET stock_qty = stock_qty - ? WHERE product_id=? AND stock_qty >= ?",
                             (qty, pid, qty))
            if upd.rowcount != 1:
                raise ValidationError("Stock changed while billing. Please try again.")
            db.execute("INSERT INTO sale_items (sale_id, product_id, quantity, price) VALUES (?,?,?,?)",
                       (sale_id, pid, qty, price))
        db.commit()
        return sale_id
    except Exception:
        db.rollback()
        raise


def get_sale(db, sale_id):
    sale = db.execute("SELECT s.*, u.username FROM sales s JOIN users u ON u.user_id=s.user_id "
                      "WHERE sale_id=?", (sale_id,)).fetchone()
    if not sale:
        return None, []
    items = db.execute("SELECT si.*, p.name, si.quantity*si.price AS line_total FROM sale_items si "
                       "JOIN products p ON p.product_id=si.product_id WHERE sale_id=?", (sale_id,)).fetchall()
    return sale, items
