# StockPilot AI — GitHub, LinkedIn & Portfolio Kit

## 1. GitHub Repository Short Description
> Intelligent multi-container Inventory Management & ML Demand Forecasting platform built with Flask, MySQL 8.0, Nginx, Scikit-learn, and Vanilla ES6+ JavaScript.

## 2. Recommended GitHub Topics
`inventory-management`, `demand-forecasting`, `machine-learning`, `supply-chain`, `flask-rest-api`, `mysql`, `docker-compose`, `nginx`, `scikit-learn`, `time-series-forecasting`, `business-intelligence`, `saas-dashboard`

## 3. 90-Second Demo Video Script
- **0:00 - 0:15 (Hook & Architecture):** "Businesses lose capital to stockouts and overstocking. I built StockPilot AI — a 3-container SaaS platform running Nginx, Flask, and MySQL 8.0." (Show `docker compose ps` & Login screen)
- **0:15 - 0:35 (Executive BI & Catalog):** Sign in as Admin -> Executive Dashboard KPIs & Chart.js trends -> Products catalog -> Create & edit product -> Multi-warehouse inventory & atomic stock transfer.
- **0:35 - 0:55 (Procurement & Alerts):** Show Alerts Center (`OUT_OF_STOCK` / `DELAYED_PO`) -> Open Purchase Orders -> Perform partial receipt and show instant stock balance update.
- **0:55 - 1:15 (ML Forecasting & AI Replenishment):** Open Demand Forecasting -> Select SKU & 14-day horizon -> Display historical vs predicted curve & model metrics -> Open AI Replenishment Advisor -> Convert a Critical recommendation into a Draft PO.
- **1:15 - 1:30 (Persistence & Wrap-up):** Show `docker compose down` + `docker compose up -d` persistence proof & Swagger API docs (`/api/docs`). "StockPilot AI: Predict smarter. Stock better."

## 4. LinkedIn Post Draft (English)
```text
Excited to share my latest Software Engineering & AI project: StockPilot AI — an Intelligent Inventory Management & Demand Forecasting Platform!

Many growing businesses struggle with stockouts, excess capital tied up in overstock, and manual replenishment decisions. I designed and built StockPilot AI to unify operational inventory control, business intelligence, and time-series Machine Learning in a clean multi-container architecture.

Key Engineering Highlights:
- Multi-Container DevOps: 3-service Docker Compose stack (Nginx reverse proxy, Python/Flask + Gunicorn REST API, MySQL 8.0 with persistent named volume & healthcheck-ordered startup).
- Transactional Reliability: Row-level locking (`FOR UPDATE`) for multi-warehouse transfers and idempotent Purchase Order receiving.
- Role-Based Security: JWT auth with 4 RBAC roles (ADMIN, STOCK_MANAGER, ANALYST, VIEWER), account lockout, and audit logging.
- Causal ML Pipeline: Chronological train/validation/test evaluation comparing Seasonal Naive, Moving Average, Random Forest, and Gradient Boosting with recursive multi-step forecasting and statistical fallback.
- AI Replenishment Advisor: Dynamic reorder points, days-of-stock risk scoring, human-readable explanations, and one-click Draft PO creation.
- Custom SaaS UI: Pure HTML5, CSS3 design tokens, modular ES6+ JavaScript, and Chart.js visualizations.

Built with Python, Flask, SQLAlchemy, MySQL 8.0, Scikit-learn, Pandas, Docker, and Nginx.

#SoftwareEngineering #MachineLearning #DevOps #Docker #Python #Flask #MySQL #SupplyChain #Portfolio
```

## 5. CV Project Description (Engineering)
**StockPilot AI — Intelligent Inventory & Demand Forecasting Platform**
- Engineered a 3-tier containerized B2B platform using **Docker Compose** (Nginx reverse proxy, **Flask/Gunicorn** REST API, **MySQL 8.0** with persistent volume and healthchecks).
- Implemented **JWT + RBAC** authentication, transactional multi-warehouse stock movements (`SELECT ... FOR UPDATE`), idempotent purchase order receiving, and OpenAPI/Swagger documentation.
- Built a leak-free **Scikit-learn** time-series forecasting pipeline (lag/rolling features, chronological validation, recursive forecasting) powering an **AI Replenishment Advisor** and **ABC Analytics** with CSV/PDF reporting.
