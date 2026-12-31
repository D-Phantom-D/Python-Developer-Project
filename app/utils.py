from datetime import datetime
from functools import wraps
from flask import flash, redirect, session, url_for


def login_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if "user_id" not in session:
            flash("Please log in to continue.", "warning")
            return redirect(url_for("main.login"))
        return f(*args, **kwargs)
    return decorated


def admin_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if "user_id" not in session:
            flash("Please log in to continue.", "warning")
            return redirect(url_for("main.login"))
        if session.get("role") != "admin":
            flash("Admin access required for this page.", "danger")
            return redirect(url_for("main.dashboard"))
        return f(*args, **kwargs)
    return decorated


def validate_product_form(form):
    """Validate product form fields and return (cleaned_data, error_message)."""
    name = (form.get("name") or "").strip()
    category = (form.get("category") or "").strip()
    expiry_date = (form.get("expiry_date") or "").strip() or None

    if not name or not category:
        return None, "Product name and category are required."

    try:
        unit_price = float(form.get("unit_price", ""))
        if unit_price < 0:
            return None, "Unit price cannot be negative."
    except ValueError:
        return None, "Unit price must be a valid number."

    try:
        stock_qty = int(form.get("stock_qty", ""))
        if stock_qty < 0:
            return None, "Stock quantity cannot be negative."
    except ValueError:
        return None, "Stock quantity must be a whole number."

    try:
        reorder_level = int(form.get("reorder_level", "10"))
        if reorder_level < 0:
            return None, "Reorder level cannot be negative."
    except ValueError:
        return None, "Reorder level must be a whole number."

    if expiry_date:
        try:
            datetime.strptime(expiry_date, "%Y-%m-%d")
        except ValueError:
            return None, "Expiry date must be in YYYY-MM-DD format."

    supplier_id_raw = (form.get("supplier_id") or "").strip()
    supplier_id = int(supplier_id_raw) if supplier_id_raw.isdigit() else None

    return {
        "name": name,
        "category": category,
        "unit_price": unit_price,
        "stock_qty": stock_qty,
        "reorder_level": reorder_level,
        "expiry_date": expiry_date,
        "supplier_id": supplier_id,
    }, None