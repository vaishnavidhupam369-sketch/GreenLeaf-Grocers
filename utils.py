"""Validation helpers, access-control decorators and CSV utilities."""
import csv
import io
from datetime import datetime
from functools import wraps
from flask import g, redirect, url_for, flash


class ValidationError(Exception):
    """Raised for any bad user input; message is safe to show to the user."""


def parse_int(value, field, minimum=0):
    try:
        n = int(str(value).strip())
    except (ValueError, TypeError):
        raise ValidationError(f"{field} must be a whole number.")
    if n < minimum:
        raise ValidationError(f"{field} cannot be less than {minimum}.")
    return n


def parse_float(value, field, minimum=0.0, maximum=None):
    try:
        n = float(str(value).strip())
    except (ValueError, TypeError):
        raise ValidationError(f"{field} must be a number.")
    if n != n or n in (float("inf"), float("-inf")):
        raise ValidationError(f"{field} must be a valid number.")
    if n < minimum:
        raise ValidationError(f"{field} cannot be less than {minimum}.")
    if maximum is not None and n > maximum:
        raise ValidationError(f"{field} cannot be more than {maximum}.")
    return n


def parse_date(value, field, required=False):
    value = (value or "").strip()
    if not value:
        if required:
            raise ValidationError(f"{field} is required.")
        return None
    try:
        return datetime.strptime(value, "%Y-%m-%d").date().isoformat()
    except ValueError:
        raise ValidationError(f"{field} must be a valid date (YYYY-MM-DD).")


def clean_text(value, field, maxlen=100):
    value = (value or "").strip()
    if not value:
        raise ValidationError(f"{field} is required.")
    if len(value) > maxlen:
        raise ValidationError(f"{field} must be at most {maxlen} characters.")
    return value


def validate_product(form):
    """Validate a product form/dict and return clean values."""
    price = parse_float(form.get("unit_price"), "Unit price", 0.01)
    supplier = (form.get("supplier_id") or "").strip()
    return {
        "name": clean_text(form.get("name"), "Name"),
        "category": clean_text(form.get("category"), "Category", 50),
        "unit_price": round(price, 2),
        "stock_qty": parse_int(form.get("stock_qty"), "Stock quantity", 0),
        "reorder_level": parse_int(form.get("reorder_level"), "Reorder level", 0),
        "expiry_date": parse_date(form.get("expiry_date"), "Expiry date"),
        "supplier_id": parse_int(supplier, "Supplier", 1) if supplier else None,
    }


def login_required(view):
    @wraps(view)
    def wrapped(*a, **kw):
        if g.user is None:
            flash("Please log in first.", "error")
            return redirect(url_for("main.login"))
        return view(*a, **kw)
    return wrapped


def role_required(role):
    def deco(view):
        @wraps(view)
        @login_required
        def wrapped(*a, **kw):
            if g.user["role"] != role:
                flash("You do not have permission to open that page.", "error")
                return redirect(url_for("main.dashboard"))
            return view(*a, **kw)
        return wrapped
    return deco


def parse_products_csv(text):
    """Return (valid_rows, errors) from CSV text. Never raises on bad rows."""
    required = {"name", "category", "unit_price", "stock_qty"}
    reader = csv.DictReader(io.StringIO(text))
    if not reader.fieldnames or not required <= {h.strip() for h in reader.fieldnames}:
        raise ValidationError("CSV must have columns: name, category, unit_price, stock_qty "
                              "(optional: reorder_level, expiry_date).")
    rows, errors = [], []
    for i, raw in enumerate(reader, start=2):
        row = {k.strip(): (v or "").strip() for k, v in raw.items() if k}
        row.setdefault("reorder_level", "10")
        row["reorder_level"] = row["reorder_level"] or "10"
        try:
            rows.append(validate_product(row))
        except ValidationError as e:
            errors.append(f"Row {i}: {e}")
    return rows, errors


def dataframe_csv_response(df, filename):
    from flask import Response
    return Response(df.to_csv(index=False), mimetype="text/csv",
                    headers={"Content-Disposition": f"attachment; filename={filename}"})
