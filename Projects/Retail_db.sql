-- =================================================================
-- RETAIL WAREHOUSE MANAGEMENT SYSTEM
-- Complete MySQL Schema
-- Dataset: Kaggle "Online Retail II"
-- =================================================================
-- HOW TO USE:
--   1. Open MySQL Workbench
--   2. Connect to your local server
--   3. Run this ENTIRE script (Ctrl+Shift+Enter)
--   4. Then run: python etl_pipeline.py
-- =================================================================


-- =================================================================
-- 0. DATABASE SETUP
-- =================================================================

-- DROP DATABASE IF EXISTS retail_warehouse_db;-- 

CREATE DATABASE retail_warehouse_db
    CHARACTER SET utf8mb4
    COLLATE utf8mb4_unicode_ci;

USE retail_warehouse_db;


-- =================================================================
-- 1. DIMENSION TABLES
--    These hold the "master" data that fact tables reference.
--    Always create these BEFORE the fact tables.
-- =================================================================

-- ── 1a. warehouses ───────────────────────────────────────────
CREATE TABLE warehouses (
    warehouse_id    VARCHAR(20)   NOT NULL,
    warehouse_name  VARCHAR(100)  NOT NULL,
    region          VARCHAR(50)   NOT NULL,
    created_at      TIMESTAMP     NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at      TIMESTAMP     NOT NULL DEFAULT CURRENT_TIMESTAMP
                                           ON UPDATE CURRENT_TIMESTAMP,

    CONSTRAINT pk_warehouses PRIMARY KEY (warehouse_id)
);

-- ── 1b. products ─────────────────────────────────────────────
CREATE TABLE products (
    product_code    VARCHAR(20)   NOT NULL,
    product_name    VARCHAR(250)  NOT NULL,
    category        VARCHAR(60)   NOT NULL DEFAULT 'General',
    unit_price      DECIMAL(10,2) NOT NULL DEFAULT 0.00,
    is_active       TINYINT(1)    NOT NULL DEFAULT 1,
    created_at      TIMESTAMP     NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at      TIMESTAMP     NOT NULL DEFAULT CURRENT_TIMESTAMP
                                           ON UPDATE CURRENT_TIMESTAMP,

    CONSTRAINT pk_products PRIMARY KEY (product_code),
    CONSTRAINT chk_product_price CHECK (unit_price >= 0)
);

-- ── 1c. customers ────────────────────────────────────────────
CREATE TABLE customers (
    customer_id        VARCHAR(20)    NOT NULL,
    country            VARCHAR(60)    NOT NULL DEFAULT 'Unknown',
    first_purchase     DATE               NULL,
    last_purchase      DATE               NULL,
    total_orders       INT            NOT NULL DEFAULT 0,
    total_spent        DECIMAL(14,2)  NOT NULL DEFAULT 0.00,
    customer_segment   ENUM(
                           'Bronze',
                           'Silver',
                           'Gold',
                           'Platinum',
                           'nan'          -- catches pandas NaN-as-string edge case
                       )              NOT NULL DEFAULT 'Bronze',
    created_at         TIMESTAMP      NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at         TIMESTAMP      NOT NULL DEFAULT CURRENT_TIMESTAMP
                                               ON UPDATE CURRENT_TIMESTAMP,

    CONSTRAINT pk_customers PRIMARY KEY (customer_id),
    CONSTRAINT chk_customer_spent  CHECK (total_spent  >= 0),
    CONSTRAINT chk_customer_orders CHECK (total_orders >= 0)
);


-- =================================================================
-- 2. FACT TABLES
--    These hold transactional / event data.
--    Always created AFTER dimension tables they reference.
-- =================================================================

-- ── 2a. inventory ────────────────────────────────────────────
CREATE TABLE inventory (
    inventory_id      VARCHAR(15)    NOT NULL,
    product_code      VARCHAR(20)    NOT NULL,
    warehouse_id      VARCHAR(20)    NOT NULL,
    stock_quantity    INT            NOT NULL DEFAULT 0,
    reorder_level     INT            NOT NULL DEFAULT 10,
    stock_status      ENUM(
                          'In Stock',
                          'Low Stock',
                          'Out of Stock'
                      )              NOT NULL DEFAULT 'In Stock',
    total_units_sold  INT            NOT NULL DEFAULT 0,
    last_order_date   DATE               NULL,
    created_at        TIMESTAMP      NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at        TIMESTAMP      NOT NULL DEFAULT CURRENT_TIMESTAMP
                                             ON UPDATE CURRENT_TIMESTAMP,

    CONSTRAINT pk_inventory     PRIMARY KEY (inventory_id),
    CONSTRAINT uq_inv_prod_wh   UNIQUE      (product_code, warehouse_id),
    CONSTRAINT fk_inv_product   FOREIGN KEY (product_code)
                                REFERENCES  products(product_code)
                                ON UPDATE CASCADE ON DELETE RESTRICT,
    CONSTRAINT fk_inv_warehouse FOREIGN KEY (warehouse_id)
                                REFERENCES  warehouses(warehouse_id)
                                ON UPDATE CASCADE ON DELETE RESTRICT,
    CONSTRAINT chk_inv_stock    CHECK (stock_quantity  >= 0),
    CONSTRAINT chk_inv_reorder  CHECK (reorder_level   >= 0)
);

-- ── 2b. orders ───────────────────────────────────────────────
CREATE TABLE orders (
    order_row_id        BIGINT         NOT NULL AUTO_INCREMENT,
    invoice_id          VARCHAR(20)    NOT NULL,
    customer_id         VARCHAR(20)    NOT NULL DEFAULT 'GUEST',
    product_code        VARCHAR(20)    NOT NULL,
    warehouse_id        VARCHAR(20)    NOT NULL DEFAULT 'WH-OTHER',
    quantity            INT            NOT NULL,
    unit_price          DECIMAL(10,2)  NOT NULL,
    total_amount        DECIMAL(14,2)  NOT NULL,
    order_date          DATE           NOT NULL,
    order_size_category VARCHAR(25)        NULL,
    created_at          TIMESTAMP      NOT NULL DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT pk_orders        PRIMARY KEY (order_row_id),
    CONSTRAINT fk_ord_product   FOREIGN KEY (product_code)
                                REFERENCES  products(product_code)
                                ON UPDATE CASCADE ON DELETE RESTRICT,
    CONSTRAINT fk_ord_warehouse FOREIGN KEY (warehouse_id)
                                REFERENCES  warehouses(warehouse_id)
                                ON UPDATE CASCADE ON DELETE RESTRICT,
    CONSTRAINT chk_ord_qty      CHECK (quantity    >  0),
    CONSTRAINT chk_ord_price    CHECK (unit_price  >= 0),
    CONSTRAINT chk_ord_total    CHECK (total_amount >= 0)
);

-- ── 2c. cancellations ────────────────────────────────────────
CREATE TABLE cancellations (
    id              BIGINT         NOT NULL AUTO_INCREMENT,
    invoice_id      VARCHAR(20)    NOT NULL,
    product_code    VARCHAR(20)        NULL,
    description     VARCHAR(255)       NULL,
    quantity        INT            NOT NULL DEFAULT 0,
    cancelled_date  DATE               NULL,
    unit_price      DECIMAL(10,2)  NOT NULL DEFAULT 0.00,
    customer_id     VARCHAR(20)    NOT NULL DEFAULT 'GUEST',
    country         VARCHAR(60)        NULL,
    refund_amount   DECIMAL(14,2)  NOT NULL DEFAULT 0.00,
    created_at      TIMESTAMP      NOT NULL DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT pk_cancellations PRIMARY KEY (id),
    CONSTRAINT chk_can_qty      CHECK (quantity      >= 0),
    CONSTRAINT chk_can_refund   CHECK (refund_amount >= 0)
);

-- ── 2d. audit_log  (tracks every INSERT/UPDATE on orders) ────
-- NOTE: MySQL does not allow USER() as a column DEFAULT because it is
-- a runtime function, not a constant expression. The performed_by column
-- is populated explicitly inside each trigger using USER().
CREATE TABLE audit_log (
    log_id          BIGINT         NOT NULL AUTO_INCREMENT,
    event_time      TIMESTAMP      NOT NULL DEFAULT CURRENT_TIMESTAMP,
    table_name      VARCHAR(50)    NOT NULL,
    action_type     ENUM('INSERT','UPDATE','DELETE') NOT NULL,
    record_id       VARCHAR(50)    NOT NULL,
    changed_field   VARCHAR(50)        NULL,
    old_value       TEXT               NULL,
    new_value       TEXT               NULL,
    performed_by    VARCHAR(80)    NOT NULL DEFAULT 'system',  -- overridden by triggers

    CONSTRAINT pk_audit PRIMARY KEY (log_id)
);


-- =================================================================
-- 3. INDEXES  (for fast queries on large tables)
-- =================================================================

-- orders table
CREATE INDEX idx_orders_invoice_id   ON orders (invoice_id);
CREATE INDEX idx_orders_customer_id  ON orders (customer_id);
CREATE INDEX idx_orders_product_code ON orders (product_code);
CREATE INDEX idx_orders_warehouse_id ON orders (warehouse_id);
CREATE INDEX idx_orders_order_date   ON orders (order_date);
CREATE INDEX idx_orders_month        ON orders (order_date, invoice_id);  -- covers monthly aggregations

-- inventory table
CREATE INDEX idx_inv_product_code    ON inventory (product_code);
CREATE INDEX idx_inv_warehouse_id    ON inventory (warehouse_id);
CREATE INDEX idx_inv_stock_status    ON inventory (stock_status);
CREATE INDEX idx_inv_low_stock       ON inventory (stock_status, stock_quantity);

-- cancellations table
CREATE INDEX idx_can_invoice_id      ON cancellations (invoice_id);
CREATE INDEX idx_can_cancelled_date  ON cancellations (cancelled_date);
CREATE INDEX idx_can_customer_id     ON cancellations (customer_id);

-- customers table
CREATE INDEX idx_cust_country        ON customers (country);
CREATE INDEX idx_cust_segment        ON customers (customer_segment);

-- products table
CREATE INDEX idx_prod_category       ON products (category);


-- =================================================================
-- 4. VIEWS  (pre-built queries you can SELECT from like a table)
-- =================================================================

-- ── 4a. Monthly revenue trend ────────────────────────────────
CREATE OR REPLACE VIEW vw_monthly_revenue AS
SELECT
    DATE_FORMAT(order_date, '%Y-%m')           AS month,
    COUNT(DISTINCT invoice_id)                  AS invoices,
    SUM(quantity)                               AS total_units,
    ROUND(SUM(total_amount), 2)                 AS revenue
FROM   orders
GROUP  BY DATE_FORMAT(order_date, '%Y-%m')
ORDER  BY month;

-- ── 4b. Product revenue summary ──────────────────────────────
CREATE OR REPLACE VIEW vw_product_revenue AS
SELECT
    p.product_code,
    p.product_name,
    p.category,
    p.unit_price                                AS catalogue_price,
    COALESCE(SUM(o.quantity),       0)          AS total_units_sold,
    COALESCE(ROUND(SUM(o.total_amount), 2), 0)  AS total_revenue,
    COALESCE(COUNT(DISTINCT o.invoice_id), 0)   AS total_invoices,
    COALESCE(ROUND(AVG(o.unit_price), 2), 0)    AS avg_sold_price
FROM   products p
LEFT   JOIN orders o ON o.product_code = p.product_code
GROUP  BY p.product_code, p.product_name, p.category, p.unit_price;

-- ── 4c. Warehouse stock health ───────────────────────────────
CREATE OR REPLACE VIEW vw_warehouse_stock_health AS
SELECT
    w.warehouse_id,
    w.warehouse_name,
    w.region,
    COUNT(i.inventory_id)                                           AS total_products,
    SUM(CASE WHEN i.stock_status = 'In Stock'     THEN 1 ELSE 0 END) AS in_stock,
    SUM(CASE WHEN i.stock_status = 'Low Stock'    THEN 1 ELSE 0 END) AS low_stock,
    SUM(CASE WHEN i.stock_status = 'Out of Stock' THEN 1 ELSE 0 END) AS out_of_stock,
    SUM(i.stock_quantity)                                           AS total_units_on_hand
FROM   warehouses w
LEFT   JOIN inventory i ON i.warehouse_id = w.warehouse_id
GROUP  BY w.warehouse_id, w.warehouse_name, w.region;

-- ── 4d. Category summary ─────────────────────────────────────
CREATE OR REPLACE VIEW vw_category_summary AS
SELECT
    p.category,
    COUNT(DISTINCT p.product_code)              AS product_count,
    COALESCE(SUM(o.quantity), 0)                AS total_units_sold,
    COALESCE(ROUND(SUM(o.total_amount), 2), 0)  AS total_revenue,
    COALESCE(ROUND(AVG(o.unit_price), 2), 0)    AS avg_price
FROM   products p
LEFT   JOIN orders o ON o.product_code = p.product_code
GROUP  BY p.category
ORDER  BY total_revenue DESC;

-- ── 4e. Customer lifetime value ──────────────────────────────
CREATE OR REPLACE VIEW vw_customer_ltv AS
SELECT
    c.customer_id,
    c.country,
    c.customer_segment,
    c.first_purchase,
    c.last_purchase,
    DATEDIFF(c.last_purchase, c.first_purchase)  AS days_active,
    c.total_orders,
    ROUND(c.total_spent, 2)                       AS total_spent,
    ROUND(c.total_spent / NULLIF(c.total_orders, 0), 2) AS avg_order_value,
    (
        SELECT COUNT(*) FROM cancellations ca
        WHERE  ca.customer_id = c.customer_id
    )                                             AS total_cancellations
FROM   customers c;

-- ── 4f. Low / out-of-stock alert ─────────────────────────────
CREATE OR REPLACE VIEW vw_reorder_alert AS
SELECT
    i.inventory_id,
    p.product_code,
    p.product_name,
    p.category,
    w.warehouse_name,
    w.region,
    i.stock_quantity,
    i.reorder_level,
    i.stock_status,
    i.total_units_sold,
    i.last_order_date,
    (i.reorder_level - i.stock_quantity) AS units_needed
FROM   inventory i
JOIN   products   p ON p.product_code  = i.product_code
JOIN   warehouses w ON w.warehouse_id  = i.warehouse_id
WHERE  i.stock_status IN ('Low Stock', 'Out of Stock')
ORDER  BY i.stock_quantity ASC;

-- ── 4g. Daily sales summary ──────────────────────────────────
CREATE OR REPLACE VIEW vw_daily_sales AS
SELECT
    order_date,
    COUNT(DISTINCT invoice_id)          AS invoices,
    COUNT(order_row_id)                 AS line_items,
    SUM(quantity)                       AS units_sold,
    ROUND(SUM(total_amount), 2)         AS revenue,
    ROUND(AVG(total_amount), 2)         AS avg_line_value
FROM   orders
GROUP  BY order_date
ORDER  BY order_date;

-- ── 4h. Top products per warehouse ───────────────────────────
CREATE OR REPLACE VIEW vw_top_products_per_warehouse AS
SELECT
    w.warehouse_name,
    p.product_name,
    p.category,
    SUM(o.quantity)                     AS units_sold,
    ROUND(SUM(o.total_amount), 2)       AS revenue,
    RANK() OVER (
        PARTITION BY o.warehouse_id
        ORDER BY SUM(o.total_amount) DESC
    )                                   AS revenue_rank
FROM   orders o
JOIN   products   p ON p.product_code  = o.product_code
JOIN   warehouses w ON w.warehouse_id  = o.warehouse_id
GROUP  BY o.warehouse_id, w.warehouse_name, o.product_code, p.product_name, p.category;


-- =================================================================
-- 5. STORED PROCEDURES  (callable business logic)
-- =================================================================

DELIMITER $$

-- ── 5a. Reorder report: show all products needing restocking ──
CREATE PROCEDURE sp_reorder_report()
BEGIN
    SELECT
        product_code,
        product_name,
        category,
        warehouse_name,
        region,
        stock_quantity,
        reorder_level,
        units_needed,
        stock_status,
        last_order_date
    FROM  vw_reorder_alert
    ORDER BY stock_quantity ASC;
END$$

-- ── 5b. Customer summary: full profile for one customer ───────
CREATE PROCEDURE sp_customer_summary(IN p_customer_id VARCHAR(20))
BEGIN
    -- Basic profile
    SELECT
        customer_id,
        country,
        customer_segment,
        first_purchase,
        last_purchase,
        days_active,
        total_orders,
        total_spent,
        avg_order_value,
        total_cancellations
    FROM   vw_customer_ltv
    WHERE  customer_id = p_customer_id;

    -- Top 5 products bought
    SELECT
        p.product_name,
        p.category,
        SUM(o.quantity)                AS units_bought,
        ROUND(SUM(o.total_amount), 2)  AS amount_spent
    FROM   orders o
    JOIN   products p ON p.product_code = o.product_code
    WHERE  o.customer_id = p_customer_id
    GROUP  BY p.product_code, p.product_name, p.category
    ORDER  BY amount_spent DESC
    LIMIT  5;
END$$

-- ── 5c. Warehouse summary ─────────────────────────────────────
CREATE PROCEDURE sp_warehouse_summary(IN p_warehouse_id VARCHAR(20))
BEGIN
    -- Stock overview
    SELECT * FROM vw_warehouse_stock_health
    WHERE  warehouse_id = p_warehouse_id;

    -- Top 10 products by revenue in this warehouse
    SELECT
        p.product_name,
        p.category,
        SUM(o.quantity)               AS units_sold,
        ROUND(SUM(o.total_amount),2)  AS revenue
    FROM   orders o
    JOIN   products p ON p.product_code  = o.product_code
    WHERE  o.warehouse_id = p_warehouse_id
    GROUP  BY p.product_code, p.product_name, p.category
    ORDER  BY revenue DESC
    LIMIT  10;
END$$

-- ── 5d. Update stock after order is placed ────────────────────
-- Call this whenever a new order is inserted manually
CREATE PROCEDURE sp_update_inventory_on_order(
    IN p_product_code  VARCHAR(20),
    IN p_warehouse_id  VARCHAR(20),
    IN p_quantity_sold INT
)
BEGIN
    DECLARE v_current_stock INT DEFAULT 0;
    DECLARE v_reorder_level INT DEFAULT 10;

    -- Get current stock
    SELECT stock_quantity, reorder_level
    INTO   v_current_stock, v_reorder_level
    FROM   inventory
    WHERE  product_code  = p_product_code
    AND    warehouse_id  = p_warehouse_id;

    -- Deduct quantity
    UPDATE inventory
    SET
        stock_quantity   = GREATEST(0, stock_quantity - p_quantity_sold),
        total_units_sold = total_units_sold + p_quantity_sold,
        stock_status = CASE
            WHEN GREATEST(0, stock_quantity - p_quantity_sold) = 0            THEN 'Out of Stock'
            WHEN GREATEST(0, stock_quantity - p_quantity_sold) <= reorder_level THEN 'Low Stock'
            ELSE 'In Stock'
        END
    WHERE  product_code  = p_product_code
    AND    warehouse_id  = p_warehouse_id;
END$$

-- ── 5e. Monthly revenue for a specific year ───────────────────
CREATE PROCEDURE sp_monthly_revenue_by_year(IN p_year INT)
BEGIN
    SELECT
        DATE_FORMAT(order_date, '%Y-%m')           AS month,
        COUNT(DISTINCT invoice_id)                  AS invoices,
        SUM(quantity)                               AS units_sold,
        ROUND(SUM(total_amount), 2)                 AS revenue,
        ROUND(AVG(total_amount), 2)                 AS avg_line_value
    FROM   orders
    WHERE  YEAR(order_date) = p_year
    GROUP  BY DATE_FORMAT(order_date, '%Y-%m')
    ORDER  BY month;
END$$

DELIMITER ;


-- =================================================================
-- 6. TRIGGERS  (automatic actions on table events)
-- =================================================================

DELIMITER $$

-- ── 6a. After new order inserted: update inventory + audit ────
CREATE TRIGGER trg_after_order_insert
AFTER INSERT ON orders
FOR EACH ROW
BEGIN
    -- Deduct stock in the matching inventory row
    UPDATE inventory
    SET
        stock_quantity   = GREATEST(0, stock_quantity - NEW.quantity),
        total_units_sold = total_units_sold + NEW.quantity,
        stock_status = CASE
            WHEN GREATEST(0, stock_quantity - NEW.quantity) = 0              THEN 'Out of Stock'
            WHEN GREATEST(0, stock_quantity - NEW.quantity) <= reorder_level THEN 'Low Stock'
            ELSE 'In Stock'
        END
    WHERE  product_code = NEW.product_code
    AND    warehouse_id = NEW.warehouse_id;

    -- Write audit log (USER() called here at runtime, not as a column default)
    INSERT INTO audit_log (table_name, action_type, record_id, new_value, performed_by)
    VALUES (
        'orders',
        'INSERT',
        CONCAT('invoice:', NEW.invoice_id, ' | product:', NEW.product_code),
        CONCAT('qty:', NEW.quantity, ' | amount:£', NEW.total_amount),
        USER()
    );
END$$

-- ── 6b. After cancellation inserted: restore stock ────────────
CREATE TRIGGER trg_after_cancellation_insert
AFTER INSERT ON cancellations
FOR EACH ROW
BEGIN
    UPDATE inventory
    SET
        stock_quantity = stock_quantity + NEW.quantity,
        stock_status = CASE
            WHEN (stock_quantity + NEW.quantity) = 0              THEN 'Out of Stock'
            WHEN (stock_quantity + NEW.quantity) <= reorder_level THEN 'Low Stock'
            ELSE 'In Stock'
        END
    WHERE  product_code = NEW.product_code
    AND    warehouse_id = (
        SELECT warehouse_id FROM orders
        WHERE  invoice_id   = REPLACE(NEW.invoice_id, 'C', '')
        LIMIT  1
    );

    -- Write audit log
    INSERT INTO audit_log (table_name, action_type, record_id, new_value, performed_by)
    VALUES (
        'cancellations',
        'INSERT',
        CONCAT('invoice:', NEW.invoice_id),
        CONCAT('refund:£', NEW.refund_amount, ' | qty:', NEW.quantity),
        USER()
    );
END$$

-- ── 6c. Audit log on order update (e.g., quantity change) ────
CREATE TRIGGER trg_after_order_update
AFTER UPDATE ON orders
FOR EACH ROW
BEGIN
    IF OLD.quantity != NEW.quantity THEN
        INSERT INTO audit_log (table_name, action_type, record_id, changed_field, old_value, new_value, performed_by)
        VALUES (
            'orders', 'UPDATE',
            CONCAT('row_id:', OLD.order_row_id),
            'quantity',
            CAST(OLD.quantity AS CHAR),
            CAST(NEW.quantity AS CHAR),
            USER()
        );
    END IF;

    IF OLD.total_amount != NEW.total_amount THEN
        INSERT INTO audit_log (table_name, action_type, record_id, changed_field, old_value, new_value, performed_by)
        VALUES (
            'orders', 'UPDATE',
            CONCAT('row_id:', OLD.order_row_id),
            'total_amount',
            CAST(OLD.total_amount AS CHAR),
            CAST(NEW.total_amount AS CHAR),
            USER()
        );
    END IF;
END$$

DELIMITER ;


-- =================================================================
-- 7. VERIFY SETUP  (run these after etl_pipeline.py to confirm)
-- =================================================================

-- Check all tables were created
SHOW TABLES;

-- Check row counts after loading
SELECT 'warehouses'    AS tbl, COUNT(*) AS row_count FROM warehouses
UNION ALL
SELECT 'products',              COUNT(*)         FROM products
UNION ALL
SELECT 'customers',             COUNT(*)         FROM customers
UNION ALL
SELECT 'inventory',             COUNT(*)         FROM inventory
UNION ALL
SELECT 'orders',                COUNT(*)         FROM orders
UNION ALL
SELECT 'cancellations',         COUNT(*)         FROM cancellations;

-- Quick revenue check
SELECT
    CONCAT('£', FORMAT(SUM(total_amount), 2)) AS total_revenue,
    FORMAT(COUNT(DISTINCT invoice_id), 0)      AS total_invoices,
    FORMAT(SUM(quantity), 0)                   AS total_units_sold,
    MIN(order_date)                            AS first_order,
    MAX(order_date)                            AS last_order
FROM orders;

SELECT * FROM customers;
SELECT * FROM orders;