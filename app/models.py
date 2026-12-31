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