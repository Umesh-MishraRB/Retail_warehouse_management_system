"""
=================================================================
RETAIL WAREHOUSE MANAGEMENT — BUSINESS DASHBOARD SERVER
=================================================================
This script:
  1. Reads live data from your MySQL database
  2. Serves a full interactive business dashboard on localhost
  3. Auto-refreshes every 60 seconds

Run:  python dashboard.py
Open: http://localhost:5050
=================================================================
INSTALL:
  pip install flask flask-cors
=================================================================
"""

from flask import Flask, jsonify, render_template_string
from flask_cors import CORS
import pandas as pd
import json
from urllib.parse import quote_plus
from sqlalchemy import create_engine, text
import sys

# ─────────────────────────────────────────────────────────────
#  ★  SET YOUR MYSQL PASSWORD HERE  ★
# ─────────────────────────────────────────────────────────────
MYSQL_USER     = "root"
MYSQL_PASSWORD = "Um10891283@"
MYSQL_HOST     = "localhost"
MYSQL_PORT     = 3306
MYSQL_DATABASE = "retail_warehouse_db"
DASH_PORT      = 5050
# ─────────────────────────────────────────────────────────────

pw     = quote_plus(MYSQL_PASSWORD)
DB_URL = f"mysql+mysqlconnector://{MYSQL_USER}:{pw}@{MYSQL_HOST}:{MYSQL_PORT}/{MYSQL_DATABASE}?charset=utf8mb4"

try:
    engine = create_engine(DB_URL, echo=False)
    with engine.connect() as c:
        c.execute(text("SELECT 1"))
    print(f"✅ Connected to MySQL — {MYSQL_DATABASE}")
except Exception as e:
    print(f"❌ MySQL connection failed: {e}")
    sys.exit(1)

app = Flask(__name__)
CORS(app)

def q(sql):
    with engine.connect() as c:
        return pd.read_sql(text(sql), c)

# ─── API ENDPOINTS ───────────────────────────────────────────

@app.route("/api/kpis")
def kpis():
    data = q("""
        SELECT
            ROUND(SUM(total_amount), 2)           AS total_revenue,
            COUNT(DISTINCT invoice_id)             AS total_invoices,
            FORMAT(SUM(quantity), 0)               AS total_units,
            COUNT(DISTINCT customer_id)            AS total_customers,
            ROUND(AVG(total_amount), 2)            AS avg_order_value,
            MIN(order_date)                        AS first_order,
            MAX(order_date)                        AS last_order
        FROM orders
    """).iloc[0]
    cancel = q("SELECT COUNT(*) AS c, ROUND(SUM(refund_amount),2) AS r FROM cancellations").iloc[0]
    low    = q("SELECT COUNT(*) AS c FROM inventory WHERE stock_status != 'In Stock'").iloc[0]
    return jsonify({
        "total_revenue"   : float(data["total_revenue"] or 0),
        "total_invoices"  : int(data["total_invoices"] or 0),
        "total_customers" : int(data["total_customers"] or 0),
        "avg_order_value" : float(data["avg_order_value"] or 0),
        "total_units"     : str(data["total_units"] or 0),
        "cancellations"   : int(cancel["c"] or 0),
        "refunds"         : float(cancel["r"] or 0),
        "low_stock_items" : int(low["c"] or 0),
        "date_range"      : f"{data['first_order']} → {data['last_order']}",
    })

@app.route("/api/monthly_revenue")
def monthly_revenue():
    df = q("""
        SELECT DATE_FORMAT(order_date,'%Y-%m') AS month,
               ROUND(SUM(total_amount),2)       AS revenue,
               COUNT(DISTINCT invoice_id)        AS invoices
        FROM orders
        GROUP BY month ORDER BY month
    """)
    return jsonify(df.to_dict(orient="list"))

@app.route("/api/category_revenue")
def category_revenue():
    df = q("""
        SELECT p.category,
               ROUND(SUM(o.total_amount),2) AS revenue,
               SUM(o.quantity)              AS units
        FROM orders o JOIN products p ON p.product_code = o.product_code
        GROUP BY p.category ORDER BY revenue DESC
    """)
    return jsonify(df.to_dict(orient="list"))

@app.route("/api/top_products")
def top_products():
    df = q("""
        SELECT p.product_name,
               ROUND(SUM(o.total_amount),2) AS revenue,
               SUM(o.quantity)              AS units
        FROM orders o JOIN products p ON p.product_code = o.product_code
        GROUP BY p.product_code, p.product_name
        ORDER BY revenue DESC LIMIT 10
    """)
    return jsonify(df.to_dict(orient="list"))

@app.route("/api/warehouse_performance")
def warehouse_performance():
    df = q("""
        SELECT w.warehouse_name, w.region,
               COUNT(DISTINCT o.invoice_id)    AS invoices,
               ROUND(SUM(o.total_amount),2)    AS revenue,
               SUM(o.quantity)                 AS units
        FROM orders o JOIN warehouses w ON w.warehouse_id = o.warehouse_id
        GROUP BY w.warehouse_id, w.warehouse_name, w.region
        ORDER BY revenue DESC
    """)
    return jsonify(df.to_dict(orient="list"))

@app.route("/api/customer_segments")
def customer_segments():
    df = q("""
        SELECT customer_segment,
               COUNT(*)                    AS customers,
               ROUND(SUM(total_spent),2)   AS revenue,
               ROUND(AVG(total_spent),2)   AS avg_spend
        FROM customers WHERE customer_segment != 'nan'
        GROUP BY customer_segment
        ORDER BY revenue DESC
    """)
    return jsonify(df.to_dict(orient="list"))

@app.route("/api/stock_health")
def stock_health():
    df = q("""
        SELECT w.warehouse_name,
               SUM(CASE WHEN i.stock_status='In Stock'     THEN 1 ELSE 0 END) AS in_stock,
               SUM(CASE WHEN i.stock_status='Low Stock'    THEN 1 ELSE 0 END) AS low_stock,
               SUM(CASE WHEN i.stock_status='Out of Stock' THEN 1 ELSE 0 END) AS out_of_stock
        FROM inventory i JOIN warehouses w ON w.warehouse_id = i.warehouse_id
        GROUP BY w.warehouse_id, w.warehouse_name
    """)
    return jsonify(df.to_dict(orient="list"))

@app.route("/api/reorder_alerts")
def reorder_alerts():
    df = q("""
        SELECT p.product_name, p.category,
               w.warehouse_name,
               i.stock_quantity, i.reorder_level, i.stock_status,
               (i.reorder_level - i.stock_quantity) AS units_needed
        FROM inventory i
        JOIN products p   ON p.product_code  = i.product_code
        JOIN warehouses w ON w.warehouse_id  = i.warehouse_id
        WHERE i.stock_status != 'In Stock'
        ORDER BY i.stock_quantity ASC LIMIT 20
    """)
    return jsonify(df.to_dict(orient="records"))

@app.route("/api/daily_orders")
def daily_orders():
    df = q("""
        SELECT DAYNAME(order_date) AS day_name,
               COUNT(DISTINCT invoice_id)   AS invoices,
               ROUND(SUM(total_amount),2)   AS revenue
        FROM orders
        GROUP BY DAYOFWEEK(order_date), day_name
        ORDER BY DAYOFWEEK(order_date)
    """)
    return jsonify(df.to_dict(orient="list"))

@app.route("/api/top_countries")
def top_countries():
    df = q("""
        SELECT c.country,
               COUNT(DISTINCT o.invoice_id)  AS invoices,
               ROUND(SUM(o.total_amount),2)  AS revenue
        FROM orders o JOIN customers c ON c.customer_id = o.customer_id
        WHERE c.country IS NOT NULL
        GROUP BY c.country ORDER BY revenue DESC LIMIT 12
    """)
    return jsonify(df.to_dict(orient="list"))

# ─── DASHBOARD HTML ──────────────────────────────────────────

DASHBOARD_HTML = r"""
<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>RetailWare · Business Dashboard</title>
<script src="https://cdn.jsdelivr.net/npm/chart.js@4.4.0/dist/chart.umd.min.js"></script>
<style>
  @import url('https://fonts.googleapis.com/css2?family=Syne:wght@400;600;700;800&family=DM+Sans:wght@300;400;500&display=swap');

  :root {
    --bg:      #0B0F1A;
    --surface: #131929;
    --card:    #1A2236;
    --border:  #252E45;
    --accent:  #4F8EF7;
    --green:   #34D399;
    --red:     #F87171;
    --amber:   #FBBF24;
    --text:    #E2E8F0;
    --muted:   #64748B;
    --font-h:  'Syne', sans-serif;
    --font-b:  'DM Sans', sans-serif;
  }

  *, *::before, *::after { box-sizing: border-box; margin: 0; padding: 0; }

  body {
    background: var(--bg);
    color: var(--text);
    font-family: var(--font-b);
    min-height: 100vh;
    font-size: 14px;
  }

  /* TOPBAR */
  .topbar {
    display: flex;
    align-items: center;
    justify-content: space-between;
    padding: 0 28px;
    height: 60px;
    background: var(--surface);
    border-bottom: 1px solid var(--border);
    position: sticky;
    top: 0;
    z-index: 100;
  }
  .topbar-logo {
    font-family: var(--font-h);
    font-size: 20px;
    font-weight: 800;
    letter-spacing: -0.5px;
  }
  .topbar-logo span { color: var(--accent); }
  .topbar-meta { color: var(--muted); font-size: 12px; }
  .topbar-badge {
    background: var(--accent);
    color: white;
    font-size: 11px;
    padding: 3px 10px;
    border-radius: 20px;
    font-weight: 600;
  }
  .topbar-right { display: flex; align-items: center; gap: 16px; }

  /* LAYOUT */
  .layout { display: flex; min-height: calc(100vh - 60px); }

  /* SIDEBAR */
  .sidebar {
    width: 200px;
    flex-shrink: 0;
    background: var(--surface);
    border-right: 1px solid var(--border);
    padding: 24px 0;
  }
  .nav-section {
    padding: 8px 16px 4px;
    font-size: 10px;
    text-transform: uppercase;
    letter-spacing: 1.5px;
    color: var(--muted);
    font-weight: 600;
  }
  .nav-item {
    display: flex;
    align-items: center;
    gap: 10px;
    padding: 9px 20px;
    cursor: pointer;
    color: var(--muted);
    font-size: 13px;
    border-left: 3px solid transparent;
    transition: all 0.15s;
  }
  .nav-item:hover { color: var(--text); background: rgba(79,142,247,0.06); }
  .nav-item.active { color: var(--accent); border-left-color: var(--accent); background: rgba(79,142,247,0.08); }
  .nav-icon { font-size: 16px; width: 20px; text-align: center; }

  /* MAIN */
  .main { flex: 1; overflow-y: auto; padding: 24px 28px; }

  /* SECTION PAGES */
  .page { display: none; }
  .page.active { display: block; }
  .page-title {
    font-family: var(--font-h);
    font-size: 22px;
    font-weight: 700;
    margin-bottom: 20px;
    color: var(--text);
  }
  .page-title span { color: var(--accent); }

  /* KPI CARDS */
  .kpi-grid {
    display: grid;
    grid-template-columns: repeat(auto-fill, minmax(200px, 1fr));
    gap: 16px;
    margin-bottom: 24px;
  }
  .kpi-card {
    background: var(--card);
    border: 1px solid var(--border);
    border-radius: 12px;
    padding: 18px 20px;
    position: relative;
    overflow: hidden;
  }
  .kpi-card::before {
    content: '';
    position: absolute;
    top: 0; left: 0; right: 0;
    height: 3px;
    background: var(--accent);
  }
  .kpi-card.green::before  { background: var(--green); }
  .kpi-card.red::before    { background: var(--red); }
  .kpi-card.amber::before  { background: var(--amber); }
  .kpi-label { font-size: 11px; color: var(--muted); text-transform: uppercase; letter-spacing: 1px; margin-bottom: 8px; }
  .kpi-value {
    font-family: var(--font-h);
    font-size: 26px;
    font-weight: 700;
    line-height: 1;
    margin-bottom: 4px;
  }
  .kpi-sub { font-size: 11px; color: var(--muted); }

  /* CHART GRID */
  .chart-grid-2 { display: grid; grid-template-columns: 1fr 1fr; gap: 16px; margin-bottom: 16px; }
  .chart-grid-3 { display: grid; grid-template-columns: 1fr 1fr 1fr; gap: 16px; margin-bottom: 16px; }
  .chart-grid-1 { display: grid; grid-template-columns: 1fr; gap: 16px; margin-bottom: 16px; }
  .span-2 { grid-column: span 2; }

  .chart-card {
    background: var(--card);
    border: 1px solid var(--border);
    border-radius: 12px;
    padding: 20px;
  }
  .chart-title {
    font-family: var(--font-h);
    font-size: 13px;
    font-weight: 600;
    margin-bottom: 16px;
    color: var(--text);
    text-transform: uppercase;
    letter-spacing: 0.5px;
  }
  .chart-title small { color: var(--muted); font-size: 11px; text-transform: none; font-weight: 400; }
  .chart-wrap { position: relative; height: 240px; }
  .chart-wrap.tall { height: 300px; }

  /* TABLE */
  .table-wrap { overflow-x: auto; }
  table { width: 100%; border-collapse: collapse; font-size: 12.5px; }
  th {
    text-align: left;
    padding: 10px 12px;
    font-size: 10px;
    text-transform: uppercase;
    letter-spacing: 1px;
    color: var(--muted);
    border-bottom: 1px solid var(--border);
    font-weight: 600;
  }
  td {
    padding: 10px 12px;
    border-bottom: 1px solid rgba(37,46,69,0.5);
    color: var(--text);
  }
  tr:last-child td { border-bottom: none; }
  tr:hover td { background: rgba(79,142,247,0.04); }
  .badge {
    display: inline-block;
    padding: 2px 8px;
    border-radius: 20px;
    font-size: 10px;
    font-weight: 600;
  }
  .badge-red    { background: rgba(248,113,113,0.15); color: var(--red); }
  .badge-amber  { background: rgba(251,191,36,0.15);  color: var(--amber); }
  .badge-green  { background: rgba(52,211,153,0.15);  color: var(--green); }
  .badge-blue   { background: rgba(79,142,247,0.15);  color: var(--accent); }

  /* REFRESH */
  .refresh-bar {
    display: flex;
    align-items: center;
    gap: 8px;
    color: var(--muted);
    font-size: 12px;
    margin-bottom: 20px;
  }
  .dot { width: 8px; height: 8px; border-radius: 50%; background: var(--green); animation: pulse 2s infinite; }
  @keyframes pulse { 0%,100%{opacity:1} 50%{opacity:0.4} }

  /* SCROLLBAR */
  ::-webkit-scrollbar { width: 6px; }
  ::-webkit-scrollbar-track { background: var(--surface); }
  ::-webkit-scrollbar-thumb { background: var(--border); border-radius: 3px; }
</style>
</head>
<body>

<!-- TOPBAR -->
<div class="topbar">
  <div class="topbar-logo">Retail<span>Ware</span> Dashboard</div>
  <div class="topbar-right">
    <div class="topbar-meta" id="date-range">Loading...</div>
    <div class="topbar-badge">LIVE</div>
  </div>
</div>

<!-- LAYOUT -->
<div class="layout">

  <!-- SIDEBAR -->
  <nav class="sidebar">
    <div class="nav-section">Overview</div>
    <div class="nav-item active" onclick="showPage('overview', this)">
      <span class="nav-icon">📊</span> Overview
    </div>
    <div class="nav-section">Analysis</div>
    <div class="nav-item" onclick="showPage('revenue', this)">
      <span class="nav-icon">💰</span> Revenue
    </div>
    <div class="nav-item" onclick="showPage('customers', this)">
      <span class="nav-icon">👥</span> Customers
    </div>
    <div class="nav-item" onclick="showPage('products', this)">
      <span class="nav-icon">📦</span> Products
    </div>
    <div class="nav-section">Operations</div>
    <div class="nav-item" onclick="showPage('warehouse', this)">
      <span class="nav-icon">🏭</span> Warehouse
    </div>
    <div class="nav-item" onclick="showPage('inventory', this)">
      <span class="nav-icon">⚠️</span> Alerts
    </div>
  </nav>

  <!-- MAIN -->
  <main class="main">

    <!-- ── PAGE: OVERVIEW ───────────────────────────── -->
    <div class="page active" id="page-overview">
      <div class="page-title">Business <span>Overview</span></div>
      <div class="refresh-bar"><div class="dot"></div> Live data from MySQL · auto-refreshes every 60s</div>

      <div class="kpi-grid" id="kpi-grid">
        <div class="kpi-card"><div class="kpi-label">Total Revenue</div><div class="kpi-value" id="k-revenue">—</div><div class="kpi-sub" id="k-range">—</div></div>
        <div class="kpi-card green"><div class="kpi-label">Total Invoices</div><div class="kpi-value" id="k-invoices">—</div><div class="kpi-sub">Unique orders</div></div>
        <div class="kpi-card"><div class="kpi-label">Unique Customers</div><div class="kpi-value" id="k-customers">—</div><div class="kpi-sub">Registered accounts</div></div>
        <div class="kpi-card"><div class="kpi-label">Avg Order Value</div><div class="kpi-value" id="k-aov">—</div><div class="kpi-sub">Per line item</div></div>
        <div class="kpi-card amber"><div class="kpi-label">Low Stock Items</div><div class="kpi-value" id="k-lowstock">—</div><div class="kpi-sub">Need reorder</div></div>
        <div class="kpi-card red"><div class="kpi-label">Cancellations</div><div class="kpi-value" id="k-cancels">—</div><div class="kpi-sub" id="k-refunds">—</div></div>
      </div>

      <div class="chart-grid-2">
        <div class="chart-card span-2">
          <div class="chart-title">Monthly Revenue Trend <small>· All time</small></div>
          <div class="chart-wrap tall"><canvas id="chart-monthly"></canvas></div>
        </div>
      </div>
      <div class="chart-grid-3">
        <div class="chart-card">
          <div class="chart-title">Revenue by Category</div>
          <div class="chart-wrap"><canvas id="chart-category-donut"></canvas></div>
        </div>
        <div class="chart-card">
          <div class="chart-title">Orders by Day of Week</div>
          <div class="chart-wrap"><canvas id="chart-dow"></canvas></div>
        </div>
        <div class="chart-card">
          <div class="chart-title">Warehouse Revenue Share</div>
          <div class="chart-wrap"><canvas id="chart-wh-pie"></canvas></div>
        </div>
      </div>
    </div>

    <!-- ── PAGE: REVENUE ────────────────────────────── -->
    <div class="page" id="page-revenue">
      <div class="page-title">Revenue <span>Analysis</span></div>
      <div class="chart-grid-1">
        <div class="chart-card">
          <div class="chart-title">Monthly Revenue + Invoice Count <small>· Dual axis</small></div>
          <div class="chart-wrap tall"><canvas id="chart-rev-dual"></canvas></div>
        </div>
      </div>
      <div class="chart-grid-2">
        <div class="chart-card">
          <div class="chart-title">Revenue by Category <small>· Bar</small></div>
          <div class="chart-wrap tall"><canvas id="chart-cat-bar"></canvas></div>
        </div>
        <div class="chart-card">
          <div class="chart-title">Top 10 Countries by Revenue</div>
          <div class="chart-wrap tall"><canvas id="chart-countries"></canvas></div>
        </div>
      </div>
    </div>

    <!-- ── PAGE: CUSTOMERS ──────────────────────────── -->
    <div class="page" id="page-customers">
      <div class="page-title">Customer <span>Analysis</span></div>
      <div class="chart-grid-2">
        <div class="chart-card">
          <div class="chart-title">Customer Segments</div>
          <div class="chart-wrap"><canvas id="chart-seg-donut"></canvas></div>
        </div>
        <div class="chart-card">
          <div class="chart-title">Revenue per Segment</div>
          <div class="chart-wrap"><canvas id="chart-seg-rev"></canvas></div>
        </div>
      </div>
      <div class="chart-grid-2">
        <div class="chart-card">
          <div class="chart-title">Avg Spend per Segment</div>
          <div class="chart-wrap"><canvas id="chart-seg-avg"></canvas></div>
        </div>
        <div class="chart-card">
          <div class="chart-title">Top 12 Countries by Revenue</div>
          <div class="chart-wrap"><canvas id="chart-cust-country"></canvas></div>
        </div>
      </div>
    </div>

    <!-- ── PAGE: PRODUCTS ───────────────────────────── -->
    <div class="page" id="page-products">
      <div class="page-title">Product <span>Performance</span></div>
      <div class="chart-grid-1">
        <div class="chart-card">
          <div class="chart-title">Top 10 Products by Revenue</div>
          <div class="chart-wrap tall"><canvas id="chart-top-prod"></canvas></div>
        </div>
      </div>
      <div class="chart-grid-2">
        <div class="chart-card">
          <div class="chart-title">Units Sold — Top 10 Products</div>
          <div class="chart-wrap tall"><canvas id="chart-prod-units"></canvas></div>
        </div>
        <div class="chart-card">
          <div class="chart-title">Category Revenue Split</div>
          <div class="chart-wrap tall"><canvas id="chart-cat-polar"></canvas></div>
        </div>
      </div>
    </div>

    <!-- ── PAGE: WAREHOUSE ──────────────────────────── -->
    <div class="page" id="page-warehouse">
      <div class="page-title">Warehouse <span>Performance</span></div>
      <div class="chart-grid-1">
        <div class="chart-card">
          <div class="chart-title">Revenue by Warehouse Zone</div>
          <div class="chart-wrap"><canvas id="chart-wh-rev"></canvas></div>
        </div>
      </div>
      <div class="chart-grid-2">
        <div class="chart-card">
          <div class="chart-title">Stock Health by Warehouse <small>· Stacked</small></div>
          <div class="chart-wrap tall"><canvas id="chart-stock-stacked"></canvas></div>
        </div>
        <div class="chart-card">
          <div class="chart-title">Invoices by Warehouse</div>
          <div class="chart-wrap tall"><canvas id="chart-wh-invoices"></canvas></div>
        </div>
      </div>
    </div>

    <!-- ── PAGE: ALERTS ─────────────────────────────── -->
    <div class="page" id="page-inventory">
      <div class="page-title">Reorder <span>Alerts</span></div>
      <div class="kpi-grid">
        <div class="kpi-card amber"><div class="kpi-label">Low Stock Items</div><div class="kpi-value" id="al-low">—</div></div>
        <div class="kpi-card red">  <div class="kpi-label">Out of Stock</div>  <div class="kpi-value" id="al-out">—</div></div>
      </div>
      <div class="chart-card">
        <div class="chart-title">Products Requiring Reorder <small>· Top 20 urgent</small></div>
        <div class="table-wrap">
          <table>
            <thead>
              <tr>
                <th>Product</th>
                <th>Category</th>
                <th>Warehouse</th>
                <th>Stock Qty</th>
                <th>Reorder Level</th>
                <th>Units Needed</th>
                <th>Status</th>
              </tr>
            </thead>
            <tbody id="alert-table-body"></tbody>
          </table>
        </div>
      </div>
    </div>

  </main>
</div>

<script>
// ─── COLOURS ─────────────────────────────────────
const C = {
  accent : '#4F8EF7',
  green  : '#34D399',
  red    : '#F87171',
  amber  : '#FBBF24',
  muted  : '#64748B',
  palette: ['#4F8EF7','#34D399','#FBBF24','#F87171','#A78BFA','#FB923C','#38BDF8','#4ADE80','#F472B6','#E879F9','#60A5FA','#2DD4BF'],
};
const DEF = {
  responsive: true,
  maintainAspectRatio: false,
  plugins: { legend: { labels: { color: '#94A3B8', font: { size: 11 } } } },
  scales: {
    x: { ticks: { color: '#64748B', font:{size:10} }, grid: { color: 'rgba(255,255,255,0.04)' } },
    y: { ticks: { color: '#64748B', font:{size:10} }, grid: { color: 'rgba(255,255,255,0.06)' } },
  }
};

function fmt(n) {
  if (n >= 1e6) return '£' + (n/1e6).toFixed(2) + 'M';
  if (n >= 1e3) return '£' + (n/1e3).toFixed(1) + 'K';
  return '£' + n.toFixed(2);
}
function fmtN(n) {
  return n >= 1e6 ? (n/1e6).toFixed(1)+'M' : n >= 1e3 ? (n/1e3).toFixed(1)+'K' : n;
}

// ─── NAVIGATION ──────────────────────────────────
function showPage(id, el) {
  document.querySelectorAll('.page').forEach(p => p.classList.remove('active'));
  document.querySelectorAll('.nav-item').forEach(n => n.classList.remove('active'));
  document.getElementById('page-' + id).classList.add('active');
  el.classList.add('active');
}

// ─── CHART REGISTRY ──────────────────────────────
const charts = {};
function mkChart(id, type, data, options={}) {
  const ctx = document.getElementById(id);
  if (!ctx) return;
  if (charts[id]) charts[id].destroy();
  charts[id] = new Chart(ctx, {
    type,
    data,
    options: { ...DEF, ...options }
  });
}

// ─── LOAD ALL DATA ───────────────────────────────
async function loadAll() {
  const [kpis, monthly, cats, topProd, wh, segs, stock, dow, countries] = await Promise.all([
    fetch('/api/kpis').then(r=>r.json()),
    fetch('/api/monthly_revenue').then(r=>r.json()),
    fetch('/api/category_revenue').then(r=>r.json()),
    fetch('/api/top_products').then(r=>r.json()),
    fetch('/api/warehouse_performance').then(r=>r.json()),
    fetch('/api/customer_segments').then(r=>r.json()),
    fetch('/api/stock_health').then(r=>r.json()),
    fetch('/api/daily_orders').then(r=>r.json()),
    fetch('/api/top_countries').then(r=>r.json()),
  ]);

  renderKPIs(kpis);
  renderOverviewCharts(monthly, cats, dow, wh);
  renderRevenueCharts(monthly, cats, countries);
  renderCustomerCharts(segs, countries);
  renderProductCharts(topProd, cats);
  renderWarehouseCharts(wh, stock);
  loadAlerts();
}

// ─── KPIs ─────────────────────────────────────────
function renderKPIs(d) {
  document.getElementById('k-revenue').textContent   = fmt(d.total_revenue);
  document.getElementById('k-invoices').textContent  = fmtN(d.total_invoices);
  document.getElementById('k-customers').textContent = fmtN(d.total_customers);
  document.getElementById('k-aov').textContent       = fmt(d.avg_order_value);
  document.getElementById('k-lowstock').textContent  = fmtN(d.low_stock_items);
  document.getElementById('k-cancels').textContent   = fmtN(d.cancellations);
  document.getElementById('k-refunds').textContent   = 'Total refunds: ' + fmt(d.refunds);
  document.getElementById('k-range').textContent     = d.date_range;
  document.getElementById('date-range').textContent  = d.date_range;
}

// ─── OVERVIEW ─────────────────────────────────────
function renderOverviewCharts(monthly, cats, dow, wh) {
  // Monthly line
  mkChart('chart-monthly', 'line', {
    labels: monthly.month,
    datasets: [{
      label: 'Revenue',
      data: monthly.revenue,
      borderColor: C.accent,
      backgroundColor: 'rgba(79,142,247,0.1)',
      fill: true,
      tension: 0.4,
      pointRadius: 3,
    }]
  }, { plugins: { legend: { display: false } }, scales: DEF.scales });

  // Category donut
  mkChart('chart-category-donut', 'doughnut', {
    labels: cats.category,
    datasets: [{ data: cats.revenue, backgroundColor: C.palette, borderWidth: 2, borderColor: '#1A2236' }]
  }, { plugins: { legend: { position: 'right', labels: { color:'#94A3B8', font:{size:10} } } }, scales:{} });

  // Day of week bar
  mkChart('chart-dow', 'bar', {
    labels: dow.day_name,
    datasets: [{
      label: 'Revenue',
      data: dow.revenue,
      backgroundColor: dow.day_name.map(d => ['Saturday','Sunday'].includes(d) ? C.red : C.accent),
      borderRadius: 4,
    }]
  }, { plugins:{ legend:{display:false} }, scales: DEF.scales });

  // Warehouse pie
  mkChart('chart-wh-pie', 'pie', {
    labels: wh.warehouse_name,
    datasets: [{ data: wh.revenue, backgroundColor: C.palette, borderWidth: 2, borderColor:'#1A2236' }]
  }, { plugins:{ legend:{ position:'right', labels:{color:'#94A3B8',font:{size:9}} } }, scales:{} });
}

// ─── REVENUE ──────────────────────────────────────
function renderRevenueCharts(monthly, cats, countries) {
  // Dual axis
  mkChart('chart-rev-dual', 'bar', {
    labels: monthly.month,
    datasets: [
      { type:'bar',  label:'Invoices', data: monthly.invoices, backgroundColor:'rgba(79,142,247,0.35)', yAxisID:'y', borderRadius:3 },
      { type:'line', label:'Revenue',  data: monthly.revenue,  borderColor:C.green, backgroundColor:'transparent', yAxisID:'y1', tension:0.4, pointRadius:3 },
    ]
  }, {
    scales: {
      x:  { ticks:{color:'#64748B',font:{size:9}}, grid:{color:'rgba(255,255,255,0.04)'} },
      y:  { position:'left',  ticks:{color:C.accent,font:{size:9}}, grid:{color:'rgba(255,255,255,0.04)'} },
      y1: { position:'right', ticks:{color:C.green, font:{size:9}}, grid:{display:false} },
    }
  });

  // Category bar
  mkChart('chart-cat-bar', 'bar', {
    labels: cats.category,
    datasets: [{ label:'Revenue', data: cats.revenue, backgroundColor: C.palette, borderRadius:4 }]
  }, { indexAxis:'y', plugins:{legend:{display:false}}, scales:{
    x: { ticks:{color:'#64748B',font:{size:9}}, grid:{color:'rgba(255,255,255,0.04)'} },
    y: { ticks:{color:'#94A3B8',font:{size:10}}, grid:{display:false} }
  }});

  // Countries
  mkChart('chart-countries', 'bar', {
    labels: countries.country,
    datasets: [{ label:'Revenue', data: countries.revenue,
      backgroundColor: countries.country.map(c => c==='United Kingdom' ? C.red : C.accent),
      borderRadius:4
    }]
  }, { indexAxis:'y', plugins:{legend:{display:false}}, scales:{
    x: { ticks:{color:'#64748B',font:{size:9}}, grid:{color:'rgba(255,255,255,0.04)'} },
    y: { ticks:{color:'#94A3B8',font:{size:9}}, grid:{display:false} }
  }});
}

// ─── CUSTOMERS ────────────────────────────────────
function renderCustomerCharts(segs, countries) {
  const segColors = {'Platinum':'#B9935A','Gold':'#D4AF37','Silver':'#A8A9AD','Bronze':'#CD7F32'};
  const bgs = segs.customer_segment.map(s => segColors[s] || C.accent);

  mkChart('chart-seg-donut', 'doughnut', {
    labels: segs.customer_segment,
    datasets:[{ data: segs.customers, backgroundColor: bgs, borderWidth:2, borderColor:'#1A2236' }]
  }, { plugins:{ legend:{position:'right',labels:{color:'#94A3B8',font:{size:11}}} }, scales:{} });

  mkChart('chart-seg-rev', 'bar', {
    labels: segs.customer_segment,
    datasets:[{ label:'Total Revenue', data: segs.revenue, backgroundColor: bgs, borderRadius:6 }]
  }, { plugins:{legend:{display:false}}, scales: DEF.scales });

  mkChart('chart-seg-avg', 'bar', {
    labels: segs.customer_segment,
    datasets:[{ label:'Avg Spend', data: segs.avg_spend, backgroundColor: bgs, borderRadius:6 }]
  }, { plugins:{legend:{display:false}}, scales: DEF.scales });

  mkChart('chart-cust-country', 'bar', {
    labels: countries.country,
    datasets:[{ label:'Revenue', data: countries.revenue,
      backgroundColor: countries.country.map(c => c==='United Kingdom'? C.red: C.accent),
      borderRadius:4
    }]
  }, { indexAxis:'y', plugins:{legend:{display:false}}, scales:{
    x:{ticks:{color:'#64748B',font:{size:9}},grid:{color:'rgba(255,255,255,0.04)'}},
    y:{ticks:{color:'#94A3B8',font:{size:9}},grid:{display:false}}
  }});
}

// ─── PRODUCTS ─────────────────────────────────────
function renderProductCharts(topProd, cats) {
  mkChart('chart-top-prod', 'bar', {
    labels: topProd.product_name.map(n => n.length > 40 ? n.slice(0,40)+'…' : n),
    datasets:[{ label:'Revenue', data: topProd.revenue, backgroundColor: C.palette, borderRadius:4 }]
  }, { indexAxis:'y', plugins:{legend:{display:false}}, scales:{
    x:{ticks:{color:'#64748B',font:{size:9}},grid:{color:'rgba(255,255,255,0.04)'}},
    y:{ticks:{color:'#94A3B8',font:{size:9}},grid:{display:false}}
  }});

  mkChart('chart-prod-units', 'bar', {
    labels: topProd.product_name.map(n => n.length > 40 ? n.slice(0,40)+'…' : n),
    datasets:[{ label:'Units Sold', data: topProd.units, backgroundColor: C.green+'99', borderRadius:4 }]
  }, { indexAxis:'y', plugins:{legend:{display:false}}, scales:{
    x:{ticks:{color:'#64748B',font:{size:9}},grid:{color:'rgba(255,255,255,0.04)'}},
    y:{ticks:{color:'#94A3B8',font:{size:9}},grid:{display:false}}
  }});

  mkChart('chart-cat-polar', 'polarArea', {
    labels: cats.category,
    datasets:[{ data: cats.revenue, backgroundColor: C.palette.map(c=>c+'BB'), borderColor: C.palette, borderWidth:1 }]
  }, { plugins:{ legend:{position:'right',labels:{color:'#94A3B8',font:{size:9}}} }, scales:{
    r:{ ticks:{color:'#64748B',font:{size:8}}, grid:{color:'rgba(255,255,255,0.06)'} }
  }});
}

// ─── WAREHOUSE ────────────────────────────────────
function renderWarehouseCharts(wh, stock) {
  mkChart('chart-wh-rev', 'bar', {
    labels: wh.warehouse_name,
    datasets:[{ label:'Revenue', data: wh.revenue, backgroundColor: C.palette, borderRadius:5 }]
  }, { plugins:{legend:{display:false}}, scales: DEF.scales });

  mkChart('chart-stock-stacked', 'bar', {
    labels: stock.warehouse_name,
    datasets:[
      { label:'In Stock',     data: stock.in_stock,     backgroundColor: C.green+'BB', borderRadius:3 },
      { label:'Low Stock',    data: stock.low_stock,    backgroundColor: C.amber+'BB', borderRadius:3 },
      { label:'Out of Stock', data: stock.out_of_stock, backgroundColor: C.red+'BB',   borderRadius:3 },
    ]
  }, { scales:{
    x:{stacked:true, ticks:{color:'#64748B',font:{size:9}}, grid:{color:'rgba(255,255,255,0.04)'}},
    y:{stacked:true, ticks:{color:'#64748B',font:{size:9}}, grid:{color:'rgba(255,255,255,0.04)'}}
  }});

  mkChart('chart-wh-invoices', 'doughnut', {
    labels: wh.warehouse_name,
    datasets:[{ data: wh.invoices, backgroundColor: C.palette, borderWidth:2, borderColor:'#1A2236' }]
  }, { plugins:{legend:{position:'right',labels:{color:'#94A3B8',font:{size:9}}}}, scales:{} });
}

// ─── ALERTS TABLE ─────────────────────────────────
async function loadAlerts() {
  const data = await fetch('/api/reorder_alerts').then(r=>r.json());
  const tbody = document.getElementById('alert-table-body');
  let outCount = 0, lowCount = 0;
  tbody.innerHTML = data.map(r => {
    if (r.stock_status === 'Out of Stock') outCount++;
    else lowCount++;
    const badge = r.stock_status === 'Out of Stock'
      ? `<span class="badge badge-red">Out of Stock</span>`
      : `<span class="badge badge-amber">Low Stock</span>`;
    return `<tr>
      <td>${r.product_name.slice(0,40)}</td>
      <td><span class="badge badge-blue">${r.category||'—'}</span></td>
      <td>${r.warehouse_name}</td>
      <td style="color:${r.stock_quantity===0?'var(--red)':'var(--amber)'};font-weight:600">${r.stock_quantity}</td>
      <td>${r.reorder_level}</td>
      <td style="color:var(--red);font-weight:600">+${r.units_needed}</td>
      <td>${badge}</td>
    </tr>`;
  }).join('');
  const lo = document.getElementById('al-low');
  const ou = document.getElementById('al-out');
  if (lo) lo.textContent = lowCount;
  if (ou) ou.textContent = outCount;
}

// ─── BOOT ─────────────────────────────────────────
loadAll();
setInterval(loadAll, 60000);
</script>
</body>
</html>
"""

@app.route("/")
def index():
    return render_template_string(DASHBOARD_HTML)

if __name__ == "__main__":
    print(f"\n{'='*55}")
    print(f"  RetailWare Dashboard")
    print(f"{'='*55}")
    print(f"  Open in browser: http://localhost:{DASH_PORT}")
    print(f"  Press Ctrl+C to stop")
    print(f"{'='*55}\n")
    app.run(host="0.0.0.0", port=DASH_PORT, debug=False)