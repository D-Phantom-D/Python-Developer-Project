from app.database import get_db_connection


# --- User Queries ---
def get_user_by_username(username, db_path=None):
    conn = get_db_connection(db_path)
    user = conn.execute(
        "SELECT * FROM users WHERE username = ?", (username,)
    ).fetchone()
    conn.close()
    return user


# --- Supplier Queries ---
def get_all_suppliers(db_path=None):
    conn = get_db_connection(db_path)
    suppliers = conn.execute("SELECT * FROM suppliers ORDER BY name").fetchall()
    conn.close()
    return suppliers


# --- Product Queries ---
def get_products(search="", category="", db_path=None):
    conn = get_db_connection(db_path)
    query = """
        SELECT p.*, s.name AS supplier_name
        FROM products p
        LEFT JOIN suppliers s ON p.supplier_id = s.supplier_id
        WHERE 1=1
    """
    params = []

    if search:
        query += " AND p.name LIKE ?"
        params.append(f"%{search}%")
    if category:
        query += " AND p.category = ?"
        params.append(category)

    query += " ORDER BY p.name ASC"
    products = conn.execute(query, params).fetchall()
    conn.close()
    return products


def get_categories(db_path=None):
    conn = get_db_connection(db_path)
    rows = conn.execute(
        "SELECT DISTINCT category FROM products ORDER BY category"
    ).fetchall()
    conn.close()
    return [row["category"] for row in rows]


def get_product_by_id(product_id, db_path=None):
    conn = get_db_connection(db_path)
    product = conn.execute(
        "SELECT * FROM products WHERE product_id = ?", (product_id,)
    ).fetchone()
    conn.close()
    return product


def add_product(data, db_path=None):
    conn = get_db_connection(db_path)
    conn.execute(
        """
        INSERT INTO products
            (name, category, unit_price, stock_qty, reorder_level, expiry_date, supplier_id)
        VALUES (?, ?, ?, ?, ?, ?, ?)
        """,
        (
            data["name"],
            data["category"],
            data["unit_price"],
            data["stock_qty"],
            data["reorder_level"],
            data["expiry_date"],
            data["supplier_id"],
        ),
    )
    conn.commit()
    conn.close()


def update_product(product_id, data, db_path=None):
    conn = get_db_connection(db_path)
    conn.execute(
        """
        UPDATE products
        SET name = ?, category = ?, unit_price = ?, stock_qty = ?,
            reorder_level = ?, expiry_date = ?, supplier_id = ?
        WHERE product_id = ?
        """,
        (
            data["name"],
            data["category"],
            data["unit_price"],
            data["stock_qty"],
            data["reorder_level"],
            data["expiry_date"],
            data["supplier_id"],
            product_id,
        ),
    )
    conn.commit()
    conn.close()


def delete_product(product_id, db_path=None):
    conn = get_db_connection(db_path)
    conn.execute("DELETE FROM products WHERE product_id = ?", (product_id,))
    conn.commit()
    conn.close()

from datetime import datetime


# --- Billing & Sales Queries ---
def create_sale(user_id, items, discount_pct=0.0, db_path=None):
    """
    Create a sale, insert sale_items, and deduct stock atomically.
    items: list of (product_id, quantity)
    Returns (sale_id, error_message)
    """
    if not items:
        return None, "Please add at least one item to the bill."

    if discount_pct < 0 or discount_pct > 100:
        return None, "Discount must be between 0% and 100%."

    conn = get_db_connection(db_path)
    try:
        cursor = conn.cursor()
        subtotal = 0.0
        line_items = []

        for product_id, qty in items:
            if qty <= 0:
                conn.rollback()
                return None, "Quantity must be greater than zero."

            prod = cursor.execute(
                "SELECT product_id, name, unit_price, stock_qty FROM products WHERE product_id = ?",
                (product_id,),
            ).fetchone()

            if not prod:
                conn.rollback()
                return None, f"Product ID {product_id} not found."

            if qty > prod["stock_qty"]:
                conn.rollback()
                return (
                    None,
                    f"Insufficient stock for {prod['name']}. Available: {prod['stock_qty']}.",
                )

            subtotal += prod["unit_price"] * qty
            line_items.append((product_id, qty, prod["unit_price"]))

        discount_amount = round(subtotal * (discount_pct / 100.0), 2)
        total_amount = round(subtotal - discount_amount, 2)

        now = datetime.now()
        cursor.execute(
            """
            INSERT INTO sales (sale_date, sale_time, user_id, discount, total_amount)
            VALUES (?, ?, ?, ?, ?)
            """,
            (
                now.strftime("%Y-%m-%d"),
                now.strftime("%H:%M:%S"),
                user_id,
                discount_amount,
                total_amount,
            ),
        )
        sale_id = cursor.lastrowid

        for product_id, qty, price in line_items:
            cursor.execute(
                """
                INSERT INTO sale_items (sale_id, product_id, quantity, price)
                VALUES (?, ?, ?, ?)
                """,
                (sale_id, product_id, qty, price),
            )
            cursor.execute(
                "UPDATE products SET stock_qty = stock_qty - ? WHERE product_id = ?",
                (qty, product_id),
            )

        conn.commit()
        return sale_id, None
    except Exception as exc:
        conn.rollback()
        return None, f"Could not complete bill: {exc}"
    finally:
        conn.close()


def get_sale_details(sale_id, db_path=None):
    """Fetch sale header + line items for receipt view or CSV export."""
    conn = get_db_connection(db_path)
    sale = conn.execute(
        """
        SELECT s.*, u.username AS cashier_name
        FROM sales s
        JOIN users u ON s.user_id = u.user_id
        WHERE s.sale_id = ?
        """,
        (sale_id,),
    ).fetchone()

    if not sale:
        conn.close()
        return None, []

    items = conn.execute(
        """
        SELECT si.quantity, si.price, (si.quantity * si.price) AS line_total,
               p.name AS product_name, p.category
        FROM sale_items si
        JOIN products p ON si.product_id = p.product_id
        WHERE si.sale_id = ?
        ORDER BY p.name
        """,
        (sale_id,),
    ).fetchall()
    conn.close()
    return sale, items