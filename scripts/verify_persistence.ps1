# StockPilot AI — Docker & Persistence Verification Script (PowerShell)
# Uses FRONTEND_PORT (default 8080, or set $env:FRONTEND_PORT=8081 if 8080 is busy)

$Port = if ($env:FRONTEND_PORT) { $env:FRONTEND_PORT } else { "8080" }
Write-Host "Using Frontend Port: $Port" -ForegroundColor Cyan

docker compose config --quiet
docker compose ps
docker network ls
docker volume ls

Write-Host "`n1. Checking Frontend -> Backend -> DB health via Nginx reverse proxy..."
Invoke-RestMethod -Uri "http://localhost:$Port/api/health"
Invoke-RestMethod -Uri "http://localhost:$Port/api/ready"

Write-Host "`n2. Checking MySQL product count inside stockpilot-db..."
docker compose exec -T db mysql -ustockpilot_app -pstockpilot_dev_pass stockpilot_db -e "SELECT COUNT(*) AS product_count, (SELECT COUNT(*) FROM stock_movements) AS movement_count FROM products;"
