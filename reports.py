"""Analytics with pandas + matplotlib charts."""
import base64
import io
from datetime import date, timedelta
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd


def _lines(db, start, end):
    return pd.read_sql_query(
        "SELECT s.sale_id, s.sale_date, p.product_id, p.name, p.category, si.quantity, si.price, "
        "si.quantity*si.price AS line_total FROM sale_items si "
        "JOIN sales s ON s.sale_id=si.sale_id JOIN products p ON p.product_id=si.product_id "
        "WHERE s.sale_date BETWEEN ? AND ?", db, params=(start, end))


def _headers(db, start, end):
    return pd.read_sql_query("SELECT sale_id, sale_date, total_amount FROM sales "
                             "WHERE sale_date BETWEEN ? AND ?", db, params=(start, end))


def _summary(db, start, end, key):
    h, l = _headers(db, start, end), _lines(db, start, end)
    if h.empty:
        return pd.DataFrame(columns=[key, "revenue", "bills", "quantity"])
    h[key] = h["sale_date"].str[:key_len(key)]
    l[key] = l["sale_date"].str[:key_len(key)]
    a = h.groupby(key).agg(revenue=("total_amount", "sum"), bills=("sale_id", "count"))
    q = l.groupby(key)["quantity"].sum()
    out = a.join(q).reset_index()
    out["revenue"] = out["revenue"].round(2)
    return out


def key_len(key):
    return 10 if key == "sale_date" else 7


def daily_revenue(db, start, end):
    return _summary(db, start, end, "sale_date")


def monthly_revenue(db, start, end):
    return _summary(db, start, end, "month")


def top_products(db, start, end, n=10, by="revenue"):
    l = _lines(db, start, end)
    if l.empty:
        return pd.DataFrame(columns=["name", "category", "quantity", "revenue"])
    g = l.groupby(["name", "category"]).agg(quantity=("quantity", "sum"), revenue=("line_total", "sum")).reset_index()
    g["revenue"] = g["revenue"].round(2)
    return g.sort_values(by, ascending=False).head(n).reset_index(drop=True)


def category_share(db, start, end, by="revenue"):
    l = _lines(db, start, end)
    if l.empty:
        return pd.DataFrame(columns=["category", "quantity", "revenue", "share_pct"])
    g = l.groupby("category").agg(quantity=("quantity", "sum"), revenue=("line_total", "sum")).reset_index()
    g["revenue"] = g["revenue"].round(2)
    g["share_pct"] = (g[by] / g[by].sum() * 100).round(1)
    return g.sort_values(by, ascending=False).reset_index(drop=True)


def slow_moving(db, days=30, threshold=2, today=None):
    """Products with <= threshold units sold in the last `days` days (and still in stock)."""
    today = today or date.today()
    since = (today - timedelta(days=days)).isoformat()
    df = pd.read_sql_query(
        "SELECT p.product_id, p.name, p.category, p.stock_qty, "
        "COALESCE(SUM(CASE WHEN s.sale_date >= ? THEN si.quantity END),0) AS units_sold "
        "FROM products p LEFT JOIN sale_items si ON si.product_id=p.product_id "
        "LEFT JOIN sales s ON s.sale_id=si.sale_id GROUP BY p.product_id", db, params=(since,))
    return df[(df.units_sold <= threshold) & (df.stock_qty > 0)].sort_values("stock_qty", ascending=False).reset_index(drop=True)


def low_stock(db):
    return pd.read_sql_query(
        "SELECT p.name, p.category, p.stock_qty, p.reorder_level, COALESCE(s.name,'-') AS supplier, "
        "COALESCE(s.phone,'-') AS supplier_phone FROM products p LEFT JOIN suppliers s ON s.supplier_id=p.supplier_id "
        "WHERE p.stock_qty <= p.reorder_level ORDER BY p.stock_qty", db)


def expiring(db, days=15, today=None):
    today = today or date.today()
    df = pd.read_sql_query("SELECT name, category, stock_qty, expiry_date FROM products "
                           "WHERE expiry_date IS NOT NULL AND expiry_date <= ? AND stock_qty > 0 "
                           "ORDER BY expiry_date", db, params=((today + timedelta(days=days)).isoformat(),))
    df["days_left"] = (pd.to_datetime(df["expiry_date"]) - pd.Timestamp(today)).dt.days
    return df


def kpis(db, start, end):
    h, l = _headers(db, start, end), _lines(db, start, end)
    revenue = round(float(h["total_amount"].sum()), 2)
    bills = len(h)
    units = int(l["quantity"].sum()) if not l.empty else 0
    stock = db.execute("SELECT COALESCE(SUM(stock_qty),0) FROM products").fetchone()[0]
    cats = category_share(db, start, end)
    return {
        "total_revenue": revenue,
        "bills": bills,
        "avg_bill": round(revenue / bills, 2) if bills else 0,
        "units_sold": units,
        "stock_turnover": round(units / stock, 2) if stock else 0,  # units sold / units on hand
        "low_stock_count": len(low_stock(db)),
        "top_category": cats.iloc[0]["category"] if len(cats) else "-",
        "top_category_share": float(cats.iloc[0]["share_pct"]) if len(cats) else 0,
    }


# ---------- charts (PNG as base64) ----------
def _png(fig):
    buf = io.BytesIO()
    fig.tight_layout()
    fig.savefig(buf, format="png", dpi=90)
    plt.close(fig)
    return base64.b64encode(buf.getvalue()).decode()


def line_chart(df, x, metric, title):
    if df.empty:
        return None
    fig, ax = plt.subplots(figsize=(7, 3.2))
    ax.plot(df[x], df[metric], color="#2e7d32", linewidth=1.8)
    ax.set_title(title)
    ax.set_ylabel("Revenue (₹)" if metric == "revenue" else "Units sold")
    step = max(len(df) // 8, 1)
    ax.set_xticks(range(0, len(df), step))
    ax.set_xticklabels(df[x].iloc[::step], rotation=40, ha="right", fontsize=8)
    ax.grid(alpha=.3)
    return _png(fig)


def bar_chart(df, x, metric, title, horizontal=False):
    if df.empty:
        return None
    fig, ax = plt.subplots(figsize=(7, 3.6 if horizontal else 3.2))
    if horizontal:
        ax.barh(df[x][::-1], df[metric][::-1], color="#43a047")
    else:
        ax.bar(df[x], df[metric], color="#43a047")
        plt.setp(ax.get_xticklabels(), rotation=40, ha="right", fontsize=8)
    ax.set_title(title)
    return _png(fig)


def pie_chart(df, metric, title):
    if df.empty:
        return None
    fig, ax = plt.subplots(figsize=(5.5, 3.6))
    ax.pie(df[metric], labels=df["category"], autopct="%1.0f%%", textprops={"fontsize": 8})
    ax.set_title(title)
    return _png(fig)


def build_report(db, start, end, metric="revenue"):
    daily = daily_revenue(db, start, end)
    monthly = monthly_revenue(db, start, end)
    top = top_products(db, start, end, 10, metric)
    cats = category_share(db, start, end, metric)
    label = "Revenue" if metric == "revenue" else "Quantity"
    return {
        "kpis": kpis(db, start, end), "daily": daily, "monthly": monthly, "top": top, "cats": cats,
        "slow": slow_moving(db), "low": low_stock(db), "expiry": expiring(db),
        "charts": {
            "daily": line_chart(daily, "sale_date", metric, f"Daily {label}"),
            "monthly": bar_chart(monthly, "month", metric, f"Monthly {label}"),
            "top": bar_chart(top, "name", metric, f"Top 10 Products by {label}", horizontal=True),
            "cats": pie_chart(cats, metric, f"Category Share ({label})"),
        },
    }
