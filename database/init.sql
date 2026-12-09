-- ============================================================================
-- StockPilot AI — MySQL 8.0 Database Initialization Script
-- Normalized relational schema with foreign keys, constraints, and indexes.
-- Executed automatically by MySQL container on first initialization of an empty volume.
-- ============================================================================

CREATE DATABASE IF NOT EXISTS stockpilot_db
    CHARACTER SET utf8mb4
    COLLATE utf8mb4_unicode_ci;

USE stockpilot_db;

SET NAMES utf8mb4;
SET FOREIGN_KEY_CHECKS = 1;

-- ----------------------------------------------------------------------------
-- 1. Roles
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS roles (
    id INT AUTO_INCREMENT PRIMARY KEY,
    name VARCHAR(50) NOT NULL,
    description VARCHAR(255) NULL,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT uq_roles_name UNIQUE (name)
) ENGINE=InnoDB;

-- ----------------------------------------------------------------------------
-- 2. Users
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS users (
    id INT AUTO_INCREMENT PRIMARY KEY,
    username VARCHAR(80) NOT NULL,
    email VARCHAR(150) NOT NULL,
    password_hash VARCHAR(255) NOT NULL,
    full_name VARCHAR(150) NOT NULL,
    role_id INT NOT NULL,
    is_active TINYINT(1) NOT NULL DEFAULT 1,
    failed_login_attempts INT NOT NULL DEFAULT 0,
    locked_until DATETIME NULL,
    last_login_at DATETIME NULL,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    CONSTRAINT uq_users_username UNIQUE (username),
    CONSTRAINT uq_users_email UNIQUE (email),
    CONSTRAINT fk_users_role FOREIGN KEY (role_id) REFERENCES roles(id)
        ON UPDATE CASCADE ON DELETE RESTRICT,
    INDEX idx_users_role_id (role_id),
    INDEX idx_users_active (is_active)
) ENGINE=InnoDB;

-- ----------------------------------------------------------------------------
-- 3. Categories
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS categories (
    id INT AUTO_INCREMENT PRIMARY KEY,
    code VARCHAR(32) NOT NULL,
    name VARCHAR(120) NOT NULL,
    description VARCHAR(500) NULL,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    CONSTRAINT uq_categories_code UNIQUE (code),
    CONSTRAINT uq_categories_name UNIQUE (name)
) ENGINE=InnoDB;

-- ----------------------------------------------------------------------------
-- 4. Suppliers
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS suppliers (
    id INT AUTO_INCREMENT PRIMARY KEY,
    company_name VARCHAR(160) NOT NULL,
    contact_person VARCHAR(120) NOT NULL,
    email VARCHAR(150) NOT NULL,
    phone VARCHAR(40) NOT NULL,
    address VARCHAR(255) NOT NULL,
    lead_time_days INT NOT NULL DEFAULT 7,
    status ENUM('ACTIVE', 'INACTIVE') NOT NULL DEFAULT 'ACTIVE',
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    CONSTRAINT uq_suppliers_email UNIQUE (email),
    CONSTRAINT chk_suppliers_lead_time CHECK (lead_time_days >= 1),
    INDEX idx_suppliers_status (status),
    INDEX idx_suppliers_name (company_name)
) ENGINE=InnoDB;

-- ----------------------------------------------------------------------------
-- 5. Warehouses
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS warehouses (
    id INT AUTO_INCREMENT PRIMARY KEY,
    code VARCHAR(32) NOT NULL,
    name VARCHAR(120) NOT NULL,
    location VARCHAR(255) NOT NULL,
    city VARCHAR(100) NOT NULL,
    capacity INT NOT NULL DEFAULT 10000,
    is_active TINYINT(1) NOT NULL DEFAULT 1,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    CONSTRAINT uq_warehouses_code UNIQUE (code),
    CONSTRAINT chk_warehouses_capacity CHECK (capacity > 0)
) ENGINE=InnoDB;

-- ----------------------------------------------------------------------------
-- 6. Products
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS products (
    id INT AUTO_INCREMENT PRIMARY KEY,
    sku VARCHAR(64) NOT NULL,
    name VARCHAR(180) NOT NULL,
    description TEXT NULL,
    category_id INT NOT NULL,
    supplier_id INT NOT NULL,
    purchase_price DECIMAL(12, 2) NOT NULL,
    selling_price DECIMAL(12, 2) NOT NULL,
    minimum_stock INT NOT NULL DEFAULT 10,
    maximum_stock INT NOT NULL DEFAULT 500,
    safety_stock INT NOT NULL DEFAULT 15,
    lead_time_days INT NOT NULL DEFAULT 7,
    unit VARCHAR(32) NOT NULL DEFAULT 'UNIT',
    status ENUM('ACTIVE', 'ARCHIVED') NOT NULL DEFAULT 'ACTIVE',
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    CONSTRAINT uq_products_sku UNIQUE (sku),
    CONSTRAINT fk_products_category FOREIGN KEY (category_id) REFERENCES categories(id)
        ON UPDATE CASCADE ON DELETE RESTRICT,
    CONSTRAINT fk_products_supplier FOREIGN KEY (supplier_id) REFERENCES suppliers(id)
        ON UPDATE CASCADE ON DELETE RESTRICT,
    CONSTRAINT chk_products_prices CHECK (purchase_price >= 0 AND selling_price >= 0),
    CONSTRAINT chk_products_thresholds CHECK (minimum_stock >= 0 AND safety_stock >= 0 AND maximum_stock >= minimum_stock),
    CONSTRAINT chk_products_lead_time CHECK (lead_time_days >= 1),
    INDEX idx_products_name (name),
    INDEX idx_products_category (category_id),
    INDEX idx_products_supplier (supplier_id),
    INDEX idx_products_status (status)
) ENGINE=InnoDB;

-- ----------------------------------------------------------------------------
-- 7. Inventory Levels (per Product and Warehouse)
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS inventory_levels (
    id INT AUTO_INCREMENT PRIMARY KEY,
    product_id INT NOT NULL,
    warehouse_id INT NOT NULL,
    quantity_on_hand INT NOT NULL DEFAULT 0,
    reserved_quantity INT NOT NULL DEFAULT 0,
    updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    CONSTRAINT uq_inventory_product_warehouse UNIQUE (product_id, warehouse_id),
    CONSTRAINT fk_inventory_product FOREIGN KEY (product_id) REFERENCES products(id)
        ON UPDATE CASCADE ON DELETE RESTRICT,
    CONSTRAINT fk_inventory_warehouse FOREIGN KEY (warehouse_id) REFERENCES warehouses(id)
        ON UPDATE CASCADE ON DELETE RESTRICT,
    CONSTRAINT chk_inventory_non_negative CHECK (quantity_on_hand >= 0 AND reserved_quantity >= 0),
    INDEX idx_inventory_warehouse (warehouse_id),
    INDEX idx_inventory_qty (quantity_on_hand)
) ENGINE=InnoDB;

-- ----------------------------------------------------------------------------
-- 8. Stock Movements
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS stock_movements (
    id INT AUTO_INCREMENT PRIMARY KEY,
    product_id INT NOT NULL,
    warehouse_id INT NOT NULL,
    target_warehouse_id INT NULL,
    movement_type ENUM('STOCK_IN', 'STOCK_OUT', 'ADJUSTMENT', 'TRANSFER_OUT', 'TRANSFER_IN') NOT NULL,
    quantity INT NOT NULL,
    quantity_before INT NOT NULL,
    quantity_after INT NOT NULL,
    reason ENUM('SALE', 'CONSUMPTION', 'PURCHASE_RECEIPT', 'RETURN', 'DAMAGE', 'CYCLE_COUNT', 'TRANSFER', 'INITIAL', 'OTHER') NOT NULL DEFAULT 'OTHER',
    reference VARCHAR(100) NULL,
    notes TEXT NULL,
    user_id INT NOT NULL,
    movement_date DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_movements_product FOREIGN KEY (product_id) REFERENCES products(id)
        ON UPDATE CASCADE ON DELETE RESTRICT,
    CONSTRAINT fk_movements_warehouse FOREIGN KEY (warehouse_id) REFERENCES warehouses(id)
        ON UPDATE CASCADE ON DELETE RESTRICT,
    CONSTRAINT fk_movements_target_warehouse FOREIGN KEY (target_warehouse_id) REFERENCES warehouses(id)
        ON UPDATE CASCADE ON DELETE RESTRICT,
    CONSTRAINT fk_movements_user FOREIGN KEY (user_id) REFERENCES users(id)
        ON UPDATE CASCADE ON DELETE RESTRICT,
    CONSTRAINT chk_movements_qty_positive CHECK (quantity > 0),
    INDEX idx_movements_product_date (product_id, movement_date),
    INDEX idx_movements_warehouse_date (warehouse_id, movement_date),
    INDEX idx_movements_type_reason (movement_type, reason),
    INDEX idx_movements_date (movement_date)
) ENGINE=InnoDB;

-- ----------------------------------------------------------------------------
-- 9. Purchase Orders
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS purchase_orders (
    id INT AUTO_INCREMENT PRIMARY KEY,
    po_number VARCHAR(64) NOT NULL,
    supplier_id INT NOT NULL,
    warehouse_id INT NOT NULL,
    status ENUM('DRAFT', 'PENDING', 'APPROVED', 'ORDERED', 'PARTIALLY_RECEIVED', 'RECEIVED', 'CANCELLED') NOT NULL DEFAULT 'DRAFT',
    order_date DATE NOT NULL,
    expected_delivery_date DATE NULL,
    received_date DATE NULL,
    total_amount DECIMAL(14, 2) NOT NULL DEFAULT 0.00,
    notes TEXT NULL,
    created_by INT NOT NULL,
    approved_by INT NULL,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    CONSTRAINT uq_purchase_orders_number UNIQUE (po_number),
    CONSTRAINT fk_po_supplier FOREIGN KEY (supplier_id) REFERENCES suppliers(id)
        ON UPDATE CASCADE ON DELETE RESTRICT,
    CONSTRAINT fk_po_warehouse FOREIGN KEY (warehouse_id) REFERENCES warehouses(id)
        ON UPDATE CASCADE ON DELETE RESTRICT,
    CONSTRAINT fk_po_created_by FOREIGN KEY (created_by) REFERENCES users(id)
        ON UPDATE CASCADE ON DELETE RESTRICT,
    CONSTRAINT fk_po_approved_by FOREIGN KEY (approved_by) REFERENCES users(id)
        ON UPDATE CASCADE ON DELETE SET NULL,
    INDEX idx_po_status (status),
    INDEX idx_po_supplier (supplier_id),
    INDEX idx_po_order_date (order_date)
) ENGINE=InnoDB;

-- ----------------------------------------------------------------------------
-- 10. Purchase Order Items
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS purchase_order_items (
    id INT AUTO_INCREMENT PRIMARY KEY,
    purchase_order_id INT NOT NULL,
    product_id INT NOT NULL,
    quantity_ordered INT NOT NULL,
    quantity_received INT NOT NULL DEFAULT 0,
    unit_cost DECIMAL(12, 2) NOT NULL,
    line_total DECIMAL(14, 2) NOT NULL,
    CONSTRAINT fk_po_items_po FOREIGN KEY (purchase_order_id) REFERENCES purchase_orders(id)
        ON UPDATE CASCADE ON DELETE CASCADE,
    CONSTRAINT fk_po_items_product FOREIGN KEY (product_id) REFERENCES products(id)
        ON UPDATE CASCADE ON DELETE RESTRICT,
    CONSTRAINT chk_po_item_qty CHECK (quantity_ordered > 0 AND quantity_received >= 0 AND quantity_received <= quantity_ordered),
    CONSTRAINT uq_po_item_product UNIQUE (purchase_order_id, product_id)
) ENGINE=InnoDB;

-- ----------------------------------------------------------------------------
-- 11. Purchase Receipts (Idempotent receiving log)
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS purchase_receipts (
    id INT AUTO_INCREMENT PRIMARY KEY,
    receipt_number VARCHAR(64) NOT NULL,
    purchase_order_id INT NOT NULL,
    warehouse_id INT NOT NULL,
    received_by INT NOT NULL,
    received_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    notes TEXT NULL,
    idempotency_key VARCHAR(100) NULL,
    CONSTRAINT uq_receipt_number UNIQUE (receipt_number),
    CONSTRAINT uq_receipt_idempotency UNIQUE (idempotency_key),
    CONSTRAINT fk_receipt_po FOREIGN KEY (purchase_order_id) REFERENCES purchase_orders(id)
        ON UPDATE CASCADE ON DELETE RESTRICT,
    CONSTRAINT fk_receipt_warehouse FOREIGN KEY (warehouse_id) REFERENCES warehouses(id)
        ON UPDATE CASCADE ON DELETE RESTRICT,
    CONSTRAINT fk_receipt_user FOREIGN KEY (received_by) REFERENCES users(id)
        ON UPDATE CASCADE ON DELETE RESTRICT,
    INDEX idx_receipt_po (purchase_order_id)
) ENGINE=InnoDB;

-- ----------------------------------------------------------------------------
-- 12. Purchase Receipt Items
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS purchase_receipt_items (
    id INT AUTO_INCREMENT PRIMARY KEY,
    purchase_receipt_id INT NOT NULL,
    purchase_order_item_id INT NOT NULL,
    product_id INT NOT NULL,
    quantity_received INT NOT NULL,
    CONSTRAINT fk_receipt_items_receipt FOREIGN KEY (purchase_receipt_id) REFERENCES purchase_receipts(id)
        ON UPDATE CASCADE ON DELETE CASCADE,
    CONSTRAINT fk_receipt_items_po_item FOREIGN KEY (purchase_order_item_id) REFERENCES purchase_order_items(id)
        ON UPDATE CASCADE ON DELETE RESTRICT,
    CONSTRAINT fk_receipt_items_product FOREIGN KEY (product_id) REFERENCES products(id)
        ON UPDATE CASCADE ON DELETE RESTRICT,
    CONSTRAINT chk_receipt_item_qty CHECK (quantity_received > 0)
) ENGINE=InnoDB;

-- ----------------------------------------------------------------------------
-- 13. Demand Forecasts
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS demand_forecasts (
    id INT AUTO_INCREMENT PRIMARY KEY,
    product_id INT NOT NULL,
    warehouse_id INT NULL,
    forecast_date DATE NOT NULL,
    horizon_days INT NOT NULL,
    predicted_quantity DECIMAL(12, 2) NOT NULL,
    lower_bound DECIMAL(12, 2) NULL,
    upper_bound DECIMAL(12, 2) NULL,
    model_name VARCHAR(100) NOT NULL,
    model_version VARCHAR(50) NOT NULL,
    mae DECIMAL(10, 4) NULL,
    rmse DECIMAL(10, 4) NULL,
    wape DECIMAL(10, 4) NULL,
    generated_by INT NULL,
    generated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_forecasts_product FOREIGN KEY (product_id) REFERENCES products(id)
        ON UPDATE CASCADE ON DELETE CASCADE,
    CONSTRAINT fk_forecasts_warehouse FOREIGN KEY (warehouse_id) REFERENCES warehouses(id)
        ON UPDATE CASCADE ON DELETE SET NULL,
    CONSTRAINT fk_forecasts_user FOREIGN KEY (generated_by) REFERENCES users(id)
        ON UPDATE CASCADE ON DELETE SET NULL,
    INDEX idx_forecasts_product_date (product_id, forecast_date),
    INDEX idx_forecasts_generated_at (generated_at)
) ENGINE=InnoDB;

-- ----------------------------------------------------------------------------
-- 14. Replenishment Recommendations
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS replenishment_recommendations (
    id INT AUTO_INCREMENT PRIMARY KEY,
    product_id INT NOT NULL,
    warehouse_id INT NULL,
    current_stock INT NOT NULL,
    incoming_stock INT NOT NULL DEFAULT 0,
    avg_daily_demand DECIMAL(12, 4) NOT NULL,
    forecasted_demand DECIMAL(12, 2) NOT NULL,
    lead_time_days INT NOT NULL,
    safety_stock INT NOT NULL,
    reorder_point DECIMAL(12, 2) NOT NULL,
    expected_days_of_stock DECIMAL(10, 2) NULL,
    recommended_order_qty INT NOT NULL,
    urgency ENUM('CRITICAL', 'HIGH', 'MEDIUM', 'LOW') NOT NULL,
    stockout_risk_pct DECIMAL(5, 2) NOT NULL DEFAULT 0.00,
    explanation TEXT NOT NULL,
    status ENUM('OPEN', 'CONVERTED_TO_PO', 'DISMISSED') NOT NULL DEFAULT 'OPEN',
    purchase_order_id INT NULL,
    generated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_rec_product FOREIGN KEY (product_id) REFERENCES products(id)
        ON UPDATE CASCADE ON DELETE CASCADE,
    CONSTRAINT fk_rec_warehouse FOREIGN KEY (warehouse_id) REFERENCES warehouses(id)
        ON UPDATE CASCADE ON DELETE SET NULL,
    CONSTRAINT fk_rec_po FOREIGN KEY (purchase_order_id) REFERENCES purchase_orders(id)
        ON UPDATE CASCADE ON DELETE SET NULL,
    INDEX idx_rec_urgency_status (urgency, status),
    INDEX idx_rec_product (product_id)
) ENGINE=InnoDB;

-- ----------------------------------------------------------------------------
-- 15. Alerts
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS alerts (
    id INT AUTO_INCREMENT PRIMARY KEY,
    alert_type ENUM('LOW_STOCK', 'OUT_OF_STOCK', 'OVERSTOCK', 'PREDICTED_STOCKOUT', 'DELAYED_PO', 'UNUSUAL_DEMAND') NOT NULL,
    severity ENUM('CRITICAL', 'HIGH', 'MEDIUM', 'LOW') NOT NULL,
    product_id INT NULL,
    warehouse_id INT NULL,
    purchase_order_id INT NULL,
    title VARCHAR(200) NOT NULL,
    message TEXT NOT NULL,
    dedup_key VARCHAR(150) NOT NULL,
    is_read TINYINT(1) NOT NULL DEFAULT 0,
    read_by INT NULL,
    read_at DATETIME NULL,
    is_resolved TINYINT(1) NOT NULL DEFAULT 0,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    CONSTRAINT uq_alerts_dedup UNIQUE (dedup_key),
    CONSTRAINT fk_alerts_product FOREIGN KEY (product_id) REFERENCES products(id)
        ON UPDATE CASCADE ON DELETE CASCADE,
    CONSTRAINT fk_alerts_warehouse FOREIGN KEY (warehouse_id) REFERENCES warehouses(id)
        ON UPDATE CASCADE ON DELETE CASCADE,
    CONSTRAINT fk_alerts_po FOREIGN KEY (purchase_order_id) REFERENCES purchase_orders(id)
        ON UPDATE CASCADE ON DELETE CASCADE,
    CONSTRAINT fk_alerts_read_by FOREIGN KEY (read_by) REFERENCES users(id)
        ON UPDATE CASCADE ON DELETE SET NULL,
    INDEX idx_alerts_severity_read (severity, is_read),
    INDEX idx_alerts_created (created_at)
) ENGINE=InnoDB;

-- ----------------------------------------------------------------------------
-- 16. Audit Logs
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS audit_logs (
    id INT AUTO_INCREMENT PRIMARY KEY,
    user_id INT NULL,
    action VARCHAR(100) NOT NULL,
    entity_type VARCHAR(80) NOT NULL,
    entity_id VARCHAR(64) NULL,
    details JSON NULL,
    ip_address VARCHAR(45) NULL,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_audit_user FOREIGN KEY (user_id) REFERENCES users(id)
        ON UPDATE CASCADE ON DELETE SET NULL,
    INDEX idx_audit_entity (entity_type, entity_id),
    INDEX idx_audit_created (created_at)
) ENGINE=InnoDB;

-- ----------------------------------------------------------------------------
-- 17. Application Settings
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS app_settings (
    id INT AUTO_INCREMENT PRIMARY KEY,
    setting_key VARCHAR(100) NOT NULL,
    setting_value VARCHAR(255) NOT NULL,
    description VARCHAR(255) NULL,
    updated_by INT NULL,
    updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    CONSTRAINT uq_settings_key UNIQUE (setting_key),
    CONSTRAINT fk_settings_user FOREIGN KEY (updated_by) REFERENCES users(id)
        ON UPDATE CASCADE ON DELETE SET NULL
) ENGINE=InnoDB;

-- ----------------------------------------------------------------------------
-- Base Roles & Default App Settings (Idempotent)
-- ----------------------------------------------------------------------------
INSERT IGNORE INTO roles (id, name, description) VALUES
    (1, 'ADMIN', 'Full system access, user management, and configuration'),
    (2, 'STOCK_MANAGER', 'Manage products, suppliers, purchase orders, and stock movements'),
    (3, 'ANALYST', 'View dashboards, generate forecasts, review recommendations, export reports'),
    (4, 'VIEWER', 'Read-only access to dashboards, catalog, and alerts');

INSERT IGNORE INTO app_settings (setting_key, setting_value, description) VALUES
    ('currency', 'MAD', 'Default display currency code (e.g., MAD, EUR, USD)'),
    ('default_forecast_horizon', '14', 'Default demand forecast horizon in days'),
    ('replenishment_coverage_days', '30', 'Target inventory coverage days for replenishment calculation'),
    ('low_stock_alert_enabled', 'true', 'Automatically trigger alerts on low stock thresholds');
