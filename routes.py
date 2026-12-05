"""All web routes (single blueprint)."""
import csv
import io
from datetime import date, timedelta
from flask import (Blueprint, render_template, request, redirect, url_for,
                   flash, session, g, Response)
from werkzeug.security import check_password_hash
import models
import reports
from database import get_db
from utils import (ValidationError, login_required, role_required, parse_int, parse_float,
                   parse_date, validate_product, parse_products_csv, dataframe_csv_response)

bp = Blueprint("main", __name__)


@bp.before_app_request
def load_user():
    uid = session.get("user_id")
    g.user = models.get_user(get_db(), uid) if uid else None


# ---------- auth ----------
@bp.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        user = models.get_user_by_name(get_db(), request.form.get("username", "").strip())
        if user and check_password_hash(user["password_hash"], request.form.get("password", "")):
            session.clear()
            session["user_id"] = user["user_id"]
            return redirect(url_for("main.dashboard"))
        flash("Invalid username or password.", "error")
    return render_template("login.html")


@bp.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("main.login"))


@bp.route("/")
@login_required
def dashboard():
    db = get_db()
    if g.user["role"] != "admin":
        return render_template("dashboard.html", kpis=None)
    end = date.today()
    start = end - timedelta(days=29)
    return render_template("dashboard.html", kpis=reports.kpis(db, start.isoformat(), end.isoformat()),
                           low=reports.low_stock(db).head(8).to_dict("records"),
                           expiry=reports.expiring(db).head(8).to_dict("records"))


# ---------- products ----------
@bp.route("/products")
@role_required("admin")
def products():
    db = get_db()
    q, cat = request.args.get("q", "").strip(), request.args.get("category", "")
    return render_template("products.html", products=models.list_products(db, q, cat),
                           categories=models.categories(db), q=q, cat=cat,
                           today=date.today().isoformat())


@bp.route("/products/new", methods=["GET", "POST"])
@bp.route("/products/<int:pid>/edit", methods=["GET", "POST"])
@role_required("admin")
def product_form(pid=None):
    db = get_db()
    product = None
    if pid:
        product = models.get_product(db, pid)
        if product is None:
            flash("Product not found.", "error")
            return redirect(url_for("main.products"))
    if request.method == "POST":
        try:
            data = validate_product(request.form)
            models.update_product(db, pid, data) if pid else models.add_product(db, data)
            flash("Product saved.", "ok")
            return redirect(url_for("main.products"))
        except ValidationError as e:
            flash(str(e), "error")
            product = request.form
    return render_template("product_form.html", product=product, pid=pid,
                           suppliers=models.list_suppliers(db))


@bp.route("/products/<int:pid>/delete", methods=["POST"])
@role_required("admin")
def product_delete(pid):
    try:
        models.delete_product(get_db(), pid)
        flash("Product deleted.", "ok")
    except ValidationError as e:
        flash(str(e), "error")
    return redirect(url_for("main.products"))


@bp.route("/products/import", methods=["POST"])
@role_required("admin")
def product_import():
    f = request.files.get("file")
    if not f or not f.filename:
        flash("Choose a CSV file first.", "error")
        return redirect(url_for("main.products"))
    try:
        rows, errors = parse_products_csv(f.read().decode("utf-8-sig"))
    except UnicodeDecodeError:
        flash("File must be a UTF-8 CSV.", "error")
        return redirect(url_for("main.products"))
    except ValidationError as e:
        flash(str(e), "error")
        return redirect(url_for("main.products"))
    added, dup_errors = models.import_products(get_db(), rows)
    flash(f"Imported {added} product(s).", "ok")
    for msg in (errors + dup_errors)[:5]:
        flash(msg, "error")
    return redirect(url_for("main.products"))


@bp.route("/products/export")
@role_required("admin")
def product_export():
    import pandas as pd
    df = pd.read_sql_query("SELECT name, category, unit_price, stock_qty, reorder_level, expiry_date "
                           "FROM products ORDER BY name", get_db())
    return dataframe_csv_response(df, "products.csv")


# ---------- billing ----------
@bp.route("/billing", methods=["GET", "POST"])
@login_required
def billing():
    db = get_db()
    if request.method == "POST":
        try:
            items = []
            for p, q in zip(request.form.getlist("product_id"), request.form.getlist("quantity")):
                if p:
                    items.append((parse_int(p, "Product", 1), parse_int(q, "Quantity", 1)))
            disc = parse_float(request.form.get("discount") or "0", "Discount", 0, 100)
            sale_id = models.create_sale(db, g.user["user_id"], items, disc)
            flash("Bill created and stock updated.", "ok")
            return redirect(url_for("main.bill", sale_id=sale_id))
        except ValidationError as e:
            flash(str(e), "error")
    return render_template("billing.html", products=models.sellable_products(db))


def _own_sale(sale_id):
    sale, items = models.get_sale(get_db(), sale_id)
    if sale is None or (g.user["role"] != "admin" and sale["user_id"] != g.user["user_id"]):
        return None, []
    return sale, items


@bp.route("/bills/<int:sale_id>")
@login_required
def bill(sale_id):
    sale, items = _own_sale(sale_id)
    if sale is None:
        flash("Bill not found.", "error")
        return redirect(url_for("main.dashboard"))
    return render_template("bill.html", sale=sale, items=items)


@bp.route("/bills/<int:sale_id>/csv")
@login_required
def bill_csv(sale_id):
    sale, items = _own_sale(sale_id)
    if sale is None:
        return redirect(url_for("main.dashboard"))
    out = io.StringIO()
    w = csv.writer(out)
    w.writerow(["Bill", sale["sale_id"], sale["sale_date"], sale["sale_time"], sale["username"]])
    w.writerow(["Product", "Qty", "Price", "Line total"])
    for i in items:
        w.writerow([i["name"], i["quantity"], i["price"], round(i["line_total"], 2)])
    w.writerow(["Discount %", sale["discount_pct"]])
    w.writerow(["TOTAL", sale["total_amount"]])
    return Response(out.getvalue(), mimetype="text/csv",
                    headers={"Content-Disposition": f"attachment; filename=bill_{sale_id}.csv"})


# ---------- reports ----------
def _range():
    end, start = date.today(), date.today() - timedelta(days=29)
    try:
        s = parse_date(request.args.get("start"), "Start date")
        e = parse_date(request.args.get("end"), "End date")
        if s and e and s > e:
            raise ValidationError("Start date must be before end date.")
        return (s or start.isoformat()), (e or end.isoformat())
    except ValidationError as err:
        flash(str(err), "error")
        return start.isoformat(), end.isoformat()


@bp.route("/reports")
@role_required("admin")
def reports_page():
    start, end = _range()
    metric = "quantity" if request.args.get("metric") == "quantity" else "revenue"
    return render_template("reports.html", r=reports.build_report(get_db(), start, end, metric),
                           start=start, end=end, metric=metric)


@bp.route("/reports/export/<name>")
@role_required("admin")
def report_export(name):
    start, end = _range()
    db = get_db()
    sources = {
        "daily": lambda: reports.daily_revenue(db, start, end),
        "monthly": lambda: reports.monthly_revenue(db, start, end),
        "top_products": lambda: reports.top_products(db, start, end),
        "categories": lambda: reports.category_share(db, start, end),
        "low_stock": lambda: reports.low_stock(db),
        "expiry": lambda: reports.expiring(db),
        "slow_moving": lambda: reports.slow_moving(db),
    }
    if name not in sources:
        flash("Unknown report.", "error")
        return redirect(url_for("main.reports_page"))
    return dataframe_csv_response(sources[name](), f"{name}_{start}_to_{end}.csv")
