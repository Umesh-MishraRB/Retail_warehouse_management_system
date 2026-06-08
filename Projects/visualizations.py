"""
=================================================================
RETAIL WAREHOUSE — COMPLETE VISUALIZATION SUITE
=================================================================
Pulls data directly from MySQL and generates 20+ charts:

  Section A — Business Analytics (6 charts)
  Section B — Customer Analysis  (4 charts)
  Section C — Inventory & Warehouse (4 charts)
  Section D — Outlier Detection  (3 charts)
  Section E — Correlation Analysis (3 charts)

OUTPUT: retail_warehouse_visualizations.png  (all charts in one file)
        + individual PNGs for each section

Run: python visualizations.py
=================================================================
"""

import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
import matplotlib.gridspec as gridspec
import matplotlib.patches as mpatches
from matplotlib.ticker import FuncFormatter
import seaborn as sns
from scipy import stats
import warnings
import os
import sys

warnings.filterwarnings("ignore")

# ─────────────────────────────────────────────────────────────
#  ★  SET YOUR MYSQL PASSWORD HERE  ★
# ─────────────────────────────────────────────────────────────
MYSQL_USER     = "root"
MYSQL_PASSWORD = "Um10891283@"
MYSQL_HOST     = "localhost"
MYSQL_PORT     = 3306
MYSQL_DATABASE = "retail_warehouse_db"
# ─────────────────────────────────────────────────────────────

OUTPUT_DIR = "charts"
os.makedirs(OUTPUT_DIR, exist_ok=True)

# ═══════════════════════════════════════════════════════════════
# CONNECT & LOAD DATA FROM MYSQL
# ═══════════════════════════════════════════════════════════════
print("Connecting to MySQL and loading data...")

try:
    from urllib.parse import quote_plus
    from sqlalchemy import create_engine, text
    pw  = quote_plus(MYSQL_PASSWORD)
    url = f"mysql+mysqlconnector://{MYSQL_USER}:{pw}@{MYSQL_HOST}:{MYSQL_PORT}/{MYSQL_DATABASE}?charset=utf8mb4"
    engine = create_engine(url, echo=False)
    with engine.connect() as c:
        c.execute(text("SELECT 1"))
    print("✅ Connected to MySQL")
except Exception as e:
    print(f"❌ MySQL connection failed: {e}")
    sys.exit(1)

def sql(query):
    with engine.connect() as c:
        return pd.read_sql(text(query), c)

# Load all tables
print("Loading tables...")
orders        = sql("SELECT * FROM orders")
products      = sql("SELECT * FROM products")
customers     = sql("SELECT * FROM customers")
inventory     = sql("SELECT * FROM inventory")
warehouses    = sql("SELECT * FROM warehouses")
cancellations = sql("SELECT * FROM cancellations")

orders["order_date"]    = pd.to_datetime(orders["order_date"])
orders["month"]         = orders["order_date"].dt.to_period("M").astype(str)
orders["year"]          = orders["order_date"].dt.year
orders["day_of_week"]   = orders["order_date"].dt.day_name()
orders["hour"]          = orders["order_date"].dt.hour if "hour" in orders.columns else 0
orders["week"]          = orders["order_date"].dt.isocalendar().week.astype(int)

cancellations["cancelled_date"] = pd.to_datetime(cancellations["cancelled_date"], errors="coerce")

# Merge orders with products for richer analysis
orders_prod = orders.merge(products[["product_code","product_name","category"]], on="product_code", how="left")
orders_cust = orders.merge(customers[["customer_id","country","customer_segment"]], on="customer_id", how="left")

print(f"  orders:        {len(orders):,} rows")
print(f"  products:      {len(products):,} rows")
print(f"  customers:     {len(customers):,} rows")
print(f"  inventory:     {len(inventory):,} rows")
print(f"  cancellations: {len(cancellations):,} rows")


# ═══════════════════════════════════════════════════════════════
# GLOBAL STYLE
# ═══════════════════════════════════════════════════════════════
PALETTE   = ["#0A2342","#2D6A4F","#E63946","#F4A261","#457B9D","#A8DADC","#1D3557","#E9C46A"]
ACCENT    = "#E63946"
DARK      = "#0A2342"
GREEN     = "#2D6A4F"
LIGHT_BG  = "#F8F9FA"

plt.rcParams.update({
    "figure.facecolor" : LIGHT_BG,
    "axes.facecolor"   : "white",
    "axes.spines.top"  : False,
    "axes.spines.right": False,
    "axes.grid"        : True,
    "axes.grid.axis"   : "y",
    "grid.alpha"       : 0.3,
    "grid.linestyle"   : "--",
    "font.family"      : "DejaVu Sans",
    "font.size"        : 10,
    "axes.titlesize"   : 13,
    "axes.titleweight" : "bold",
    "axes.labelsize"   : 10,
})

def currency(x, pos):
    return f"£{x:,.0f}"

def thousands(x, pos):
    return f"{x:,.0f}"

def save_section(fig, name):
    path = os.path.join(OUTPUT_DIR, f"{name}.png")
    fig.savefig(path, dpi=150, bbox_inches="tight", facecolor=LIGHT_BG)
    print(f"  Saved → {path}")


# ═══════════════════════════════════════════════════════════════
# SECTION A — BUSINESS ANALYTICS  (6 charts)
# ═══════════════════════════════════════════════════════════════
print("\n[A] Business Analytics charts...")
fig_a, axes = plt.subplots(3, 2, figsize=(18, 18))
fig_a.suptitle("RETAIL WAREHOUSE — Business Analytics", fontsize=18, fontweight="bold",
               color=DARK, y=1.01)
fig_a.patch.set_facecolor(LIGHT_BG)

# A1 — Monthly Revenue Trend
ax = axes[0, 0]
monthly = orders.groupby("month").agg(revenue=("total_amount","sum")).reset_index()
monthly["revenue_m"] = monthly["revenue"] / 1e6
ax.fill_between(range(len(monthly)), monthly["revenue_m"], alpha=0.2, color=DARK)
ax.plot(range(len(monthly)), monthly["revenue_m"], color=DARK, linewidth=2.5, marker="o", markersize=4)
ax.set_xticks(range(0, len(monthly), 2))
ax.set_xticklabels(monthly["month"][::2], rotation=45, ha="right", fontsize=8)
ax.set_title("A1 · Monthly Revenue Trend")
ax.set_ylabel("Revenue (£ millions)")
ax.yaxis.set_major_formatter(FuncFormatter(lambda x, _: f"£{x:.1f}M"))
# Annotate peak
peak_idx = monthly["revenue_m"].idxmax()
ax.annotate(f"Peak\n£{monthly['revenue_m'][peak_idx]:.2f}M",
            xy=(peak_idx, monthly["revenue_m"][peak_idx]),
            xytext=(peak_idx - 2, monthly["revenue_m"][peak_idx] + 0.05),
            arrowprops=dict(arrowstyle="->", color=ACCENT),
            color=ACCENT, fontsize=9, fontweight="bold")

# A2 — Revenue by Category
ax = axes[0, 1]
cat_rev = orders_prod.groupby("category")["total_amount"].sum().sort_values(ascending=True)
colors_bar = [PALETTE[i % len(PALETTE)] for i in range(len(cat_rev))]
bars = ax.barh(cat_rev.index, cat_rev.values / 1e3, color=colors_bar, edgecolor="white", linewidth=0.5)
for bar, val in zip(bars, cat_rev.values):
    ax.text(bar.get_width() + 1, bar.get_y() + bar.get_height()/2,
            f"£{val/1e3:.0f}K", va="center", fontsize=8)
ax.set_title("A2 · Revenue by Product Category")
ax.set_xlabel("Revenue (£ thousands)")
ax.xaxis.set_major_formatter(FuncFormatter(lambda x, _: f"£{x:.0f}K"))

# A3 — Top 15 Products by Revenue
ax = axes[1, 0]
top_prod = orders_prod.groupby("product_name")["total_amount"].sum().nlargest(15).sort_values()
ax.barh(range(len(top_prod)), top_prod.values / 1e3, color=DARK, alpha=0.85)
ax.set_yticks(range(len(top_prod)))
ax.set_yticklabels([n[:35] + "…" if len(n) > 35 else n for n in top_prod.index], fontsize=7.5)
ax.set_title("A3 · Top 15 Products by Revenue")
ax.set_xlabel("Revenue (£ thousands)")

# A4 — Orders by Day of Week
ax = axes[1, 1]
dow_order = ["Monday","Tuesday","Wednesday","Thursday","Friday","Saturday","Sunday"]
dow = orders.groupby("day_of_week").agg(
    revenue=("total_amount","sum"),
    orders=("invoice_id","nunique")
).reindex(dow_order)
x = range(len(dow))
color_dow = [ACCENT if d in ["Saturday","Sunday"] else DARK for d in dow.index]
ax.bar(x, dow["revenue"] / 1e3, color=color_dow, edgecolor="white")
ax.set_xticks(x)
ax.set_xticklabels(dow.index, rotation=30, ha="right")
ax.set_title("A4 · Revenue by Day of Week")
ax.set_ylabel("Revenue (£ thousands)")
weekend_patch = mpatches.Patch(color=ACCENT, label="Weekend")
weekday_patch = mpatches.Patch(color=DARK,   label="Weekday")
ax.legend(handles=[weekday_patch, weekend_patch], fontsize=8)

# A5 — Order Size Distribution
ax = axes[2, 0]
size_counts = orders["order_size_category"].value_counts()
size_order  = ["Small (1-5)","Medium (6-20)","Large (21-100)","Bulk (100+)"]
size_counts = size_counts.reindex([s for s in size_order if s in size_counts.index])
wedges, texts, autotexts = ax.pie(
    size_counts.values,
    labels=size_counts.index,
    autopct="%1.1f%%",
    colors=PALETTE[:len(size_counts)],
    startangle=90,
    wedgeprops={"edgecolor":"white","linewidth":2},
)
for at in autotexts:
    at.set_fontsize(9)
ax.set_title("A5 · Order Size Distribution")

# A6 — Monthly Orders vs Revenue (dual axis)
ax = axes[2, 1]
ax2 = ax.twinx()
monthly_full = orders.groupby("month").agg(
    revenue=("total_amount","sum"),
    num_orders=("invoice_id","nunique")
).reset_index()
x = range(len(monthly_full))
ax.bar(x, monthly_full["num_orders"], color=PALETTE[4], alpha=0.6, label="Orders")
ax2.plot(x, monthly_full["revenue"] / 1e3, color=ACCENT, linewidth=2.5, marker="o", markersize=4, label="Revenue")
ax.set_xticks(range(0, len(monthly_full), 2))
ax.set_xticklabels(monthly_full["month"][::2], rotation=45, ha="right", fontsize=8)
ax.set_ylabel("Number of Orders", color=PALETTE[4])
ax2.set_ylabel("Revenue (£K)", color=ACCENT)
ax2.spines["right"].set_visible(True)
ax.set_title("A6 · Monthly Orders vs Revenue (Dual Axis)")
lines1, labels1 = ax.get_legend_handles_labels()
lines2, labels2 = ax2.get_legend_handles_labels()
ax.legend(lines1 + lines2, labels1 + labels2, fontsize=8, loc="upper left")

plt.tight_layout(pad=3)
save_section(fig_a, "A_business_analytics")
plt.close()


# ═══════════════════════════════════════════════════════════════
# SECTION B — CUSTOMER ANALYSIS  (4 charts)
# ═══════════════════════════════════════════════════════════════
print("[B] Customer Analysis charts...")
fig_b, axes = plt.subplots(2, 2, figsize=(16, 12))
fig_b.suptitle("RETAIL WAREHOUSE — Customer Analysis", fontsize=18, fontweight="bold", color=DARK)
fig_b.patch.set_facecolor(LIGHT_BG)

# B1 — Customer Segment Distribution (donut)
ax = axes[0, 0]
seg = customers["customer_segment"].value_counts()
seg_order = ["Platinum","Gold","Silver","Bronze"]
seg = seg.reindex([s for s in seg_order if s in seg.index])
seg_colors = ["#B9935A","#D4AF37","#A8A9AD","#CD7F32"]
wedges, texts, autotexts = ax.pie(
    seg.values, labels=seg.index, autopct="%1.1f%%",
    colors=seg_colors, startangle=90,
    wedgeprops={"edgecolor":"white","linewidth":3,"width":0.6},
)
for at in autotexts:
    at.set_fontsize(9)
ax.set_title("B1 · Customer Segment Distribution (Donut)")

# B2 — Revenue per Customer Segment
ax = axes[0, 1]
seg_rev = customers.groupby("customer_segment")["total_spent"].agg(["sum","mean","count"])
seg_rev = seg_rev.reindex([s for s in seg_order if s in seg_rev.index])
x = range(len(seg_rev))
ax.bar(x, seg_rev["sum"] / 1e3, color=seg_colors[:len(seg_rev)], edgecolor="white", linewidth=0.5)
ax.set_xticks(x)
ax.set_xticklabels(seg_rev.index)
ax.set_title("B2 · Total Revenue by Customer Segment")
ax.set_ylabel("Revenue (£ thousands)")
for i, (idx, row) in enumerate(seg_rev.iterrows()):
    ax.text(i, row["sum"] / 1e3 + 1, f"n={int(row['count']):,}", ha="center", fontsize=8)

# B3 — Top 10 Countries by Revenue
ax = axes[1, 0]
country_rev = orders_cust.groupby("country")["total_amount"].sum().nlargest(10).sort_values()
ax.barh(country_rev.index, country_rev.values / 1e3,
        color=[ACCENT if c == "United Kingdom" else DARK for c in country_rev.index],
        edgecolor="white")
ax.set_title("B3 · Top 10 Countries by Revenue")
ax.set_xlabel("Revenue (£ thousands)")
uk_patch = mpatches.Patch(color=ACCENT, label="United Kingdom")
ax.legend(handles=[uk_patch], fontsize=8)

# B4 — Customer Lifetime Value Distribution (histogram)
ax = axes[1, 1]
ltv = customers[customers["total_spent"] < customers["total_spent"].quantile(0.95)]["total_spent"]
ax.hist(ltv, bins=50, color=DARK, edgecolor="white", alpha=0.85)
ax.axvline(ltv.median(), color=ACCENT, linewidth=2, linestyle="--", label=f"Median £{ltv.median():.0f}")
ax.axvline(ltv.mean(),   color=GREEN, linewidth=2, linestyle="--",   label=f"Mean £{ltv.mean():.0f}")
ax.set_title("B4 · Customer Lifetime Value Distribution (excl. top 5%)")
ax.set_xlabel("Total Spent (£)")
ax.set_ylabel("Number of Customers")
ax.xaxis.set_major_formatter(FuncFormatter(currency))
ax.legend(fontsize=8)

plt.tight_layout(pad=3)
save_section(fig_b, "B_customer_analysis")
plt.close()


# ═══════════════════════════════════════════════════════════════
# SECTION C — INVENTORY & WAREHOUSE  (4 charts)
# ═══════════════════════════════════════════════════════════════
print("[C] Inventory & Warehouse charts...")
fig_c, axes = plt.subplots(2, 2, figsize=(16, 12))
fig_c.suptitle("RETAIL WAREHOUSE — Inventory & Warehouse Analysis", fontsize=18, fontweight="bold", color=DARK)
fig_c.patch.set_facecolor(LIGHT_BG)

inv_prod = inventory.merge(products[["product_code","product_name","category"]], on="product_code", how="left")
inv_wh   = inventory.merge(warehouses, on="warehouse_id", how="left")

# C1 — Stock Status by Warehouse
ax = axes[0, 0]
status_wh = inv_wh.groupby(["warehouse_name","stock_status"]).size().unstack(fill_value=0)
status_wh = status_wh.reindex(columns=["In Stock","Low Stock","Out of Stock"], fill_value=0)
status_colors = [GREEN, "#F4A261", ACCENT]
status_wh.plot(kind="bar", ax=ax, color=status_colors, edgecolor="white", width=0.7)
ax.set_xticklabels(ax.get_xticklabels(), rotation=30, ha="right", fontsize=8)
ax.set_title("C1 · Stock Status by Warehouse")
ax.set_ylabel("Number of Products")
ax.legend(title="Status", fontsize=8)

# C2 — Units on Hand vs Units Sold (scatter)
ax = axes[0, 1]
sample = inv_prod.sample(min(500, len(inv_prod)), random_state=42)
sc = ax.scatter(
    sample["total_units_sold"],
    sample["stock_quantity"],
    c=[{"In Stock": GREEN, "Low Stock": "#F4A261", "Out of Stock": ACCENT}.get(s, DARK) for s in sample["stock_status"]],
    alpha=0.6, s=30, edgecolors="none"
)
ax.set_xlabel("Total Units Sold (Historical)")
ax.set_ylabel("Current Stock Quantity")
ax.set_title("C2 · Stock Quantity vs Historical Sales")
patches = [
    mpatches.Patch(color=GREEN,     label="In Stock"),
    mpatches.Patch(color="#F4A261", label="Low Stock"),
    mpatches.Patch(color=ACCENT,    label="Out of Stock"),
]
ax.legend(handles=patches, fontsize=8)

# C3 — Top 10 Categories by Stock Value
ax = axes[1, 0]
inv_prod["stock_value"] = inv_prod["stock_quantity"] * inv_prod.merge(
    products[["product_code","unit_price"]], on="product_code", how="left"
)["unit_price"].fillna(0)
cat_stock = inv_prod.groupby("category")["stock_value"].sum().nlargest(10).sort_values()
ax.barh(cat_stock.index, cat_stock.values / 1e3, color=PALETTE[1], edgecolor="white")
ax.set_title("C3 · Stock Value by Category (Top 10)")
ax.set_xlabel("Stock Value (£ thousands)")

# C4 — Reorder Level vs Stock Quantity (heatmap-style)
ax = axes[1, 1]
ax.scatter(
    inventory["reorder_level"],
    inventory["stock_quantity"],
    c=inventory["stock_status"].map({"In Stock": GREEN, "Low Stock": "#F4A261", "Out of Stock": ACCENT}),
    alpha=0.4, s=20
)
max_val = max(inventory["reorder_level"].max(), inventory["stock_quantity"].max())
ax.plot([0, max_val], [0, max_val], color="gray", linestyle="--", linewidth=1, label="Reorder threshold line")
ax.set_xlabel("Reorder Level")
ax.set_ylabel("Stock Quantity")
ax.set_title("C4 · Stock Quantity vs Reorder Level")
patches = [
    mpatches.Patch(color=GREEN,     label="In Stock"),
    mpatches.Patch(color="#F4A261", label="Low Stock"),
    mpatches.Patch(color=ACCENT,    label="Out of Stock"),
]
ax.legend(handles=patches, fontsize=8)

plt.tight_layout(pad=3)
save_section(fig_c, "C_inventory_warehouse")
plt.close()


# ═══════════════════════════════════════════════════════════════
# SECTION D — OUTLIER DETECTION  (3 charts)
# ═══════════════════════════════════════════════════════════════
print("[D] Outlier Detection charts...")
fig_d, axes = plt.subplots(1, 3, figsize=(20, 7))
fig_d.suptitle("RETAIL WAREHOUSE — Outlier Detection", fontsize=18, fontweight="bold", color=DARK)
fig_d.patch.set_facecolor(LIGHT_BG)

# D1 — Order Amount Outliers (Box plot)
ax = axes[0]
yearly_data = [orders[orders["year"] == y]["total_amount"].values
               for y in sorted(orders["year"].unique())]
bp = ax.boxplot(yearly_data, patch_artist=True, notch=False,
                medianprops={"color": ACCENT, "linewidth": 2})
for patch, color in zip(bp["boxes"], PALETTE[:len(yearly_data)]):
    patch.set_facecolor(color)
    patch.set_alpha(0.7)
ax.set_xticklabels(sorted(orders["year"].unique()))
ax.set_title("D1 · Order Amount Distribution by Year\n(Outliers shown as dots)")
ax.set_ylabel("Order Line Amount (£)")
ax.set_xlabel("Year")
ax.yaxis.set_major_formatter(FuncFormatter(currency))

# Count and annotate outliers
for i, data in enumerate(yearly_data):
    q1, q3   = np.percentile(data, [25, 75])
    iqr      = q3 - q1
    n_out    = ((data < q1 - 1.5*iqr) | (data > q3 + 1.5*iqr)).sum()
    ax.text(i + 1, np.percentile(data, 98), f"{n_out:,}\noutliers",
            ha="center", fontsize=8, color=ACCENT, fontweight="bold")

# D2 — Quantity Outliers per Category (Violin plot)
ax = axes[1]
cat_list   = orders_prod["category"].dropna().unique()[:8]
cat_data   = [orders_prod[orders_prod["category"] == c]["quantity"].clip(upper=200).values
              for c in cat_list]
vp = ax.violinplot(cat_data, positions=range(len(cat_list)), showmedians=True, showextrema=True)
for i, body in enumerate(vp["bodies"]):
    body.set_facecolor(PALETTE[i % len(PALETTE)])
    body.set_alpha(0.7)
vp["cmedians"].set_color(ACCENT)
ax.set_xticks(range(len(cat_list)))
ax.set_xticklabels([c[:12] for c in cat_list], rotation=40, ha="right", fontsize=8)
ax.set_title("D2 · Quantity Distribution by Category\n(Violin — shape = density)")
ax.set_ylabel("Quantity Ordered (capped at 200)")

# D3 — High-Value Order Outliers (Z-score)
ax = axes[2]
z_scores = np.abs(stats.zscore(orders["total_amount"].dropna()))
orders_z = orders.copy()
orders_z["z_score"] = np.abs(stats.zscore(orders_z["total_amount"].fillna(0)))

normal   = orders_z[orders_z["z_score"] <= 3]["total_amount"]
outliers = orders_z[orders_z["z_score"] >  3]["total_amount"]

ax.hist(normal,   bins=80, color=DARK,  alpha=0.7, label=f"Normal orders ({len(normal):,})")
ax.hist(outliers, bins=30, color=ACCENT, alpha=0.9, label=f"Outliers Z>3 ({len(outliers):,})")
ax.axvline(orders["total_amount"].mean(), color=GREEN, linewidth=2, linestyle="--",
           label=f"Mean £{orders['total_amount'].mean():.0f}")
ax.set_title("D3 · Order Amount — Z-Score Outlier Detection\n(Z > 3 flagged as outliers)")
ax.set_xlabel("Order Line Amount (£)")
ax.set_ylabel("Frequency")
ax.set_xlim(0, orders["total_amount"].quantile(0.997))
ax.xaxis.set_major_formatter(FuncFormatter(currency))
ax.legend(fontsize=8)

# Print outlier summary
print(f"  Outlier summary (Z > 3):")
print(f"    Count  : {len(outliers):,} orders ({len(outliers)/len(orders)*100:.2f}%)")
print(f"    Min    : £{outliers.min():.2f}")
print(f"    Max    : £{outliers.max():.2f}")
print(f"    Total  : £{outliers.sum():,.2f}")

plt.tight_layout(pad=3)
save_section(fig_d, "D_outlier_detection")
plt.close()


# ═══════════════════════════════════════════════════════════════
# SECTION E — CORRELATION ANALYSIS  (3 charts)
# ═══════════════════════════════════════════════════════════════
print("[E] Correlation Analysis charts...")
fig_e, axes = plt.subplots(1, 3, figsize=(21, 7))
fig_e.suptitle("RETAIL WAREHOUSE — Correlation Analysis", fontsize=18, fontweight="bold", color=DARK)
fig_e.patch.set_facecolor(LIGHT_BG)

# E1 — Correlation Heatmap (numeric columns)
ax = axes[0]
numeric_cols = orders[["quantity","unit_price","total_amount"]].copy()
numeric_cols = numeric_cols.join(
    customers[["total_orders","total_spent"]].rename(
        columns={"total_orders":"cust_orders","total_spent":"cust_ltv"}
    ).reset_index(drop=True).iloc[:len(numeric_cols)]
)
corr = orders[["quantity","unit_price","total_amount"]].corr()
mask = np.triu(np.ones_like(corr, dtype=bool), k=1)
sns.heatmap(
    corr, ax=ax, annot=True, fmt=".3f", cmap="RdYlGn",
    center=0, vmin=-1, vmax=1,
    linewidths=2, linecolor="white",
    cbar_kws={"shrink": 0.8},
    annot_kws={"size": 12, "weight": "bold"}
)
ax.set_title("E1 · Correlation Matrix\n(Order-level numeric fields)")
ax.set_xticklabels(ax.get_xticklabels(), rotation=30, ha="right")

# E2 — Price vs Quantity Scatter with regression
ax = axes[1]
sample_pq = orders.sample(min(3000, len(orders)), random_state=42)
sample_pq = sample_pq[sample_pq["unit_price"] < sample_pq["unit_price"].quantile(0.95)]
sample_pq = sample_pq[sample_pq["quantity"]   < sample_pq["quantity"].quantile(0.95)]

ax.scatter(sample_pq["unit_price"], sample_pq["quantity"],
           alpha=0.15, s=15, color=DARK)

# Regression line
m, b, r, p, se = stats.linregress(sample_pq["unit_price"], sample_pq["quantity"])
x_line = np.linspace(sample_pq["unit_price"].min(), sample_pq["unit_price"].max(), 100)
ax.plot(x_line, m * x_line + b, color=ACCENT, linewidth=2.5,
        label=f"r = {r:.3f}  (p {'< 0.001' if p < 0.001 else f'= {p:.3f}'})")
ax.set_xlabel("Unit Price (£)")
ax.set_ylabel("Quantity Ordered")
ax.set_title("E2 · Price vs Quantity\n(with regression line)")
ax.legend(fontsize=9)
ax.xaxis.set_major_formatter(FuncFormatter(currency))

# E3 — Customer Spend vs Number of Orders
ax = axes[2]
cust_sample = customers[
    (customers["total_spent"]  < customers["total_spent"].quantile(0.95)) &
    (customers["total_orders"] < customers["total_orders"].quantile(0.95)) &
    (customers["customer_segment"] != "nan")
].sample(min(1000, len(customers)), random_state=42)

seg_color_map = {"Bronze":"#CD7F32","Silver":"#A8A9AD","Gold":"#D4AF37","Platinum":"#B9935A"}
colors_seg = [seg_color_map.get(s, DARK) for s in cust_sample["customer_segment"]]

ax.scatter(cust_sample["total_orders"], cust_sample["total_spent"],
           c=colors_seg, alpha=0.5, s=25, edgecolors="none")

m2, b2, r2, p2, _ = stats.linregress(cust_sample["total_orders"], cust_sample["total_spent"])
x2 = np.linspace(0, cust_sample["total_orders"].max(), 100)
ax.plot(x2, m2*x2 + b2, color=ACCENT, linewidth=2.5,
        label=f"r = {r2:.3f}  (p {'< 0.001' if p2 < 0.001 else f'= {p2:.3f}'})")

patches_seg = [mpatches.Patch(color=v, label=k) for k, v in seg_color_map.items()]
ax.legend(handles=patches_seg + [plt.Line2D([0],[0], color=ACCENT, lw=2, label=f"r={r2:.3f}")],
          fontsize=8, ncol=2)
ax.set_xlabel("Number of Orders")
ax.set_ylabel("Total Spent (£)")
ax.yaxis.set_major_formatter(FuncFormatter(currency))
ax.set_title("E3 · Customer Orders vs Lifetime Value\n(coloured by segment)")

plt.tight_layout(pad=3)
save_section(fig_e, "E_correlation_analysis")
plt.close()


# ═══════════════════════════════════════════════════════════════
# COMBINED MASTER FIGURE — uses Pillow to stack vertically
# (avoids matplotlib imread memory error on large images)
# ═══════════════════════════════════════════════════════════════
print("\n[F] Building combined master chart...")
try:
    from PIL import Image

    section_files = [
        os.path.join(OUTPUT_DIR, "A_business_analytics.png"),
        os.path.join(OUTPUT_DIR, "B_customer_analysis.png"),
        os.path.join(OUTPUT_DIR, "C_inventory_warehouse.png"),
        os.path.join(OUTPUT_DIR, "D_outlier_detection.png"),
        os.path.join(OUTPUT_DIR, "E_correlation_analysis.png"),
    ]

    # Load each image, resize to same width, then stack vertically
    images    = [Image.open(f) for f in section_files]
    target_w  = min(img.width for img in images)
    resized   = [img.resize((target_w, int(img.height * target_w / img.width)), Image.LANCZOS)
                 for img in images]
    total_h   = sum(img.height for img in resized)
    combined  = Image.new("RGB", (target_w, total_h), color=(248, 249, 250))
    y_offset  = 0
    for img in resized:
        combined.paste(img, (0, y_offset))
        y_offset += img.height

    master_path = os.path.join(OUTPUT_DIR, "ALL_retail_warehouse_visualizations.png")
    combined.save(master_path, optimize=True)
    print(f"  Saved → {master_path}")

except ImportError:
    print("  ⚠  Pillow not installed — skipping combined file.")
    print("     Run: pip install Pillow   to enable it.")
except Exception as ex:
    print(f"  ⚠  Could not build combined file: {ex}")

print(f"\n{'='*55}")
print(f"  ✅  ALL VISUALIZATIONS COMPLETE")
print(f"{'='*55}")
print(f"  Output folder : {OUTPUT_DIR}/")
print(f"  Files saved:")
for f in sorted(os.listdir(OUTPUT_DIR)):
    size = os.path.getsize(os.path.join(OUTPUT_DIR, f)) / 1024
    print(f"    {f:<45} {size:>7.0f} KB")
print(f"{'='*55}")