"""
=================================================================
RETAIL WAREHOUSE MANAGEMENT SYSTEM
Full ETL Pipeline — Kaggle "Online Retail II" Dataset
MySQL Only — No SQLite
=================================================================
Dataset : https://www.kaggle.com/datasets/mashlyn/online-retail-ii-uci
File    : online_retail_II.csv  (~90 MB, ~1,067,371 rows)

BEFORE RUNNING:
  1. pip install pandas openpyxl numpy mysql-connector-python sqlalchemy
  2. Open MySQL Workbench → run mysql_schema.sql  (creates DB + all tables)
  3. Put online_retail_II.csv in the SAME folder as this script
  4. Set your MySQL password in the CONFIG block below
  5. python etl_pipeline.py
=================================================================
"""

import pandas as pd
import numpy as np
import os
import sys
import time
from sqlalchemy import create_engine, text

# ─────────────────────────────────────────────────────────────
#  ★  ONLY CHANGE THESE  ★
# ─────────────────────────────────────────────────────────────
MYSQL_USER     = "root"
MYSQL_PASSWORD = "Um10891283@"        # ← your MySQL root password
MYSQL_HOST     = "localhost"
MYSQL_PORT     = 3306
MYSQL_DATABASE = "retail_warehouse_db" # must already exist (run mysql_schema.sql first)

RAW_FILE       = "Projects/datasets/online_retail_II.csv"
# ─────────────────────────────────────────────────────────────

# Build connection URL — handles empty passwords safely
from urllib.parse import quote_plus
_pw = quote_plus(MYSQL_PASSWORD)   # encodes special characters in password
DB_URL = (
    f"mysql+mysqlconnector://{MYSQL_USER}:{_pw}"
    f"@{MYSQL_HOST}:{MYSQL_PORT}/{MYSQL_DATABASE}?charset=utf8mb4"
)


# ═══════════════════════════════════════════════════════════════
# UTILITY
# ═══════════════════════════════════════════════════════════════
def log(msg):
    print(msg)

def section(title):
    print(f"\n{'═'*65}")
    print(f"  {title}")
    print(f"{'═'*65}")

def load_table_mysql(df, table_name, engine, chunk_size=50_000):
    total = len(df)
    log(f"\n  → Inserting [{table_name}]  ({total:,} rows)")
    for i in range(0, total, chunk_size):
        chunk = df.iloc[i : i + chunk_size]
        chunk.to_sql(
            name      = table_name,
            con       = engine,
            if_exists = "append",
            index     = False,
            method    = "multi",
        )
        done = min(i + chunk_size, total)
        print(f"\r     {int(done/total*100):>3}%  ({done:,}/{total:,})", end="", flush=True)
    print(f"\r     ✅  {table_name}: {total:,} rows inserted{' '*20}")


# ═══════════════════════════════════════════════════════════════
# STEP 1 — EXTRACT
# ═══════════════════════════════════════════════════════════════
section("STEP 1 — EXTRACT  :  Load Raw Kaggle CSV")

# Auto-detect CSV or Excel — whichever was downloaded by download_dataset.py
CSV_FILE  = "Projects/datasets/online_retail_II.csv"
XLSX_FILE = "online_retail_II.xlsx"

if os.path.exists(CSV_FILE):
    RAW_FILE = CSV_FILE
elif os.path.exists(XLSX_FILE):
    RAW_FILE = XLSX_FILE
else:
    print(f"\n  ❌  No dataset file found in this folder.")
    print(f"      Expected: {CSV_FILE}  or  {XLSX_FILE}")
    print(f"      Run download_dataset.py first.")
    sys.exit(1)

log(f"  Loading {RAW_FILE}  (may take 20–40 s for ~1 M rows)…")
t0 = time.time()

if RAW_FILE.endswith(".csv"):
    # CSV version — single file, no sheets
    df_raw = pd.read_csv(
        RAW_FILE,
        encoding = "utf-8",
        dtype = {
            "Invoice"    : str,
            "StockCode"  : str,
            "Customer ID": str,
        },
    )
else:
    # Excel version — has 2 sheets (2009-2010 and 2010-2011), merge both
    df_raw = pd.read_excel(
        RAW_FILE,
        sheet_name = None,
        dtype = {
            "Invoice"    : str,
            "StockCode"  : str,
            "Customer ID": str,
        },
    )
    df_raw = pd.concat(df_raw.values(), ignore_index=True)

log(f"  ✅  Loaded {len(df_raw):,} rows in {time.time()-t0:.1f}s")
log(f"      Columns : {list(df_raw.columns)}")
log(f"      Dates   : {df_raw['InvoiceDate'].min()}  →  {df_raw['InvoiceDate'].max()}")

log("\n  📋  Raw sample (5 rows):")
print(df_raw.head(5).to_string(index=False))

log("\n  🔍  Data Quality Audit:")
log(f"      Total rows             : {len(df_raw):>10,}")
log(f"      Null Customer ID       : {df_raw['Customer ID'].isna().sum():>10,}  ← guest checkouts")
log(f"      Null Description       : {df_raw['Description'].isna().sum():>10,}")
log(f"      Cancelled invoices (C) : {df_raw['Invoice'].str.startswith('C',na=False).sum():>10,}")
log(f"      Negative quantity      : {(df_raw['Quantity']<0).sum():>10,}  ← returns")
log(f"      Zero price             : {(df_raw['Price']==0).sum():>10,}  ← samples/free")
log(f"      Unique StockCodes      : {df_raw['StockCode'].nunique():>10,}")
log(f"      Unique Customers       : {df_raw['Customer ID'].nunique():>10,}")
log(f"      Unique Countries       : {df_raw['Country'].nunique():>10,}")


# ═══════════════════════════════════════════════════════════════
# STEP 2 — TRANSFORM
# ═══════════════════════════════════════════════════════════════
section("STEP 2 — TRANSFORM  :  Clean & Normalize")

# T1 — Split cancellations
log("  [T1] Separating cancellations…")
df_cancelled = df_raw[df_raw["Invoice"].str.startswith("C", na=False)].copy()
df_main      = df_raw[~df_raw["Invoice"].str.startswith("C", na=False)].copy()
log(f"       Normal rows       : {len(df_main):>9,}")
log(f"       Cancellation rows : {len(df_cancelled):>9,}")

# T2 — Drop unusable rows
log("  [T2] Dropping unusable rows…")
before = len(df_main)
df_main = df_main[df_main["Description"].notna()]
df_main = df_main[df_main["Quantity"] > 0]
df_main = df_main[df_main["Price"] > 0]
log(f"       Removed {before - len(df_main):,}  →  {len(df_main):,} remaining")

# T3 — Fix types & formats
log("  [T3] Fixing types and formats…")
df_main["StockCode"]   = df_main["StockCode"].str.strip().str.upper()
df_main["Description"] = df_main["Description"].str.strip().str.title()
df_main["Customer ID"] = df_main["Customer ID"].fillna("GUEST").apply(
    lambda x: f"CUST{int(float(x))}" if x != "GUEST" else "GUEST"
)
df_main["InvoiceDate"]  = pd.to_datetime(df_main["InvoiceDate"])
df_main["invoice_date"] = df_main["InvoiceDate"].dt.strftime("%Y-%m-%d")
df_main["Price"]        = df_main["Price"].round(2)
df_main["Quantity"]     = df_main["Quantity"].astype(int)
log("       Done ✓")

# T4 — Remove non-product StockCodes
log("  [T4] Removing non-product StockCodes…")
NON_PRODUCT = {"POST","D","M","BANK CHARGES","PADS","DOT","CRUK","C2","AMAZONFEE","S","GIFT"}
before = len(df_main)
df_main = df_main[~df_main["StockCode"].isin(NON_PRODUCT)]
df_main = df_main[df_main["StockCode"].str.match(r"^[A-Z0-9]+$", na=False)]
log(f"       Removed {before - len(df_main):,}  →  {len(df_main):,} remaining")

# T5 — Derive new columns
log("  [T5] Deriving new columns…")
df_main["total_amount"] = (df_main["Quantity"] * df_main["Price"]).round(2)
df_main["order_size"] = pd.cut(
    df_main["Quantity"],
    bins=[0, 5, 20, 100, float("inf")],
    labels=["Small (1-5)", "Medium (6-20)", "Large (21-100)", "Bulk (100+)"],
).astype(str)
log("       Added: total_amount, order_size ✓")

# T6 — Products dimension
log("  [T6] Building PRODUCTS dimension…")

def infer_category(name):
    n = str(name).lower()
    if any(k in n for k in ["christmas","xmas","santa","reindeer","advent"]): return "Seasonal"
    if any(k in n for k in ["bag","handbag","purse","tote","satchel"]):       return "Bags & Accessories"
    if any(k in n for k in ["candle","holder","lantern","light","lamp"]):     return "Lighting & Candles"
    if any(k in n for k in ["mug","cup","plate","bowl","jar","bottle","glass"]): return "Kitchen & Dining"
    if any(k in n for k in ["frame","picture","clock","mirror","sign"]):      return "Home Decor"
    if any(k in n for k in ["card","wrap","ribbon","tag","gift","sticker"]):  return "Gift & Stationery"
    if any(k in n for k in ["bunting","banner","garland","paper","balloon"]): return "Party & Decorations"
    if any(k in n for k in ["tin","box","storage","basket","rack","chest"]):  return "Storage"
    if any(k in n for k in ["necklace","ring","earring","bracelet","jewel"]): return "Jewellery"
    if any(k in n for k in ["toy","game","puzzle","doll","play"]):            return "Toys & Games"
    return "General"

df_products = (
    df_main.groupby("StockCode")["Description"]
    .agg(lambda x: x.value_counts().index[0])
    .reset_index()
    .rename(columns={"StockCode": "product_code", "Description": "product_name"})
)
df_products["unit_price"] = df_products["product_code"].map(
    df_main.groupby("StockCode")["Price"].median().round(2)
)
df_products["category"] = df_products["product_name"].apply(infer_category)
log(f"       {len(df_products):,} unique products")

# T7 — Customers dimension
log("  [T7] Building CUSTOMERS dimension…")
df_customers = (
    df_main[df_main["Customer ID"] != "GUEST"]
    .groupby("Customer ID")
    .agg(
        country        = ("Country",      lambda x: x.value_counts().index[0]),
        first_purchase = ("invoice_date", "min"),
        last_purchase  = ("invoice_date", "max"),
        total_orders   = ("Invoice",      "nunique"),
        total_spent    = ("total_amount", "sum"),
    )
    .reset_index()
    .rename(columns={"Customer ID": "customer_id"})
)
df_customers["total_spent"] = df_customers["total_spent"].round(2)
df_customers["customer_segment"] = pd.cut(
    df_customers["total_spent"],
    bins=[0, 500, 2000, 10000, float("inf")],
    labels=["Bronze", "Silver", "Gold", "Platinum"],
).astype(str)
log(f"       {len(df_customers):,} customers")

# T8 — Warehouses dimension
log("  [T8] Building WAREHOUSES dimension…")
ZONE_MAP = {
    "United Kingdom":"WH-UK",   "EIRE":"WH-UK",
    "Germany":"WH-EU-WEST",     "France":"WH-EU-WEST",
    "Netherlands":"WH-EU-WEST", "Belgium":"WH-EU-WEST",  "Switzerland":"WH-EU-WEST",
    "Spain":"WH-EU-SOUTH",      "Italy":"WH-EU-SOUTH",   "Portugal":"WH-EU-SOUTH",
    "Sweden":"WH-EU-NORTH",     "Norway":"WH-EU-NORTH",  "Denmark":"WH-EU-NORTH",
    "Poland":"WH-EU-EAST",      "Czech Republic":"WH-EU-EAST",
    "Australia":"WH-APAC",      "Japan":"WH-APAC",       "Singapore":"WH-APAC",
    "USA":"WH-AMERICAS",        "Canada":"WH-AMERICAS",
}
df_main["warehouse_id"] = df_main["Country"].map(ZONE_MAP).fillna("WH-OTHER")

df_warehouses = pd.DataFrame([
    {"warehouse_id":"WH-UK",       "warehouse_name":"UK Main Warehouse",          "region":"United Kingdom"},
    {"warehouse_id":"WH-EU-WEST",  "warehouse_name":"Western Europe Hub",         "region":"EU West"},
    {"warehouse_id":"WH-EU-SOUTH", "warehouse_name":"Southern Europe Hub",        "region":"EU South"},
    {"warehouse_id":"WH-EU-NORTH", "warehouse_name":"Northern Europe Hub",        "region":"EU North"},
    {"warehouse_id":"WH-EU-EAST",  "warehouse_name":"Eastern Europe Hub",         "region":"EU East"},
    {"warehouse_id":"WH-APAC",     "warehouse_name":"Asia Pacific Hub",           "region":"APAC"},
    {"warehouse_id":"WH-AMERICAS", "warehouse_name":"Americas Hub",               "region":"Americas"},
    {"warehouse_id":"WH-OTHER",    "warehouse_name":"International Overflow Hub", "region":"Other"},
])
log(f"       {len(df_warehouses)} warehouse zones")

# T9 — Orders fact table
log("  [T9] Building ORDERS fact table…")
df_orders = df_main[[
    "Invoice","Customer ID","StockCode","warehouse_id",
    "Quantity","Price","total_amount","invoice_date","order_size"
]].rename(columns={
    "Invoice"     : "invoice_id",
    "Customer ID" : "customer_id",
    "StockCode"   : "product_code",
    "Quantity"    : "quantity",
    "Price"       : "unit_price",
    "invoice_date": "order_date",
    "order_size"  : "order_size_category",
})
log(f"       {len(df_orders):,} order line-items")

# T10 — Inventory snapshot
log("  [T10] Building INVENTORY snapshot…")
np.random.seed(42)
inv = (
    df_main.groupby(["StockCode","warehouse_id"])
    .agg(
        total_units_sold = ("Quantity",      "sum"),
        last_order_date  = ("invoice_date",  "max"),
    )
    .reset_index()
    .rename(columns={"StockCode": "product_code"})
)
inv["stock_quantity"] = (inv["total_units_sold"] * np.random.uniform(0.05, 0.55, len(inv))).astype(int)
inv["reorder_level"]  = (inv["total_units_sold"] / 24 * 0.25).clip(lower=10).astype(int)
inv["stock_status"]   = inv.apply(
    lambda r: "Out of Stock" if r.stock_quantity == 0
              else "Low Stock" if r.stock_quantity <= r.reorder_level
              else "In Stock", axis=1
)
inv["inventory_id"] = ["INV" + str(i).zfill(7) for i in range(1, len(inv)+1)]
df_inventory = inv[["inventory_id","product_code","warehouse_id",
                     "stock_quantity","reorder_level","stock_status",
                     "total_units_sold","last_order_date"]]
log(f"       {len(df_inventory):,} inventory rows")

# T11 — Cancellations
log("  [T11] Building CANCELLATIONS table…")
df_can = df_cancelled[[
    "Invoice","StockCode","Description","Quantity",
    "InvoiceDate","Price","Customer ID","Country"
]].copy()
df_can.columns = ["invoice_id","product_code","description","quantity",
                  "cancelled_date","unit_price","customer_id","country"]
df_can["quantity"]       = df_can["quantity"].abs()
df_can["cancelled_date"] = pd.to_datetime(df_can["cancelled_date"]).dt.strftime("%Y-%m-%d")
df_can["refund_amount"]  = (df_can["quantity"] * df_can["unit_price"]).round(2)
df_can["customer_id"]    = df_can["customer_id"].fillna("GUEST").apply(
    lambda x: f"CUST{int(float(x))}" if x != "GUEST" else "GUEST"
)
log(f"       {len(df_can):,} cancellation records")

log(f"\n  {'─'*55}")
log(f"  {'Table':<22} {'Rows':>12}")
log(f"  {'─'*55}")
for name, df in [("warehouses",df_warehouses),("products",df_products),
                 ("customers",df_customers),("inventory",df_inventory),
                 ("orders",df_orders),("cancellations",df_can)]:
    log(f"  {name:<22} {len(df):>12,}")
log(f"  {'─'*55}")


# ═══════════════════════════════════════════════════════════════
# STEP 3 — LOAD  (MySQL only)
# ═══════════════════════════════════════════════════════════════
section("STEP 3 — LOAD  :  Insert into MySQL")

log("  Connecting to MySQL…")
log(f"      Host     : {MYSQL_HOST}:{MYSQL_PORT}")
log(f"      User     : {MYSQL_USER}")
log(f"      Database : {MYSQL_DATABASE}")
log(f"      Password : {'(empty)' if not MYSQL_PASSWORD else '(set)'}")
try:
    engine = create_engine(DB_URL, echo=False)
    with engine.connect() as c:
        c.execute(text("SELECT 1"))
    log(f"  ✅  Connected → {MYSQL_DATABASE}  on  {MYSQL_HOST}:{MYSQL_PORT}")
except Exception as e:
    print(f"\n  ❌  MySQL connection failed.")
    print(f"      Error : {e}")
    print(f"\n  Common causes:")
    print(f"    1. Wrong password  → set MYSQL_PASSWORD correctly at the top of this file")
    print(f"    2. No password set → set MYSQL_PASSWORD = \"\"  (empty string)")
    print(f"    3. MySQL not running → open MySQL Workbench and check the connection")
    print(f"    4. Schema not run → run mysql_schema.sql in Workbench first")
    sys.exit(1)

# Insert in FK-safe order (dimensions first, then facts)
load_table_mysql(df_warehouses, "warehouses",    engine, chunk_size=20)
load_table_mysql(df_products,   "products",      engine, chunk_size=5_000)
load_table_mysql(df_customers,  "customers",     engine, chunk_size=5_000)
load_table_mysql(df_inventory,  "inventory",     engine, chunk_size=10_000)
load_table_mysql(df_orders,     "orders",        engine, chunk_size=50_000)
load_table_mysql(df_can,        "cancellations", engine, chunk_size=10_000)


# ═══════════════════════════════════════════════════════════════
# STEP 4 — VERIFY
# ═══════════════════════════════════════════════════════════════
section("STEP 4 — VERIFY  :  Business Analytics")

QUERIES = {
    "Top 10 Products by Revenue": """
        SELECT p.product_name, p.category,
               FORMAT(SUM(o.quantity),0)                    AS units_sold,
               CONCAT('£',FORMAT(SUM(o.total_amount),2))    AS revenue
        FROM orders o JOIN products p ON p.product_code = o.product_code
        GROUP BY p.product_code, p.product_name, p.category
        ORDER BY SUM(o.total_amount) DESC LIMIT 10
    """,
    "Revenue by Warehouse Zone": """
        SELECT w.warehouse_name, w.region,
               FORMAT(COUNT(DISTINCT o.invoice_id),0)       AS invoices,
               CONCAT('£',FORMAT(SUM(o.total_amount),2))    AS revenue
        FROM orders o JOIN warehouses w ON w.warehouse_id = o.warehouse_id
        GROUP BY w.warehouse_id, w.warehouse_name, w.region
        ORDER BY SUM(o.total_amount) DESC
    """,
    "Inventory Stock Health": """
        SELECT warehouse_name, region,
               total_products, in_stock, low_stock, out_of_stock
        FROM vw_warehouse_stock_health ORDER BY total_products DESC
    """,
    "Customer Segment Distribution": """
        SELECT customer_segment,
               FORMAT(COUNT(*),0)                           AS customers,
               CONCAT('£',FORMAT(AVG(total_spent),2))      AS avg_spend,
               CONCAT('£',FORMAT(SUM(total_spent),2))      AS total_revenue
        FROM customers GROUP BY customer_segment
        ORDER BY SUM(total_spent) DESC
    """,
    "Monthly Revenue Trend": """
        SELECT month, invoices,
               CONCAT('£',FORMAT(revenue,2)) AS revenue
        FROM vw_monthly_revenue
    """,
    "Category Breakdown": """
        SELECT category, FORMAT(product_count,0) AS products,
               FORMAT(total_units_sold,0)        AS units_sold,
               CONCAT('£',FORMAT(total_revenue,2)) AS revenue
        FROM vw_category_summary ORDER BY total_revenue DESC
    """,
}

with engine.connect() as conn_v:
    for title, sql in QUERIES.items():
        print(f"\n  📊  {title}")
        print(f"  {'─'*60}")
        try:
            df_r = pd.read_sql(text(sql), conn_v)
            print(df_r.to_string(index=False))
        except Exception as e:
            print(f"     ⚠  {e}")

section("PIPELINE COMPLETE ✅")
log(f"  Database : {MYSQL_DATABASE}  on  {MYSQL_HOST}")
log(f"  Rows loaded:")
log(f"    warehouses    {len(df_warehouses):>8}")
log(f"    products      {len(df_products):>8,}")
log(f"    customers     {len(df_customers):>8,}")
log(f"    inventory     {len(df_inventory):>8,}")
log(f"    orders        {len(df_orders):>8,}")
log(f"    cancellations {len(df_can):>8,}")
log(f"\n  Open Workbench and try:")
log(f"    USE {MYSQL_DATABASE};")
log(f"    SELECT * FROM vw_monthly_revenue;")
log(f"    CALL sp_reorder_report();")
log(f"    CALL sp_customer_summary('CUST12583');")