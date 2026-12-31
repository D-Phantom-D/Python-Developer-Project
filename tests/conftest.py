import pytest
from werkzeug.security import generate_password_hash
from app import create_app
from app.database import get_db_connection, init_db


@pytest.fixture
def test_db_path(tmp_path):
    db_path = str(tmp_path / "test_greenleaf.db")
    init_db(db_path)

    conn = get_db_connection(db_path)
    conn.executemany(
        "INSERT INTO users (username, password_hash, role) VALUES (?, ?, ?)",
        [
            ("admin", generate_password_hash("admin123"), "admin"),
            ("cashier1", generate_password_hash("cashier123"), "cashier"),
        ],
    )
    conn.execute(
        "INSERT INTO suppliers (name, phone, email) VALUES (?, ?, ?)",
        ("Test Supplier", "9999999999", "supplier@test.example"),
    )
    conn.executemany(
        """
        INSERT INTO products (name, category, unit_price, stock_qty, reorder_level, expiry_date, supplier_id)
        VALUES (?, ?, ?, ?, ?, ?, ?)
        """,
        [
            ("Organic Apples", "Produce", 100.0, 20, 5, "2027-01-10", 1),
            ("Whole Milk", "Dairy", 50.0, 3, 10, "2026-12-30", 1),
        ],
    )
    conn.commit()
    conn.close()
    return db_path


@pytest.fixture
def app(test_db_path):
    app = create_app(
        {
            "TESTING": True,
            "DATABASE_PATH": test_db_path,
            "SECRET_KEY": "test-secret",
        }
    )
    return app


@pytest.fixture
def client(app):
    return app.test_client()