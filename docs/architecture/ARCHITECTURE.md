# StockPilot AI — System & Software Architecture

## 1. Layered Backend Design
StockPilot AI separates responsibilities across six explicit layers:

1. **Presentation Layer (`frontend/`)**: Pure HTML5, CSS3 (custom design tokens), and modular ES6+ JavaScript (`api.js`, `auth.js`, `layout.js`, `utils.js`, `charts.js`, and per-page controllers) served by Nginx Alpine.
2. **API & Validation Layer (`backend/app/routes/`, `backend/app/schemas/`)**: Flask Blueprints registered through `flask-smorest` providing versioned `/api/v1/` endpoints, Marshmallow schema validation, and Swagger/OpenAPI documentation at `/api/docs`.
3. **Security & Middleware Layer (`backend/app/middleware/`)**: JWT authentication (`Flask-JWT-Extended`), Role-Based Access Control (`ADMIN`, `STOCK_MANAGER`, `ANALYST`, `VIEWER`), login lockout protection, and centralized error handling.
4. **Business Logic Layer (`backend/app/services/`)**: Transactional stock movements with pessimistic locking (`SELECT ... FOR UPDATE`), idempotent purchase order receiving, dynamic KPI aggregation, deduplicated alerting, and AI replenishment formulas.
5. **Machine Learning Layer (`backend/ml/`)**: Causal preprocessing, strictly past-shifted lag/rolling feature engineering, chronological train/validation/test evaluation, multi-model comparison, and recursive multi-step forecasting with statistical fallback.
6. **Infrastructure Layer (`compose.yaml`, `Dockerfiles`, `nginx.conf`, `database/`)**: Three isolated Docker containers (`frontend`, `backend`, `db`) communicating over the `stockpilot-network` bridge with healthcheck-ordered startup and persistent `mysql-data` volume.

## 2. Network & Reverse Proxy Flow
- Browser connects exclusively to `http://localhost:8080` (configurable via `FRONTEND_PORT`).
- Frontend JavaScript sends relative requests to `/api/v1/...` (never calling `http://backend:5000` directly from the browser).
- Nginx reverse-proxies `/api/` to `http://backend:5000/api/` inside the Docker network.
- Flask/Gunicorn connects to MySQL 8.0 using `DB_HOST=db` on port `3306`.
- MySQL is not exposed on a host port by default, isolating database access to the internal Docker network.

## 3. Production Hardening Recommendations
The local Docker Compose stack runs over HTTP for academic and local evaluation. Before deploying to production:
- Terminate TLS/HTTPS at a reverse proxy (Let's Encrypt / cloud load balancer) and enable HSTS.
- Replace all development secrets in `.env` with strong cryptographically generated keys.
- Set `JWT_COOKIE_CSRF_PROTECT` if migrating tokens from headers to `HttpOnly` cookies.
- Schedule automated `mysqldump` backups of the `mysql-data` volume.
