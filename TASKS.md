# StockPilot AI — Implementation Tasks

## Phase 1 — Analysis & Architecture
- [x] Inspect workspace and environment (Docker, Compose, Python, Git, port 8080 check)
- [ ] Create project structure (`frontend/`, `backend/`, `database/`, `data/`, `docs/`, `scripts/`)
- [ ] Write system architecture, database dictionary, and Mermaid diagrams (ERD, Class, Use Case, Network)

## Phase 2 — Infrastructure & Database
- [ ] Create `database/init.sql` (normalized schema, FKs, constraints, indexes, app DB user)
- [ ] Create `backend/Dockerfile` and `frontend/Dockerfile`
- [ ] Create `frontend/nginx.conf` (static hosting + `/api/` reverse proxy to `backend:5000`)
- [ ] Create `compose.yaml` (3 services: `frontend`, `backend`, `db`, `mysql-data` volume, healthchecks)
- [ ] Create `.env.example`, `.gitignore`, `.dockerignore`

## Phase 3 — Core Backend & Auth
- [ ] Configure Flask Application Factory, extensions, config, and structured logging
- [ ] Implement SQLAlchemy models matching `database/init.sql`
- [ ] Implement JWT authentication, RBAC (`ADMIN`, `STOCK_MANAGER`, `ANALYST`, `VIEWER`), login rate limiting, and audit logs
- [ ] Implement OpenAPI/Swagger documentation via Flask-Smorest
- [ ] Implement core CRUD APIs (`/products`, `/categories`, `/suppliers`, `/warehouses`, `/users`, `/settings`)

## Phase 4 — Business Logic APIs
- [ ] Implement transactional inventory & multi-warehouse transfer endpoints (`/inventory`, `/movements`)
- [ ] Implement purchase orders and idempotent partial/full receipts (`/purchase-orders`)
- [ ] Implement dynamic KPIs & chart series (`/dashboard/kpis`, `/dashboard/charts`)
- [ ] Implement deduplicated alerts center (`/alerts`)
- [ ] Implement analytics & CSV/PDF reports (`/analytics`, `/reports`)

## Phase 5 — Data Generation & Machine Learning Pipeline
- [ ] Create reproducible synthetic dataset generator (`data/generate_demo_data.py`)
- [ ] Generate `database/seed.sql` (idempotent demo data: 160 products, 10 categories, 18 suppliers, 3 warehouses, 18 months history)
- [ ] Build ML preprocessing, leak-free lag/rolling features, chronological train/val/test evaluation
- [ ] Train & compare Naive, Moving Average, Random Forest, and Gradient Boosting models
- [ ] Save best model + metadata via Joblib and write `docs/MODEL_CARD.md`
- [ ] Implement `/api/v1/forecasts/generate`, `/api/v1/forecasts/{product_id}`, and AI Replenishment Advisor `/api/v1/recommendations`

## Phase 6 — Frontend SaaS B2B Application
- [ ] Build centralized Plum/Dusty-Rose/Cream design system (`tokens.css`, `base.css`, `layout.css`, `components.css`) and SVG wordmark
- [ ] Build modular ES6+ JS (`api.js`, `auth.js`, `layout.js`, `utils.js`, `charts.js`)
- [ ] Implement all role-filtered pages (Login, Dashboard, Products, Product Detail, Inventory, Movements, Suppliers, Purchase Orders, Warehouses, Forecasting, Recommendations, Analytics, Alerts, Reports, Users, Settings)

## Phase 7 — Quality Assurance & Docker Verification
- [ ] Run Pytest suite (Auth, Products, Inventory, Purchase Orders, ML, Replenishment, Integration) on isolated test DB
- [ ] Build and verify 3-container Docker Compose stack (`frontend -> backend -> db`)
- [ ] Execute persistence tests (`docker compose down` / `up -d` and disposable `-v` test)
- [ ] Verify end-to-end UI workflows and collect real screenshots / test evidence

## Phase 8 — Documentation & Portfolio
- [ ] Write `README.md` (EN), `docs/ACADEMIC_DOCUMENTATION_FR.md` (FR), and `docs/academic-compliance.md`
- [ ] Write `docs/PORTFOLIO_AND_LINKEDIN.md` (90s demo script, LinkedIn post, CV summary, GitHub topics)
- [ ] Update `TASKS.md` with final verified status
