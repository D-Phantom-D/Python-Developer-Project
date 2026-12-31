import sqlite3
from flask import (
    Blueprint,
    current_app,
    flash,
    redirect,
    render_template,
    request,
    session,
    url_for,
)
from werkzeug.security import check_password_hash
from app import models
from app.utils import admin_required, login_required, validate_product_form
import csv
import io
from flask import Response
from app import reports as reports_module

bp = Blueprint("main", __name__)


def _db():
    return current_app.config.get("DATABASE_PATH")


@bp.route("/")
def index():
    if "user_id" in session:
        return redirect(url_for("main.dashboard"))
    return redirect(url_for("main.login"))


@bp.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        username = (request.form.get("username") or "").strip()
        password = request.form.get("password") or ""

        user = models.get_user_by_username(username, db_path=_db())
        if user and check_password_hash(user["password_hash"], password):
            session.clear()
            session["user_id"] = user["user_id"]
            session["username"] = user["username"]
            session["role"] = user["role"]
            flash(f"Welcome back, {user['username']}!", "success")
            return redirect(url_for("main.dashboard"))

        flash("Invalid username or password.", "danger")

    return render_template("login.html")


@bp.route("/logout")
def logout():
    session.clear()
    flash("You have been logged out.", "info")
    return redirect(url_for("main.login"))


@bp.route("/dashboard")
@login_required
def dashboard():
    products = models.get_products(db_path=_db())
    low_stock_count = sum(1 for p in products if p["stock_qty"] <= p["reorder_level"])
    return render_template(
        "dashboard.html",
        total_products=len(products),
        low_stock_count=low_stock_count,
    )


# --- Product Management (Admin Only) ---
@bp.route("/products")
@admin_required
def products_list():
    search = (request.args.get("search") or "").strip()
    category = (request.args.get("category") or "").strip()
    products = models.get_products(search=search, category=category, db_path=_db())
    categories = models.get_categories(db_path=_db())
    return render_template(
        "products.html",
        products=products,
        categories=categories,
        search=search,
        selected_category=category,
    )


@bp.route("/products/add", methods=["GET", "POST"])
@admin_required
def product_add():
    suppliers = models.get_all_suppliers(db_path=_db())
    if request.method == "POST":
        data, error = validate_product_form(request.form)
        if error:
            flash(error, "danger")
            return render_template("product_form.html", suppliers=suppliers, product=None)
        try:
            models.add_product(data, db_path=_db())
            flash("Product added successfully.", "success")
            return redirect(url_for("main.products_list"))
        except sqlite3.IntegrityError:
            flash("A product with that name already exists.", "danger")

    return render_template("product_form.html", suppliers=suppliers, product=None)


@bp.route("/products/<int:product_id>/edit", methods=["GET", "POST"])
@admin_required
def product_edit(product_id):
    product = models.get_product_by_id(product_id, db_path=_db())
    if not product:
        flash("Product not found.", "warning")
        return redirect(url_for("main.products_list"))

    suppliers = models.get_all_suppliers(db_path=_db())
    if request.method == "POST":
        data, error = validate_product_form(request.form)
        if error:
            flash(error, "danger")
            return render_template("product_form.html", suppliers=suppliers, product=product)
        try:
            models.update_product(product_id, data, db_path=_db())
            flash("Product updated successfully.", "success")
            return redirect(url_for("main.products_list"))
        except sqlite3.IntegrityError:
            flash("Another product already uses that name.", "danger")

    return render_template("product_form.html", suppliers=suppliers, product=product)


@bp.route("/products/<int:product_id>/delete", methods=["POST"])
@admin_required
def product_delete(product_id):
    try:
        models.delete_product(product_id, db_path=_db())
        flash("Product deleted.", "info")
    except sqlite3.IntegrityError:
        flash(
            "Cannot delete this product because it is referenced in past sales records.",
            "danger",
        )
    return redirect(url_for("main.products_list"))

# --- Billing (Admin & Cashier) ---
@bp.route("/billing", methods=["GET", "POST"])
@login_required
def billing():
    products = models.get_products(db_path=_db())

    if request.method == "POST":
        product_ids = request.form.getlist("product_id[]")
        quantities = request.form.getlist("quantity[]")
        discount_raw = (request.form.get("discount_pct") or "0").strip()

        try:
            discount_pct = float(discount_raw)
        except ValueError:
            flash("Discount must be a valid number.", "danger")
            return render_template("billing.html", products=products)

        items = []
        for pid_str, qty_str in zip(product_ids, quantities):
            if not pid_str or not qty_str:
                continue
            try:
                items.append((int(pid_str), int(qty_str)))
            except ValueError:
                flash("Quantities must be whole numbers.", "danger")
                return render_template("billing.html", products=products)

        sale_id, error = models.create_sale(
            user_id=session["user_id"],
            items=items,
            discount_pct=discount_pct,
            db_path=_db(),
        )
        if error:
            flash(error, "danger")
            return render_template("billing.html", products=products)

        flash(f"Bill #{sale_id} created and stock updated.", "success")
        return redirect(url_for("main.bill_receipt", sale_id=sale_id))

    return render_template("billing.html", products=products)


@bp.route("/bills/<int:sale_id>")
@login_required
def bill_receipt(sale_id):
    sale, items = models.get_sale_details(sale_id, db_path=_db())
    if not sale:
        flash("Bill not found.", "warning")
        return redirect(url_for("main.billing"))
    subtotal = sum(item["line_total"] for item in items)
    return render_template("bill_receipt.html", sale=sale, items=items, subtotal=subtotal)


@bp.route("/bills/<int:sale_id>/csv")
@login_required
def bill_csv(sale_id):
    sale, items = models.get_sale_details(sale_id, db_path=_db())
    if not sale:
        flash("Bill not found.", "warning")
        return redirect(url_for("main.billing"))

    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(["Bill ID", sale["sale_id"], "Date", sale["sale_date"], "Time", sale["sale_time"], "Cashier", sale["cashier_name"]])
    writer.writerow([])
    writer.writerow(["Product", "Category", "Quantity", "Unit Price", "Line Total"])
    for item in items:
        writer.writerow([item["product_name"], item["category"], item["quantity"], f"{item['price']:.2f}", f"{item['line_total']:.2f}"])
    writer.writerow([])
    writer.writerow(["Discount", f"{sale['discount']:.2f}"])
    writer.writerow(["Total Amount", f"{sale['total_amount']:.2f}"])

    return Response(
        output.getvalue(),
        mimetype="text/csv",
        headers={"Content-Disposition": f"attachment; filename=bill_{sale_id}.csv"},
    )


# --- CSV Import / Export for Products (Admin Only) ---
@bp.route("/products/export")
@admin_required
def products_export():
    products = models.get_products(db_path=_db())
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(["name", "category", "unit_price", "stock_qty", "reorder_level", "expiry_date"])
    for p in products:
        writer.writerow([
            p["name"],
            p["category"],
            p["unit_price"],
            p["stock_qty"],
            p["reorder_level"],
            p["expiry_date"] or "",
        ])

    return Response(
        output.getvalue(),
        mimetype="text/csv",
        headers={"Content-Disposition": "attachment; filename=products_export.csv"},
    )


@bp.route("/products/import", methods=["POST"])
@admin_required
def products_import():
    file = request.files.get("csv_file")
    if not file or not file.filename.endswith(".csv"):
        flash("Please upload a valid .csv file.", "danger")
        return redirect(url_for("main.products_list"))

    stream = io.StringIO(file.stream.read().decode("utf-8-sig"), newline=None)
    reader = csv.DictReader(stream)

    added, skipped = 0, 0
    for row in reader:
        data, error = validate_product_form(row)
        if error:
            skipped += 1
            continue
        try:
            models.add_product(data, db_path=_db())
            added += 1
        except sqlite3.IntegrityError:
            skipped += 1

    flash(f"CSV import complete: {added} added, {skipped} skipped (invalid or duplicate).", "info")
    return redirect(url_for("main.products_list"))

# --- Reports & Analytics (Admin Only) ---
@bp.route("/reports")
@admin_required
def reports():
    start_date = (request.args.get("start_date") or "").strip() or None
    end_date = (request.args.get("end_date") or "").strip() or None
    metric = request.args.get("metric", "revenue")
    if metric not in ("revenue", "quantity"):
        metric = "revenue"

    data = reports_module.generate_report_data(
        start_date=start_date,
        end_date=end_date,
        metric=metric,
        db_path=_db(),
    )
    return render_template(
        "reports.html",
        data=data,
        start_date=start_date or "",
        end_date=end_date or "",
        metric=metric,
    )


@bp.route("/reports/export/daily")
@admin_required
def export_daily_report():
    start_date = (request.args.get("start_date") or "").strip() or None
    end_date = (request.args.get("end_date") or "").strip() or None
    data = reports_module.generate_report_data(
        start_date=start_date, end_date=end_date, db_path=_db()
    )
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(["Date", "Bills", "Revenue (INR)"])
    for row in data["daily_sales"]:
        writer.writerow([row["date"], row["bills"], f"{row['revenue']:.2f}"])

    return Response(
        output.getvalue(),
        mimetype="text/csv",
        headers={"Content-Disposition": "attachment; filename=daily_sales_report.csv"},
    )