# StockPilot AI — Architecture & Modeling Diagrams

## 1. Docker & Network Architecture

```mermaid
flowchart LR
    Browser["User Browser<br/>http://localhost:8080"]
    subgraph DockerNet["Docker Compose Bridge Network (stockpilot-network)"]
        Frontend["frontend Container<br/>Nginx Alpine :80<br/>Static HTML/CSS/JS + Reverse Proxy /api/"]
        Backend["backend Container<br/>Python 3.12 + Flask + Gunicorn :5000<br/>REST API + RBAC + ML Inference"]
        DB["db Container<br/>MySQL 8.0 :3306<br/>DB_HOST=db"]
    end
    Volume[("Docker Volume<br/>mysql-data<br/>/var/lib/mysql")]

    Browser -->|"HTTP :8080 -> :80"| Frontend
    Frontend -->|"Static Assets"| Browser
    Frontend -->|"proxy_pass http://backend:5000/api/"| Backend
    Backend -->|"PyMySQL / SQLAlchemy (DB_HOST=db)"| DB
    DB --- Volume
```

## 2. Entity-Relationship Diagram (ERD)

```mermaid
erDiagram
    ROLES ||--o{ USERS : assigns
    CATEGORIES ||--o{ PRODUCTS : classifies
    SUPPLIERS ||--o{ PRODUCTS : supplies
    PRODUCTS ||--o{ INVENTORY_LEVELS : stored_in
    WAREHOUSES ||--o{ INVENTORY_LEVELS : holds
    PRODUCTS ||--o{ STOCK_MOVEMENTS : tracks
    WAREHOUSES ||--o{ STOCK_MOVEMENTS : originates
    USERS ||--o{ STOCK_MOVEMENTS : records
    SUPPLIERS ||--o{ PURCHASE_ORDERS : receives
    WAREHOUSES ||--o{ PURCHASE_ORDERS : destination
    USERS ||--o{ PURCHASE_ORDERS : creates
    PURCHASE_ORDERS ||--o{ PURCHASE_ORDER_ITEMS : contains
    PRODUCTS ||--o{ PURCHASE_ORDER_ITEMS : ordered_as
    PURCHASE_ORDERS ||--o{ PURCHASE_RECEIPTS : fulfills
    PURCHASE_RECEIPTS ||--o{ PURCHASE_RECEIPT_ITEMS : details
    PURCHASE_ORDER_ITEMS ||--o{ PURCHASE_RECEIPT_ITEMS : receives
    PRODUCTS ||--o{ DEMAND_FORECASTS : predicts
    WAREHOUSES ||--o{ DEMAND_FORECASTS : scopes
    PRODUCTS ||--o{ REPLENISHMENT_RECOMMENDATIONS : advises
    PRODUCTS ||--o{ ALERTS : triggers
    USERS ||--o{ AUDIT_LOGS : performs
```

## 3. Domain Class Diagram (Backend Service & Model Layer)

```mermaid
classDiagram
    class User {
        +int id
        +string username
        +string email
        +string password_hash
        +int role_id
        +bool is_active
        +verify_password(plain) bool
    }
    class Role {
        +int id
        +string name
        +string description
    }
    class Product {
        +int id
        +string sku
        +string name
        +decimal purchase_price
        +decimal selling_price
        +int minimum_stock
        +int maximum_stock
        +int safety_stock
        +int lead_time_days
        +string status
    }
    class Warehouse {
        +int id
        +string code
        +string name
        +string city
        +int capacity
    }
    class InventoryLevel {
        +int id
        +int product_id
        +int warehouse_id
        +int quantity_on_hand
        +int reserved_quantity
        +available_quantity() int
    }
    class StockMovement {
        +int id
        +int product_id
        +int warehouse_id
        +string movement_type
        +int quantity
        +string reason
        +datetime movement_date
    }
    class PurchaseOrder {
        +int id
        +string po_number
        +int supplier_id
        +int warehouse_id
        +string status
        +decimal total_amount
    }
    class DemandForecast {
        +int id
        +int product_id
        +date forecast_date
        +int horizon_days
        +decimal predicted_quantity
        +string model_name
    }
    class ReplenishmentRecommendation {
        +int id
        +int product_id
        +decimal avg_daily_demand
        +decimal reorder_point
        +decimal expected_days_of_stock
        +int recommended_order_qty
        +string urgency
        +string explanation
    }

    Role "1" --> "*" User
    Product "1" --> "*" InventoryLevel
    Warehouse "1" --> "*" InventoryLevel
    Product "1" --> "*" StockMovement
    PurchaseOrder "1" --> "*" Product : via items
    Product "1" --> "*" DemandForecast
    Product "1" --> "*" ReplenishmentRecommendation
```

## 4. Use Case Diagram

```mermaid
flowchart LR
    Admin(["ADMIN"])
    Manager(["STOCK_MANAGER"])
    Analyst(["ANALYST"])
    Viewer(["VIEWER"])

    UC1["Manage Users & Settings"]
    UC2["Manage Products, Suppliers & Warehouses"]
    UC3["Record Stock In / Out / Transfer / Adjustment"]
    UC4["Create & Receive Purchase Orders"]
    UC5["Generate ML Demand Forecasts"]
    UC6["Review AI Replenishment & Convert to PO Draft"]
    UC7["View Executive Dashboard & Analytics"]
    UC8["Export CSV / PDF Reports"]
    UC9["View & Acknowledge Alerts"]

    Admin --> UC1
    Admin --> UC2
    Admin --> UC3
    Admin --> UC4
    Admin --> UC5
    Admin --> UC6
    Admin --> UC7
    Admin --> UC8
    Admin --> UC9

    Manager --> UC2
    Manager --> UC3
    Manager --> UC4
    Manager --> UC6
    Manager --> UC7
    Manager --> UC9

    Analyst --> UC5
    Analyst --> UC6
    Analyst --> UC7
    Analyst --> UC8
    Analyst --> UC9

    Viewer --> UC7
    Viewer --> UC9
```
