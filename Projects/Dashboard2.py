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

DASHBOARD_HTML = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>RetailWare Dashboard</title>
<script src="https://cdn.jsdelivr.net/npm/chart.js@4.4.0/dist/chart.umd.min.js"></script>
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@300;400;500;600;700;800&display=swap');
*,*::before,*::after{box-sizing:border-box;margin:0;padding:0}
:root{
  --sky1:#F59E0B;--sky2:#FCD34D;--sky3:#D97706;--sky4:#FDE68A;--sky5:#FEF3C7;
  --sky6:#FEF9C3;--sky7:#FFFBEB;--navy:#78350F;--cyan:#B45309;
  --green:#10B981;--red:#EF4444;--amber:#F59E0B;--purple:#8B5CF6;
  --gray:#64748B;--white:#FFFFFF;--border:#FDE68A;--bg:#FEF3C7;
}
body{font-family:'Inter',sans-serif;background:var(--bg);height:100vh;overflow:hidden;font-size:11px;color:var(--navy)}

/* ── SHELL ── */
.shell{display:flex;height:100vh}

/* ── SIDEBAR ── */
.sidebar{
  width:150px;flex-shrink:0;background:#1C0A00;
  display:flex;flex-direction:column;overflow-y:auto;overflow-x:hidden;
  scrollbar-width:thin;scrollbar-color:rgba(245,158,11,0.3) transparent;
}
.brand{padding:12px 10px 8px;border-bottom:1px solid rgba(255,255,255,0.1)}
.brand-box{
  background:#F59E0B;color:#1C0A00;font-size:13px;font-weight:800;
  padding:5px 9px;border-radius:6px;letter-spacing:-0.5px;display:inline-block
}
.brand-sub{color:var(--sky5);font-size:7.5px;margin-top:3px;padding-left:1px;opacity:0.8}
.filter-hdr{
  display:flex;align-items:center;gap:5px;padding:8px 10px 6px;
  color:var(--sky4);font-size:8px;font-weight:700;letter-spacing:1.2px;
  text-transform:uppercase;border-bottom:1px solid rgba(255,255,255,0.07)
}
.fgroup{padding:7px 10px 5px;border-bottom:1px solid rgba(255,255,255,0.06)}
.flabel{
  color:var(--sky5);font-size:7.5px;font-weight:700;letter-spacing:0.8px;
  text-transform:uppercase;margin-bottom:4px;display:flex;justify-content:space-between
}
.flabel em{color:var(--sky4);font-style:normal;font-size:8px;cursor:pointer;opacity:0.7}
.fitem{
  display:flex;align-items:center;gap:5px;padding:2.5px 0;
  color:#A16207;font-size:8.5px;cursor:pointer;transition:color 0.15s
}
.fitem:hover{color:#fff}.fitem.on{color:var(--sky2)}
.fbar{flex:1;height:4px;background:rgba(255,255,255,0.08);border-radius:2px;overflow:hidden}
.fbar-fill{height:100%;border-radius:2px}
.nav-bot{
  margin-top:auto;padding:8px 10px;display:flex;gap:6px;
  border-top:1px solid rgba(255,255,255,0.1)
}
.nicon{
  width:28px;height:28px;border-radius:7px;display:flex;align-items:center;
  justify-content:center;cursor:pointer;font-size:13px;
  background:rgba(255,255,255,0.07);color:var(--sky4);transition:background 0.15s
}
.nicon:hover{background:rgba(245,158,11,0.3)}
.nicon.on{background:#F59E0B;color:#1C0A00}

/* ── MAIN ── */
.main{
  flex:1;overflow-y:auto;overflow-x:hidden;padding:10px 12px;
  display:flex;flex-direction:column;gap:9px;
  scrollbar-width:thin;scrollbar-color:var(--sky4) transparent
}

/* ── KPI ROW ── */
.kpi-row{display:grid;grid-template-columns:repeat(4,1fr);gap:9px}
.kcard{
  background:#fff;border-radius:10px;padding:11px 12px;
  box-shadow:0 1px 5px rgba(12,74,110,0.09);border:1px solid var(--border);
  display:flex;align-items:flex-start;justify-content:space-between;
  position:relative;overflow:hidden
}
.kcard::after{
  content:'';position:absolute;top:0;left:0;right:0;height:3px;background:#F59E0B
}
.kcard.g::after{background:var(--green)}
.kcard.a::after{background:var(--amber)}
.kcard.c::after{background:var(--cyan)}
.kval{font-size:20px;font-weight:800;color:var(--navy);line-height:1;margin-bottom:2px}
.klbl{font-size:7.5px;text-transform:uppercase;letter-spacing:0.9px;color:var(--gray);font-weight:600}
.kico{
  width:34px;height:34px;border-radius:9px;display:flex;align-items:center;
  justify-content:center;font-size:19px;background:#F59E0B;flex-shrink:0;
  box-shadow:0 2px 8px rgba(245,158,11,0.5);
}
.kcard.g .kico{background:#10B981;box-shadow:0 2px 8px rgba(16,185,129,0.5)}
.kcard.a .kico{background:#EF4444;box-shadow:0 2px 8px rgba(239,68,68,0.5)}
.kcard.c .kico{background:#8B5CF6;box-shadow:0 2px 8px rgba(139,92,246,0.5)}

/* ── CHART CARDS ── */
.row{display:grid;gap:9px}
.r3{grid-template-columns:1.8fr 1fr 1fr}
.r4{grid-template-columns:1fr 1fr 1fr 1fr}
.r2{grid-template-columns:1.2fr 1fr}
.r2b{grid-template-columns:1fr 1.5fr}
.r5{grid-template-columns:1fr 1fr 1fr 1fr 1fr}
.ccard{
  background:#fff;border-radius:10px;padding:11px 12px;
  box-shadow:0 1px 5px rgba(12,74,110,0.09);border:1px solid var(--border);
  display:flex;flex-direction:column
}
.ctitle{
  font-size:8px;font-weight:700;text-transform:uppercase;
  letter-spacing:0.9px;color:var(--gray);margin-bottom:8px;
  display:flex;align-items:center;justify-content:space-between;flex-shrink:0
}
.cleg{display:flex;gap:8px;font-size:7px;color:var(--gray)}
.dot{
  width:7px;height:7px;border-radius:50%;display:inline-block;
  margin-right:2px;vertical-align:middle
}
.cwrap{flex:1;position:relative;min-height:0}

/* donut center */
.dcenter{
  position:absolute;top:50%;left:50%;transform:translate(-50%,-50%);
  text-align:center;pointer-events:none
}
.dval{font-size:13px;font-weight:800;color:var(--navy);line-height:1}
.dsub{font-size:6.5px;color:var(--gray);margin-top:1px}

/* ── TABLE ── */
.stable{width:100%;border-collapse:collapse;font-size:8px}
.stable th{
  text-align:left;padding:4px 6px;color:var(--gray);font-size:7px;
  font-weight:700;text-transform:uppercase;letter-spacing:0.5px;
  border-bottom:1px solid var(--border);white-space:nowrap
}
.stable td{padding:4px 6px;border-bottom:1px solid #F0F9FF;color:var(--navy)}
.stable tr:last-child td{border-bottom:none}
.stable tr:hover td{background:var(--sky7)}
.bcell{display:flex;align-items:center;gap:4px}
.mbar{height:5px;border-radius:3px;min-width:2px}
.badge{
  display:inline-block;padding:1px 5px;border-radius:8px;
  font-size:7px;font-weight:600
}
.badge.up{background:#DCFCE7;color:#059669}
.badge.dn{background:#FEE2E2;color:#DC2626}
.badge.med{background:#FEF3C7;color:#92400E}
</style>
</head>
<body>
<div class="shell">

<!-- ══ SIDEBAR ══ -->
<aside class="sidebar">
  <div class="brand">
    <div class="brand-box">RetailWare</div>
    <div class="brand-sub">Warehouse Analytics</div>
  </div>
  <div class="filter-hdr">
    <svg width="9" height="9" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5"><polygon points="22 3 2 3 10 12.46 10 19 14 21 14 12.46 22 3"/></svg>
    FILTER PANEL
  </div>

  <div class="fgroup">
    <div class="flabel">Outlet Size <em>≡</em></div>
    <div class="fitem on"><div class="fbar"><div class="fbar-fill" style="width:100%;background:#F59E0B"></div></div>High</div>
    <div class="fitem"><div class="fbar"><div class="fbar-fill" style="width:62%;background:#FCD34D"></div></div>Medium</div>
    <div class="fitem"><div class="fbar"><div class="fbar-fill" style="width:38%;background:#FDE68A"></div></div>Small</div>
  </div>

  <div class="fgroup">
    <div class="flabel">Outlet Location <em>≡</em></div>
    <div class="fitem on">Tier 1</div>
    <div class="fitem">Tier 2</div>
    <div class="fitem">Tier 3</div>
  </div>

  <div class="fgroup">
    <div class="flabel">Item Type <em>≡</em></div>
    <div class="fitem on">General</div>
    <div class="fitem">Seasonal</div>
    <div class="fitem">Kitchen</div>
    <div class="fitem">Breads</div>
    <div class="fitem">Breakfast</div>
    <div class="fitem">Canned</div>
    <div class="fitem">Dairy</div>
    <div class="fitem">Frozen Foods</div>
  </div>

  <div class="nav-bot">
    <div class="nicon on">🏠</div>
    <div class="nicon">🗄️</div>
  </div>
</aside>

<!-- ══ MAIN ══ -->
<main class="main">

  <!-- KPI CARDS -->
  <div class="kpi-row">
    <div class="kcard">
      <div>
        <div class="kval">£8.42M</div>
        <div class="klbl">Total Sales</div>
      </div>
      <div class="kico">📈</div>
    </div>
    <div class="kcard g">
      <div>
        <div class="kval">£372</div>
        <div class="klbl">Avg Sales</div>
      </div>
      <div class="kico">💰</div>
    </div>
    <div class="kcard a">
      <div>
        <div class="kval">22,625</div>
        <div class="klbl">No of Items</div>
      </div>
      <div class="kico">📦</div>
    </div>
    <div class="kcard c">
      <div>
        <div class="kval">4.2</div>
        <div class="klbl">Avg Rating</div>
      </div>
      <div class="kico">⭐</div>
    </div>
  </div>

  <!-- ROW 2: Trend + Fat Content donut + Item Type bar -->
  <div class="row r3">

    <!-- Outlet Establishment / Revenue Trend -->
    <div class="ccard">
      <div class="ctitle">
        OUTLET ESTABLISHMENT
        <div class="cleg">
          <span><span class="dot" style="background:#F59E0B"></span>Revenue</span>
          <span><span class="dot" style="background:#FEF3C7"></span>Invoices</span>
        </div>
      </div>
      <div class="cwrap" style="height:115px"><canvas id="cTrend"></canvas></div>
    </div>

    <!-- Fat Content = Stock Status donut -->
    <div class="ccard">
      <div class="ctitle">FAT CONTENT</div>
      <div class="cwrap" style="height:115px;position:relative">
        <canvas id="cFat"></canvas>
        <div class="dcenter"><div class="dval">100%</div><div class="dsub">In Stock</div></div>
      </div>
    </div>

    <!-- Item Type horizontal bar -->
    <div class="ccard">
      <div class="ctitle">ITEM TYPE</div>
      <div class="cwrap" style="height:115px"><canvas id="cItem"></canvas></div>
    </div>

  </div>

  <!-- ROW 3: Outlet Size donut + Fat by Outlet stacked + Outlet Location donut + Outlet Type table -->
  <div class="row" style="grid-template-columns:1fr 1.5fr 1fr 1.6fr;gap:9px">

    <!-- Outlet Size -->
    <div class="ccard">
      <div class="ctitle">OUTLET SIZE
        <div class="cleg">
          <span><span class="dot" style="background:#F59E0B"></span>High</span>
          <span><span class="dot" style="background:#FCD34D"></span>Med</span>
          <span><span class="dot" style="background:#FEF3C7"></span>Small</span>
        </div>
      </div>
      <div class="cwrap" style="height:120px;position:relative">
        <canvas id="cSize"></canvas>
        <div class="dcenter"><div class="dval">£444K</div><div class="dsub">High · 43%</div></div>
      </div>
    </div>

    <!-- Fat by Outlet = Revenue by Warehouse stacked bar -->
    <div class="ccard">
      <div class="ctitle">FAT BY OUTLET
        <div class="cleg">
          <span><span class="dot" style="background:#F59E0B"></span>Low Fat</span>
          <span><span class="dot" style="background:#FDE68A"></span>Regular</span>
        </div>
      </div>
      <div class="cwrap" style="height:120px"><canvas id="cFatOut"></canvas></div>
    </div>

    <!-- Outlet Location donut -->
    <div class="ccard">
      <div class="ctitle">OUTLET LOCATION</div>
      <div class="cwrap" style="height:120px;position:relative">
        <canvas id="cLoc"></canvas>
        <div class="dcenter"><div class="dval">£307K</div><div class="dsub">Tier 1 · 42%</div></div>
      </div>
    </div>

    <!-- Outlet Type table -->
    <div class="ccard">
      <div class="ctitle">OUTLET TYPE</div>
      <div style="overflow:auto;flex:1">
        <table class="stable">
          <thead>
            <tr>
              <th>Outlet Type</th>
              <th>Total Sales</th>
              <th>Avg Sales</th>
              <th>No. Items</th>
            </tr>
          </thead>
          <tbody id="outletTableBody"></tbody>
        </table>
      </div>
    </div>

  </div>

  <!-- ROW 4: Top Products + Customer Segments + Country Revenue + Cancellations -->
  <div class="row r4">

    <!-- Top Products bar -->
    <div class="ccard">
      <div class="ctitle">TOP PRODUCTS</div>
      <div class="cwrap" style="height:110px"><canvas id="cTopProd"></canvas></div>
    </div>

    <!-- Customer Segments donut -->
    <div class="ccard">
      <div class="ctitle">CUSTOMER SEGMENTS</div>
      <div class="cwrap" style="height:110px;position:relative">
        <canvas id="cSeg"></canvas>
        <div class="dcenter"><div class="dval">4,338</div><div class="dsub">Customers</div></div>
      </div>
    </div>

    <!-- Country Revenue bar -->
    <div class="ccard">
      <div class="ctitle">TOP COUNTRIES</div>
      <div class="cwrap" style="height:110px"><canvas id="cCountry"></canvas></div>
    </div>

    <!-- Stock Health stacked -->
    <div class="ccard">
      <div class="ctitle">STOCK HEALTH
        <div class="cleg">
          <span><span class="dot" style="background:#10B981"></span>In</span>
          <span><span class="dot" style="background:#F59E0B"></span>Low</span>
          <span><span class="dot" style="background:#EF4444"></span>Out</span>
        </div>
      </div>
      <div class="cwrap" style="height:110px"><canvas id="cStock"></canvas></div>
    </div>

  </div>

</main>
</div>

<script>
// ── PALETTE ──────────────────────────────────
const SKY  = ['#F59E0B','#FCD34D','#D97706','#FDE68A','#FEF3C7','#B45309','#92400E','#451A03'];
const DEF_AXES = {
  x:{ ticks:{color:'#A16207',font:{size:8}}, grid:{color:'rgba(253,230,138,0.5)'} },
  y:{ ticks:{color:'#A16207',font:{size:8}}, grid:{color:'rgba(253,230,138,0.5)'} }
};
const DEF_PLUG = { legend:{display:false}, tooltip:{bodyFont:{size:9},titleFont:{size:9}} };

Chart.defaults.font.family = 'Inter';

// ── TREND LINE CHART ─────────────────────────
new Chart(document.getElementById('cTrend'), {
  type:'line',
  data:{
    labels:['2009','2010','2011','2012','2013','2014','2015','2016','2017','2018','2019','2020'],
    datasets:[
      {
        label:'Revenue (£K)',
        data:[580,620,590,670,730,780,820,750,810,880,920,970],
        borderColor:'#F59E0B',backgroundColor:'rgba(245,158,11,0.15)',
        fill:true,tension:0.4,pointRadius:3,pointBackgroundColor:'#F59E0B',borderWidth:2
      },
      {
        label:'Invoices',
        data:[310,330,350,360,380,420,430,410,440,470,480,510],
        borderColor:'#FEF3C7',backgroundColor:'transparent',
        tension:0.4,pointRadius:2,borderWidth:1.5,borderDash:[4,3]
      }
    ]
  },
  options:{
    responsive:true,maintainAspectRatio:false,
    plugins:{...DEF_PLUG, legend:{display:false}},
    scales:{
      x:{...DEF_AXES.x, ticks:{...DEF_AXES.x.ticks, maxRotation:0}},
      y:{...DEF_AXES.y, ticks:{...DEF_AXES.y.ticks, callback:v=>v+'K'}}
    }
  }
});

// ── FAT CONTENT = STOCK STATUS DONUT ─────────
new Chart(document.getElementById('cFat'), {
  type:'doughnut',
  data:{
    labels:['Low Fat','Regular'],
    datasets:[{
      data:[35,65],
      backgroundColor:['#F59E0B','#FDE68A'],
      borderWidth:2,borderColor:'#fff',hoverOffset:4
    }]
  },
  options:{
    responsive:true,maintainAspectRatio:false,cutout:'68%',
    plugins:{
      legend:{display:true,position:'bottom',labels:{font:{size:8},color:'#92400E',padding:8,boxWidth:8}},
      tooltip:{bodyFont:{size:9}}
    }
  }
});

// ── ITEM TYPE HORIZONTAL BAR ─────────────────
new Chart(document.getElementById('cItem'), {
  type:'bar',
  data:{
    labels:['Fruits & Veg','Snack Foods','Household','Frozen Foods','Dairy','Canned','Baking','Health','Meat','Soft Drinks'],
    datasets:[{
      label:'Sales (£K)',
      data:[178,156,136,114,101,81,60,55,39,26],
      backgroundColor: SKY.map((c,i)=>i<5?'#F59E0B':'#FCD34D'),
      borderRadius:3,borderSkipped:false
    }]
  },
  options:{
    indexAxis:'y',responsive:true,maintainAspectRatio:false,
    plugins:{...DEF_PLUG},
    scales:{
      x:{...DEF_AXES.x,ticks:{...DEF_AXES.x.ticks,callback:v=>v+'K'}},
      y:{...DEF_AXES.y,ticks:{...DEF_AXES.y.ticks,font:{size:7.5}}}
    }
  }
});

// ── OUTLET SIZE DONUT ────────────────────────
new Chart(document.getElementById('cSize'), {
  type:'doughnut',
  data:{
    labels:['High','Medium','Small'],
    datasets:[{
      data:[44, 24, 32],
      backgroundColor:['#F59E0B','#FCD34D','#FEF3C7'],
      borderWidth:2,borderColor:'#fff',hoverOffset:4
    }]
  },
  options:{
    responsive:true,maintainAspectRatio:false,cutout:'65%',
    plugins:{
      legend:{display:true,position:'bottom',labels:{font:{size:7.5},color:'#92400E',padding:6,boxWidth:7}},
      tooltip:{bodyFont:{size:9}}
    }
  }
});

// ── FAT BY OUTLET = REVENUE BY WAREHOUSE STACKED ──
new Chart(document.getElementById('cFatOut'), {
  type:'bar',
  data:{
    labels:['Tier 3','Tier 2','Tier 1'],
    datasets:[
      {
        label:'Low Fat',
        data:[185, 254, 396],
        backgroundColor:'#F59E0B',borderRadius:3,stack:'s'
      },
      {
        label:'Regular',
        data:[130, 212, 310],
        backgroundColor:'#FDE68A',borderRadius:3,stack:'s'
      }
    ]
  },
  options:{
    indexAxis:'y',responsive:true,maintainAspectRatio:false,
    plugins:{legend:{display:false}},
    scales:{
      x:{...DEF_AXES.x,stacked:true,ticks:{...DEF_AXES.x.ticks,callback:v=>v+'K'}},
      y:{...DEF_AXES.y,stacked:true}
    }
  }
});

// ── OUTLET LOCATION DONUT ────────────────────
new Chart(document.getElementById('cLoc'), {
  type:'doughnut',
  data:{
    labels:['Tier 1','Tier 2','Tier 3'],
    datasets:[{
      data:[307, 285, 208],
      backgroundColor:['#D97706','#F59E0B','#FCD34D'],
      borderWidth:2,borderColor:'#fff',hoverOffset:4
    }]
  },
  options:{
    responsive:true,maintainAspectRatio:false,cutout:'65%',
    plugins:{
      legend:{display:true,position:'bottom',labels:{font:{size:7.5},color:'#92400E',padding:6,boxWidth:7}},
      tooltip:{bodyFont:{size:9}}
    }
  }
});

// ── OUTLET TYPE TABLE ────────────────────────
const outletData = [
  {type:'Supermarket Type 1', total:'£787K', avg:'$141', items:'5577', trend:'up'},
  {type:'Supermarket Type 2', total:'£501K', avg:'$142', items:'928',  trend:'up'},
  {type:'Supermarket Type 3', total:'£200K', avg:'$140', items:'935',  trend:'med'},
  {type:'Grocery Store',      total:'£152K', avg:'$140', items:'1083', trend:'dn'},
];
const tbody = document.getElementById('outletTableBody');
outletData.forEach(r=>{
  const cls = r.trend==='up'?'up':r.trend==='dn'?'dn':'med';
  tbody.innerHTML += `<tr>
    <td>${r.type}</td>
    <td><b>${r.total}</b></td>
    <td>${r.avg}</td>
    <td><span class="badge ${cls}">${r.items}</span></td>
  </tr>`;
});

// ── TOP PRODUCTS HORIZONTAL BAR ──────────────
new Chart(document.getElementById('cTopProd'), {
  type:'bar',
  data:{
    labels:['Regency Tea Plate','Paper Craft','White Metal','Lunch Bag','Rabbit Night','Retrospot Bag','Garden Fairy'],
    datasets:[{
      label:'Revenue (£K)',
      data:[280,225,198,173,155,132,110],
      backgroundColor:['#F59E0B','#D97706','#FCD34D','#B45309','#FDE68A','#92400E','#FEF3C7'],
      borderRadius:3,borderSkipped:false
    }]
  },
  options:{
    indexAxis:'y',responsive:true,maintainAspectRatio:false,
    plugins:{...DEF_PLUG},
    scales:{
      x:{...DEF_AXES.x,ticks:{...DEF_AXES.x.ticks,callback:v=>v+'K'}},
      y:{...DEF_AXES.y,ticks:{...DEF_AXES.y.ticks,font:{size:7.5}}}
    }
  }
});

// ── CUSTOMER SEGMENTS DONUT ──────────────────
new Chart(document.getElementById('cSeg'), {
  type:'doughnut',
  data:{
    labels:['Platinum','Gold','Silver','Bronze'],
    datasets:[{
      data:[8, 22, 45, 25],
      backgroundColor:['#D97706','#F59E0B','#FCD34D','#FEF3C7'],
      borderWidth:2,borderColor:'#fff',hoverOffset:4
    }]
  },
  options:{
    responsive:true,maintainAspectRatio:false,cutout:'65%',
    plugins:{
      legend:{display:true,position:'bottom',labels:{font:{size:7.5},color:'#92400E',padding:5,boxWidth:7}},
      tooltip:{bodyFont:{size:9}}
    }
  }
});

// ── TOP COUNTRIES BAR ─────────────────────────
new Chart(document.getElementById('cCountry'), {
  type:'bar',
  data:{
    labels:['UK','Germany','France','Netherlands','Australia','Switzerland','Spain','Belgium'],
    datasets:[{
      label:'Revenue (£K)',
      data:[7120,312,198,156,112,98,87,73],
      backgroundColor:['#EF4444','#F59E0B','#F59E0B','#F59E0B','#F59E0B','#FCD34D','#FCD34D','#FCD34D'],
      borderRadius:3
    }]
  },
  options:{
    responsive:true,maintainAspectRatio:false,
    plugins:{...DEF_PLUG},
    scales:{
      x:{...DEF_AXES.x,ticks:{...DEF_AXES.x.ticks,maxRotation:35,font:{size:7.5}}},
      y:{...DEF_AXES.y,ticks:{...DEF_AXES.y.ticks,callback:v=>v+'K'}}
    }
  }
});

// ── STOCK HEALTH STACKED BAR ─────────────────
new Chart(document.getElementById('cStock'), {
  type:'bar',
  data:{
    labels:['WH-UK','EU-W','EU-S','EU-N','EU-E','APAC','AMER'],
    datasets:[
      {label:'In Stock',    data:[210,95,60,48,32,40,20], backgroundColor:'#10B981',borderRadius:2,stack:'s'},
      {label:'Low Stock',   data:[48, 22,14,10, 7, 9, 5], backgroundColor:'#F59E0B',borderRadius:2,stack:'s'},
      {label:'Out of Stock',data:[12,  5, 4, 3, 2, 2, 1], backgroundColor:'#EF4444',borderRadius:2,stack:'s'}
    ]
  },
  options:{
    responsive:true,maintainAspectRatio:false,
    plugins:{legend:{display:false}},
    scales:{
      x:{...DEF_AXES.x,stacked:true,ticks:{...DEF_AXES.x.ticks,font:{size:7.5}}},
      y:{...DEF_AXES.y,stacked:true}
    }
  }
});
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