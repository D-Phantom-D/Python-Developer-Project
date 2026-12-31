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