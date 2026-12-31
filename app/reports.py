import base64
import io
from datetime import datetime, timedelta
import matplotlib
matplotlib.use("Agg")  # Non-interactive backend for web servers
import matplotlib.pyplot as plt
import pandas as pd
from app.database import get_db_connection


def _fig_to_base64(fig):
    buf = io.BytesIO()
    fig.tight_layout()
    fig.savefig(buf, format="png", dpi=110)
    plt.close(fig)
    buf.seek(0)
    return base64.b64encode(buf.getvalue()).decode("utf-8")


def generate_report_data(start_date=None, end_date=None, metric="revenue", db_path=None):
    """
    Compute KPIs, reports, alerts, and base64 matplotlib charts.
    metric: 'revenue' or 'quantity'
    """
    conn = get_db_connection(db_path)

    sales_df = pd.read_sql_query("SELECT * FROM sales", conn)
    items_df = pd.read_sql_query(
        """
        SELECT si.sale_id, si.product_id, si.quantity, si.price,
               (si.quantity * si.price) AS line_total,
               p.name AS product_name, p.category,
               s.sale_date
        FROM sale_items si
        JOIN products p ON si.product_id = p.product_id
        JOIN sales s ON si.sale_id = s.sale_id
        """,
        conn,
    )
    products_df = pd.read_sql_query("SELECT * FROM products", conn)
    conn.close()

    # Apply date range filter if provided
    if not sales_df.empty:
        sales_df["sale_date"] = pd.to_datetime(sales_df["sale_date"])
        items_df["sale_date"] = pd.to_datetime(items_df["sale_date"])
        if start_date:
            sd = pd.to_datetime(start_date)
            sales_df = sales_df[sales_df["sale_date"] >= sd]
            items_df = items_df[items_df["sale_date"] >= sd]
        if end_date:
            ed = pd.to_datetime(end_date)
            sales_df = sales_df[sales_df["sale_date"] <= ed]
            items_df = items_df[items_df["sale_date"] <= ed]

    # --- Alerts (from current inventory) ---
    low_stock_df = products_df[products_df["stock_qty"] <= products_df["reorder_level"]].copy()
    low_stock_items = low_stock_df.sort_values("stock_qty").to_dict("records")

    today = datetime.today().date()
    in_15_days = today + timedelta(days=15)
    expiring_items = []
    if not products_df.empty:
        exp_df = products_df.dropna(subset=["expiry_date"]).copy()
        exp_df["exp_dt"] = pd.to_datetime(exp_df["expiry_date"], errors="coerce").dt.date
        exp_df = exp_df[(exp_df["exp_dt"] >= today) & (exp_df["exp_dt"] <= in_15_days)]
        expiring_items = exp_df.sort_values("exp_dt").to_dict("records")

    # --- Slow-moving products (no sales in last 30 days) ---
    cutoff_30 = pd.Timestamp(today - timedelta(days=30))
    if not items_df.empty:
        recent_pids = set(items_df[items_df["sale_date"] >= cutoff_30]["product_id"].unique())
    else:
        recent_pids = set()
    slow_moving = products_df[~products_df["product_id"].isin(recent_pids)][
        ["product_id", "name", "category", "stock_qty"]
    ].to_dict("records")

    # --- KPIs ---
    total_revenue = float(sales_df["total_amount"].sum()) if not sales_df.empty else 0.0
    total_bills = int(len(sales_df))
    avg_bill_value = (total_revenue / total_bills) if total_bills > 0 else 0.0
    total_units_sold = int(items_df["quantity"].sum()) if not items_df.empty else 0
    total_stock = int(products_df["stock_qty"].sum()) if not products_df.empty else 0
    stock_turnover = (total_units_sold / total_stock) if total_stock > 0 else 0.0

    # --- Daily & Monthly Revenue ---
    daily_sales = []
    monthly_sales = []
    top_products = []
    category_share = []
    top_category_name = "—"
    top_category_pct = 0.0

    charts = {"daily": None, "top_products": None, "category": None}

    if not sales_df.empty:
        daily_df = (
            sales_df.groupby(sales_df["sale_date"].dt.strftime("%Y-%m-%d"))
            .agg(revenue=("total_amount", "sum"), bills=("sale_id", "count"))
            .reset_index()
            .rename(columns={"sale_date": "date"})
            .sort_values("date")
        )
        daily_sales = daily_df.to_dict("records")

        monthly_df = (
            sales_df.groupby(sales_df["sale_date"].dt.strftime("%Y-%m"))
            .agg(revenue=("total_amount", "sum"), bills=("sale_id", "count"))
            .reset_index()
            .rename(columns={"sale_date": "month"})
            .sort_values("month")
        )
        monthly_sales = monthly_df.to_dict("records")

        # Daily / Monthly trend chart (show last 30 days for readability)
        plot_daily = daily_df.tail(30)
        fig, ax = plt.subplots(figsize=(7, 3.2))
        y_col = "revenue" if metric == "revenue" else "bills"
        ax.plot(plot_daily["date"], plot_daily[y_col], marker="o", color="#198754", linewidth=2)
        ax.set_title(f"Daily Sales Trend ({'Revenue ₹' if metric == 'revenue' else 'Bills Count'})")
        ax.tick_params(axis="x", rotation=45, labelsize=7)
        ax.grid(alpha=0.3)
        charts["daily"] = _fig_to_base64(fig)

    if not items_df.empty:
        val_col = "revenue" if metric == "revenue" else "quantity"
        label = "Revenue (₹)" if metric == "revenue" else "Units Sold"

        top_df = (
            items_df.groupby("product_name")
            .agg(revenue=("line_total", "sum"), quantity=("quantity", "sum"))
            .reset_index()
            .sort_values(val_col, ascending=False)
            .head(10)
        )
        top_products = top_df.to_dict("records")

        fig, ax = plt.subplots(figsize=(7, 3.6))
        ax.barh(top_df["product_name"][::-1], top_df[val_col][::-1], color="#198754")
        ax.set_title(f"Top 10 Products by {label}")
        ax.set_xlabel(label)
        charts["top_products"] = _fig_to_base64(fig)

        cat_df = (
            items_df.groupby("category")
            .agg(revenue=("line_total", "sum"), quantity=("quantity", "sum"))
            .reset_index()
            .sort_values(val_col, ascending=False)
        )
        total_val = float(cat_df[val_col].sum())
        cat_df["share_pct"] = (cat_df[val_col] / total_val * 100.0) if total_val > 0 else 0.0
        category_share = cat_df.to_dict("records")

        if not cat_df.empty:
            top_category_name = cat_df.iloc[0]["category"]
            top_category_pct = float(cat_df.iloc[0]["share_pct"])

        fig, ax = plt.subplots(figsize=(5, 3.6))
        ax.pie(cat_df[val_col], labels=cat_df["category"], autopct="%1.1f%%", startangle=140)
        ax.set_title(f"Category Share ({label})")
        charts["category"] = _fig_to_base64(fig)

    return {
        "kpis": {
            "total_revenue": total_revenue,
            "total_bills": total_bills,
            "avg_bill_value": avg_bill_value,
            "stock_turnover": stock_turnover,
            "low_stock_count": len(low_stock_items),
            "top_category_name": top_category_name,
            "top_category_pct": top_category_pct,
        },
        "daily_sales": daily_sales,
        "monthly_sales": monthly_sales,
        "top_products": top_products,
        "category_share": category_share,
        "low_stock_items": low_stock_items,
        "expiring_items": expiring_items,
        "slow_moving": slow_moving,
        "charts": charts,
    }