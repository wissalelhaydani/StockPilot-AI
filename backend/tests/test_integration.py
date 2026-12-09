from tests.conftest import login_as


def test_health_and_readiness(client):
    h = client.get("/api/health")
    assert h.status_code == 200
    assert h.get_json()["status"] == "healthy"

    r = client.get("/api/ready")
    assert r.status_code == 200
    assert r.get_json()["database"] == "connected"


def test_dashboard_kpis_and_charts_reflect_real_data(client):
    headers = login_as(client, "analyst")
    kpis = client.get("/api/v1/dashboard/kpis?days=30", headers=headers)
    assert kpis.status_code == 200
    data = kpis.get_json()
    assert data["total_products"] == 1
    assert data["total_stock_units"] == 60  # 50 in wh1 + 10 in wh2
    assert data["inventory_value"] == 6000.0

    charts = client.get("/api/v1/dashboard/charts?days=30", headers=headers)
    assert charts.status_code == 200
    assert "movements_trend" in charts.get_json()


def test_forecast_and_alerts_and_analytics_flow(client):
    headers = login_as(client, "manager")
    # Outbound movement bringing warehouse 1 stock below minimum (50 - 45 = 5 <= 10)
    client.post(
        "/api/v1/movements",
        headers=headers,
        json={"product_id": 1, "warehouse_id": 1, "movement_type": "STOCK_OUT", "quantity": 45, "reason": "SALE"},
    )

    alerts = client.get("/api/v1/alerts", headers=headers)
    assert alerts.status_code == 200
    assert alerts.get_json()["unread_count"] >= 1

    alert_id = alerts.get_json()["items"][0]["id"]
    mark = client.patch(f"/api/v1/alerts/{alert_id}/read", headers=headers)
    assert mark.status_code == 200
    assert mark.get_json()["alert"]["is_read"] is True

    fc = client.post("/api/v1/forecasts/generate", headers=headers, json={"product_id": 1, "horizon_days": 7})
    assert fc.status_code == 200
    assert len(fc.get_json()["forecasts"]) == 7

    an = client.get("/api/v1/analytics?days=30", headers=headers)
    assert an.status_code == 200
    assert "abc_analysis" in an.get_json()

    csv_exp = client.get("/api/v1/reports/export?type=abc&format=csv&days=30", headers=headers)
    assert csv_exp.status_code == 200
    assert "text/csv" in csv_exp.content_type
