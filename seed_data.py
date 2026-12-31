import random
from datetime import datetime, timedelta
from werkzeug.security import generate_password_hash
from app.database import get_db_connection, init_db

SUPPLIERS = [
    ("FreshFarm Produce", "+91-9876543210", "orders@freshfarm.example"),
    ("PureDairy Foods", "+91-9876543211", "sales@puredairy.example"),
    ("GrainHub Wholesalers", "+91-9876543212", "supply@grainhub.example"),
    ("CrispBite Beverages", "+91-9876543213", "hello@crispbite.example"),
    ("DailyCare Essentials", "+91-9876543214", "care@dailycare.example"),
]

# (name, category, unit_price, supplier_index)
CATALOG = [
    # Produce (10)
    ("Organic Apples (1kg)", "Produce", 180.0, 0),
    ("Fresh Bananas (1 dozen)", "Produce", 60.0, 0),
    ("Vine Tomatoes (1kg)", "Produce", 45.0, 0),
    ("Red Onions (1kg)", "Produce", 50.0, 0),
    ("Farm Potatoes (2kg)", "Produce", 70.0, 0),
    ("Baby Spinach (250g)", "Produce", 40.0, 0),
    ("Sweet Carrots (500g)", "Produce", 35.0, 0),
    ("Green Capsicum (500g)", "Produce", 55.0, 0),
    ("Fresh Lemons (6 pcs)", "Produce", 30.0, 0),
    ("Seedless Grapes (500g)", "Produce", 95.0, 0),
    # Dairy & Eggs (10)
    ("Whole Milk (1L)", "Dairy", 66.0, 1),
    ("Low-Fat Milk (1L)", "Dairy", 62.0, 1),
    ("Greek Yogurt (400g)", "Dairy", 120.0, 1),
    ("Salted Butter (200g)", "Dairy", 110.0, 1),
    ("Cheddar Cheese (200g)", "Dairy", 165.0, 1),
    ("Paneer Fresh (200g)", "Dairy", 90.0, 1),
    ("Free-Range Eggs (12 pcs)", "Dairy", 105.0, 1),
    ("Whipping Cream (250ml)", "Dairy", 85.0, 1),
    ("Flavored Milkshake (200ml)", "Dairy", 35.0, 1),
    ("Curd Tub (500g)", "Dairy", 50.0, 1),
    # Grains & Staples (10)
    ("Basmati Rice (5kg)", "Staples", 480.0, 2),
    ("Whole Wheat Flour (5kg)", "Staples", 240.0, 2),
    ("Toor Dal (1kg)", "Staples", 165.0, 2),
    ("Moong Dal (1kg)", "Staples", 145.0, 2),
    ("Rolled Oats (1kg)", "Staples", 190.0, 2),
    ("Olive Oil (500ml)", "Staples", 450.0, 2),
    ("Sunflower Oil (1L)", "Staples", 155.0, 2),
    ("Raw Honey (500g)", "Staples", 280.0, 2),
    ("Sea Salt (1kg)", "Staples", 30.0, 2),
    ("Brown Sugar (1kg)", "Staples", 95.0, 2),
    # Beverages (9)
    ("Orange Juice (1L)", "Beverages", 125.0, 3),
    ("Apple Juice (1L)", "Beverages", 120.0, 3),
    ("Green Tea Bags (25 pcs)", "Beverages", 140.0, 3),
    ("Instant Coffee (100g)", "Beverages", 220.0, 3),
    ("Sparkling Water (750ml)", "Beverages", 60.0, 3),
    ("Cold Brew Can (250ml)", "Beverages", 95.0, 3),
    ("Coconut Water (1L)", "Beverages", 110.0, 3),
    ("Classic Cola (750ml)", "Beverages", 45.0, 3),
    ("Almond Milk (1L)", "Beverages", 260.0, 3),
    # Snacks & Bakery (9)
    ("Multigrain Bread (400g)", "Bakery & Snacks", 55.0, 2),
    ("Sourdough Loaf", "Bakery & Snacks", 130.0, 2),
    ("Dark Chocolate Bar (100g)", "Bakery & Snacks", 150.0, 3),
    ("Salted Almonds (200g)", "Bakery & Snacks", 230.0, 2),
    ("Roasted Cashews (200g)", "Bakery & Snacks", 260.0, 2),
    ("Sea Salt Potato Chips", "Bakery & Snacks", 30.0, 3),
    ("Oatmeal Cookies (250g)", "Bakery & Snacks", 85.0, 2),
    ("Peanut Butter (350g)", "Bakery & Snacks", 175.0, 2),
    ("Granola Bar Box (6 pcs)", "Bakery & Snacks", 195.0, 3),
    # Household (7)
    ("Dishwash Liquid (500ml)", "Household", 115.0, 4),
    ("Laundry Detergent (1kg)", "Household", 185.0, 4),
    ("Paper Towels (2 rolls)", "Household", 90.0, 4),
    ("Hand Wash Refill (500ml)", "Household", 105.0, 4),
    ("Garbage Bags (30 pcs)", "Household", 75.0, 4),
    ("Surface Cleaner (500ml)", "Household", 120.0, 4),
    ("Microfiber Cloths (3 pcs)", "Household", 140.0, 4),
]


def seed_database(db_path=None, num_sales=550):
    init_db(db_path)
    conn = get_db_connection(db_path)
    cursor = conn.cursor()

    # Check if already seeded
    existing_products = cursor.execute("SELECT COUNT(*) FROM products").fetchone()[0]
    if existing_products > 0:
        print("Database already seeded. Skipping.")
        conn.close()
        return

    # 1. Seed users
    users = [
        ("admin", generate_password_hash("admin123"), "admin"),
        ("cashier1", generate_password_hash("cashier123"), "cashier"),
    ]
    cursor.executemany(
        "INSERT INTO users (username, password_hash, role) VALUES (?, ?, ?)", users
    )
    user_ids = [row[0] for row in cursor.execute("SELECT user_id FROM users").fetchall()]

    # 2. Seed suppliers
    cursor.executemany(
        "INSERT INTO suppliers (name, phone, email) VALUES (?, ?, ?)", SUPPLIERS
    )
    supplier_ids = [
        row[0] for row in cursor.execute("SELECT supplier_id FROM suppliers").fetchall()
    ]

    # 3. Seed 55 products (mix of healthy stock, low stock, and near-expiry)
    today = datetime.today()
    for idx, (name, category, price, sup_idx) in enumerate(CATALOG):
        if idx % 9 == 0:
            stock_qty = random.randint(2, 8)  # Intentional low stock for alerts
        else:
            stock_qty = random.randint(20, 120)

        reorder_level = 10 if category != "Household" else 8

        if category == "Household":
            expiry_date = None
        elif idx % 10 == 1:
            # Intentional near-expiry (within 15 days)
            expiry_date = (today + timedelta(days=random.randint(2, 14))).strftime("%Y-%m-%d")
        else:
            expiry_date = (today + timedelta(days=random.randint(30, 300))).strftime("%Y-%m-%d")

        cursor.execute(
            """
            INSERT INTO products
                (name, category, unit_price, stock_qty, reorder_level, expiry_date, supplier_id)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (name, category, price, stock_qty, reorder_level, expiry_date, supplier_ids[sup_idx]),
        )

    products = cursor.execute(
        "SELECT product_id, unit_price FROM products"
    ).fetchall()

    # 4. Seed 550 sales over the last 120 days
    # Exclude the last 3 products from sales so "slow-moving items" appear in reports
    active_products = products[:-3]

    for _ in range(num_sales):
        days_ago = random.randint(0, 120)
        sale_dt = today - timedelta(
            days=days_ago,
            hours=random.randint(8, 21),
            minutes=random.randint(0, 59),
            seconds=random.randint(0, 59),
        )
        sale_date = sale_dt.strftime("%Y-%m-%d")
        sale_time = sale_dt.strftime("%H:%M:%S")
        cashier_id = random.choice(user_ids)

        chosen_items = random.sample(active_products, k=random.randint(1, 5))
        subtotal = 0.0
        line_items = []
        for prod in chosen_items:
            qty = random.randint(1, 4)
            price = prod["unit_price"]
            subtotal += qty * price
            line_items.append((prod["product_id"], qty, price))

        discount = round(subtotal * random.choice([0, 0, 0, 0.05, 0.10]), 2)
        total_amount = round(subtotal - discount, 2)

        cursor.execute(
            """
            INSERT INTO sales (sale_date, sale_time, user_id, discount, total_amount)
            VALUES (?, ?, ?, ?, ?)
            """,
            (sale_date, sale_time, cashier_id, discount, total_amount),
        )
        sale_id = cursor.lastrowid

        cursor.executemany(
            """
            INSERT INTO sale_items (sale_id, product_id, quantity, price)
            VALUES (?, ?, ?, ?)
            """,
            [(sale_id, pid, qty, price) for pid, qty, price in line_items],
        )

    conn.commit()
    conn.close()
    print(f"Seeded {len(CATALOG)} products and {num_sales} sales successfully.")


if __name__ == "__main__":
    seed_database()