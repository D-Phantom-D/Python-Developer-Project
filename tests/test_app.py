from app import models
from app.utils import validate_product_form


def _login(client, username, password):
    return client.post(
        "/login",
        data={"username": username, "password": password},
        follow_redirects=True,
    )


# 1. Authentication: Valid admin login
def test_admin_login_success(client):
    res = _login(client, "admin", "admin123")
    assert res.status_code == 200
    assert b"Welcome back, admin!" in res.data


# 2. Authentication: Invalid password rejected
def test_login_invalid_password(client):
    res = _login(client, "admin", "wrongpassword")
    assert b"Invalid username or password." in res.data


# 3. Authorization: Cashier cannot access admin /products page
def test_cashier_blocked_from_products(client):
    _login(client, "cashier1", "cashier123")
    res = client.get("/products", follow_redirects=True)
    assert b"Admin access required" in res.data


# 4. Authorization: Admin can access /products page
def test_admin_can_view_products(client):
    _login(client, "admin", "admin123")
    res = client.get("/products")
    assert res.status_code == 200
    assert b"Organic Apples" in res.data


# 5. Authorization: Unauthenticated user redirected to login
def test_billing_requires_login(client):
    res = client.get("/billing", follow_redirects=False)
    assert res.status_code == 302
    assert "/login" in res.headers["Location"]


# 6. Validation: Reject negative price
def test_validate_product_negative_price():
    data, error = validate_product_form(
        {"name": "Pear", "category": "Produce", "unit_price": "-10", "stock_qty": "5"}
    )
    assert data is None
    assert "negative" in error.lower()


# 7. Validation: Reject negative stock quantity
def test_validate_product_negative_stock():
    data, error = validate_product_form(
        {"name": "Pear", "category": "Produce", "unit_price": "20", "stock_qty": "-3"}
    )
    assert data is None
    assert "negative" in error.lower()


# 8. Validation: Reject invalid expiry date format
def test_validate_product_invalid_date():
    data, error = validate_product_form(
        {
            "name": "Pear",
            "category": "Produce",
            "unit_price": "20",
            "stock_qty": "5",
            "expiry_date": "31-12-2026",
        }
    )
    assert data is None
    assert "YYYY-MM-DD" in error


# 9. Billing: Valid sale creates bill, calculates discount, and deducts stock
def test_create_sale_deducts_stock_and_applies_discount(test_db_path):
    # Buy 2 Organic Apples @ 100 each = 200; 10% discount => total 180
    sale_id, error = models.create_sale(
        user_id=2, items=[(1, 2)], discount_pct=10.0, db_path=test_db_path
    )
    assert error is None
    assert sale_id is not None

    sale, items = models.get_sale_details(sale_id, db_path=test_db_path)
    assert sale["discount"] == 20.0
    assert sale["total_amount"] == 180.0
    assert len(items) == 1

    product = models.get_product_by_id(1, db_path=test_db_path)
    assert product["stock_qty"] == 18  # 20 - 2


# 10. Billing: Reject selling more than available stock
def test_create_sale_insufficient_stock(test_db_path):
    sale_id, error = models.create_sale(
        user_id=2, items=[(2, 10)], db_path=test_db_path  # Only 3 Whole Milk in stock
    )
    assert sale_id is None
    assert "Insufficient stock" in error

    # Verify stock was NOT deducted
    product = models.get_product_by_id(2, db_path=test_db_path)
    assert product["stock_qty"] == 3


# 11. Billing: Reject negative or zero quantity
def test_create_sale_rejects_zero_quantity(test_db_path):
    sale_id, error = models.create_sale(
        user_id=2, items=[(1, 0)], db_path=test_db_path
    )
    assert sale_id is None
    assert "greater than zero" in error.lower()


# 12. Reports: Admin can load /reports page without crashing
def test_reports_page_loads_for_admin(client):
    _login(client, "admin", "admin123")
    res = client.get("/reports")
    assert res.status_code == 200
    assert b"Sales &amp; Inventory Reports" in res.data