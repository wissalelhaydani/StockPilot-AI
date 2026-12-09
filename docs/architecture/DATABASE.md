# StockPilot AI — Data Dictionary & Relational Model

All tables reside in `stockpilot_db` using `InnoDB` and `utf8mb4_unicode_ci`.

| Table | Purpose | Key Constraints & Indexes |
|-------|---------|---------------------------|
| `roles` | RBAC role definitions (`ADMIN`, `STOCK_MANAGER`, `ANALYST`, `VIEWER`) | `PK(id)`, `UNIQUE(name)` |
| `users` | Application user accounts, PBKDF2 password hashes, lockout tracking | `PK(id)`, `UNIQUE(username)`, `UNIQUE(email)`, `FK(role_id -> roles.id)` |
| `categories` | Product taxonomy groups | `PK(id)`, `UNIQUE(code)`, `UNIQUE(name)` |
| `suppliers` | Vendor contacts, lead times, active status | `PK(id)`, `UNIQUE(email)`, `CHECK(lead_time_days >= 1)` |
| `warehouses` | Physical storage locations and capacity | `PK(id)`, `UNIQUE(code)`, `CHECK(capacity > 0)` |
| `products` | SKU master catalog, MAD `DECIMAL(12,2)` pricing, stock thresholds | `PK(id)`, `UNIQUE(sku)`, `FK(category_id)`, `FK(supplier_id)` |
| `inventory_levels` | Stock on hand and reserved units per `(product, warehouse)` | `PK(id)`, `UNIQUE(product_id, warehouse_id)`, `CHECK(quantity_on_hand >= 0)` |
| `stock_movements` | Immutable ledger of all `STOCK_IN`, `STOCK_OUT`, `ADJUSTMENT`, `TRANSFER_*` | `PK(id)`, `CHECK(quantity > 0)`, `INDEX(product_id, movement_date)` |
| `purchase_orders` | Supplier procurement headers (`DRAFT` to `RECEIVED`/`CANCELLED`) | `PK(id)`, `UNIQUE(po_number)`, `DECIMAL(14,2) total_amount` |
| `purchase_order_items` | Line items with ordered vs received tracking | `PK(id)`, `UNIQUE(purchase_order_id, product_id)`, `CHECK(quantity_received <= quantity_ordered)` |
| `purchase_receipts` | Idempotent receiving events preventing double-counting | `PK(id)`, `UNIQUE(receipt_number)`, `UNIQUE(idempotency_key)` |
| `purchase_receipt_items` | Per-line quantities received in each receipt | `PK(id)`, `CHECK(quantity_received > 0)` |
| `demand_forecasts` | Persisted multi-day ML predictions and error metrics | `PK(id)`, `INDEX(product_id, forecast_date)` |
| `replenishment_recommendations` | Reorder points, days of stock, urgency, risk %, explanation | `PK(id)`, `INDEX(urgency, status)` |
| `alerts` | Deduplicated operational and predictive notifications | `PK(id)`, `UNIQUE(dedup_key)`, `INDEX(severity, is_read)` |
| `audit_logs` | Security and business action trail with JSON details | `PK(id)`, `INDEX(entity_type, entity_id)` |
| `app_settings` | Configurable runtime settings (`currency`, horizons, coverage) | `PK(id)`, `UNIQUE(setting_key)` |
