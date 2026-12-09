from app.services.replenishment_service import calculate_replenishment_metrics
from tests.conftest import login_as


def test_reorder_point_and_days_of_stock_calculation():
    res = calculate_replenishment_metrics(
        current_stock=40,
        incoming_stock=0,
        avg_daily_demand=5.0,
        lead_time_days=6,
        safety_stock=15,
        minimum_stock=10,
        maximum_stock=500,
        coverage_days=30,
    )
    # Reorder Point = 5 * 6 + 15 = 45
    assert res["reorder_point"] == 45.0
    # Days of Stock = 40 / 5 = 8.0
    assert res["expected_days_of_stock"] == 8.0
    # Target = 5 * (6 + 30) + 15 = 195 -> Recommended = 195 - 40 = 155
    assert res["recommended_order_qty"] == 155
    assert res["urgency"] == "HIGH"


def test_zero_demand_handling():
    res = calculate_replenishment_metrics(
        current_stock=50,
        incoming_stock=0,
        avg_daily_demand=0.0,
        lead_time_days=7,
        safety_stock=10,
        minimum_stock=10,
        maximum_stock=200,
    )
    assert res["expected_days_of_stock"] is None
    assert res["recommended_order_qty"] == 0
    assert res["urgency"] == "LOW"


def test_incoming_stock_reduces_recommended_qty():
    res = calculate_replenishment_metrics(
        current_stock=20,
        incoming_stock=150,
        avg_daily_demand=5.0,
        lead_time_days=6,
        safety_stock=15,
        minimum_stock=10,
        maximum_stock=500,
        coverage_days=30,
    )
    # Target = 195, effective position = 170 -> Recommended = 25
    assert res["recommended_order_qty"] == 25


def test_convert_recommendation_to_draft_po(client):
    headers = login_as(client, "manager")
    # Trigger outbound sale so product #1 has active demand & recommendation
    client.post(
        "/api/v1/movements",
        headers=headers,
        json={"product_id": 1, "warehouse_id": 1, "movement_type": "STOCK_OUT", "quantity": 45, "reason": "SALE"},
    )
    rec_res = client.get("/api/v1/recommendations?refresh=true", headers=headers)
    assert rec_res.status_code == 200
    items = rec_res.get_json()["items"]
    assert len(items) >= 1
    rec = items[0]
    assert rec["recommended_order_qty"] > 0

    conv = client.post(f"/api/v1/recommendations/{rec['id']}/convert-to-po", headers=headers, json={})
    assert conv.status_code == 201
    po = conv.get_json()["purchase_order"]
    assert po["status"] == "DRAFT"
