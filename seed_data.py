"""Generate sample data: 50+ products, 500+ sales over ~5 months.  Run: python seed_data.py"""
import random
from datetime import date, datetime, timedelta
from werkzeug.security import generate_password_hash
import database

random.seed(42)
CATALOG = {
    "Fruits & Vegetables": [("Tomato 1kg", 40), ("Onion 1kg", 35), ("Potato 1kg", 30), ("Banana 1 dozen", 60),
                            ("Apple 1kg", 160), ("Carrot 500g", 28), ("Spinach Bunch", 20), ("Mango 1kg", 120)],
    "Dairy": [("Milk 1L", 56), ("Curd 500g", 40), ("Butter 100g", 58), ("Paneer 200g", 90),
              ("Cheese Slices", 120), ("Ghee 500ml", 340), ("Eggs Tray 12", 78)],
    "Bakery": [("White Bread", 40), ("Brown Bread", 50), ("Cream Rolls", 25), ("Burger Buns", 35), ("Rusk Pack", 45)],
    "Beverages": [("Mineral Water 1L", 20), ("Cola 750ml", 40), ("Orange Juice 1L", 110), ("Tea Powder 250g", 130),
                  ("Coffee 100g", 210), ("Energy Drink", 99), ("Coconut Water", 45)],
    "Snacks": [("Potato Chips", 20), ("Salted Peanuts", 35), ("Chocolate Bar", 50), ("Biscuits Pack", 30),
               ("Instant Noodles", 14), ("Namkeen 200g", 55), ("Cookies Box", 90)],
    "Staples": [("Basmati Rice 5kg", 520), ("Wheat Flour 5kg", 240), ("Toor Dal 1kg", 160), ("Sugar 1kg", 46),
                ("Salt 1kg", 22), ("Sunflower Oil 1L", 135), ("Moong Dal 1kg", 140), ("Turmeric 100g", 38)],
    "Household": [("Detergent Powder 1kg", 125), ("Dish Wash Liquid", 99), ("Floor Cleaner 500ml", 95),
                  ("Toilet Cleaner", 85), ("Garbage Bags", 60), ("Tissue Roll Pack", 70)],
    "Personal Care": [("Bathing Soap", 38), ("Shampoo 180ml", 150), ("Toothpaste 150g", 85),
                      ("Hand Wash 250ml", 89), ("Face Wash", 140), ("Hair Oil 200ml", 98)],
}
PERISHABLE = {"Fruits & Vegetables", "Dairy", "Bakery"}
SUPPLIERS = [("Fresh Farms Pvt Ltd", "9876500001"), ("DairyBest Distributors", "9876500002"),
             ("Metro Wholesale", "9876500003"), ("Sri Sai Traders", "9876500004"),
             ("CleanHome Supplies", "9876500005"), ("Daily Bakers", "9876500006")]
SUP_BY_CAT = {"Fruits & Vegetables": 1, "Dairy": 2, "Bakery": 6, "Beverages": 3, "Snacks": 3,
              "Staples": 4, "Household": 5, "Personal Care": 5}


def main(path=database.DEFAULT_DB, n_sales=650, days=150):
    conn = database.connect(path)
    database.init_schema(conn)
    for t in ("sale_items", "sales", "products", "suppliers", "users"):
        conn.execute(f"DELETE FROM {t}")
    conn.execute("DELETE FROM sqlite_sequence")
    today = date.today()

    users = [("admin", "admin123", "admin"), ("cashier1", "cashier123", "cashier"), ("cashier2", "cashier123", "cashier")]
    for u, p, r in users:
        conn.execute("INSERT INTO users (username,password_hash,role) VALUES (?,?,?)", (u, generate_password_hash(p), r))
    for i, (n, ph) in enumerate(SUPPLIERS, 1):
        conn.execute("INSERT INTO suppliers (name,phone,email) VALUES (?,?,?)", (n, ph, f"orders{i}@example.com"))

    products = []
    for cat, items in CATALOG.items():
        for name, price in items:
            exp = (today + timedelta(days=random.randint(3, 25) if cat in PERISHABLE
                                     else random.randint(60, 400))).isoformat()
            cur = conn.execute("INSERT INTO products (name,category,unit_price,stock_qty,reorder_level,expiry_date,supplier_id)"
                               " VALUES (?,?,?,?,?,?,?)",
                               (name, cat, price, random.randint(0, 120), random.randint(10, 25), exp, SUP_BY_CAT[cat]))
            products.append((cur.lastrowid, price))

    weights = [random.paretovariate(1.1) for _ in products]            # a few best sellers
    dormant = {p[0] for p in random.sample(products, 7)}              # slow movers: no recent sales
    for _ in range(n_sales):
        d = today - timedelta(days=random.randint(0, days))
        t = f"{random.randint(8, 21):02d}:{random.randint(0, 59):02d}:00"
        picks = {}
        for pid, price in random.choices(products, weights, k=random.randint(1, 6)):
            if pid in dormant and (today - d).days <= 30:
                continue
            picks[pid] = (random.randint(1, 5), price)
        if not picks:
            continue
        disc = random.choice([0, 0, 0, 0, 5, 10])
        total = round(sum(q * pr for q, pr in picks.values()) * (1 - disc / 100), 2)
        cur = conn.execute("INSERT INTO sales (sale_date,sale_time,user_id,discount_pct,total_amount) VALUES (?,?,?,?,?)",
                           (d.isoformat(), t, random.choice([1, 2, 3]), disc, total))
        conn.executemany("INSERT INTO sale_items (sale_id,product_id,quantity,price) VALUES (?,?,?,?)",
                         [(cur.lastrowid, pid, q, pr) for pid, (q, pr) in picks.items()])
    conn.commit()
    n_p = conn.execute("SELECT COUNT(*) FROM products").fetchone()[0]
    n_s = conn.execute("SELECT COUNT(*) FROM sales").fetchone()[0]
    print(f"Seeded {n_p} products, {n_s} sales. Logins: admin/admin123, cashier1/cashier123")
    conn.close()


if __name__ == "__main__":
    main()
