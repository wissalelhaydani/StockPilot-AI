from tests.conftest import login_as


def test_purchase_order_create_partial_full_and_idempotent_receive(client):
    headers = login_as(client, "manager")

    # 1. Create ORDERED PO for 30 units into warehouse 1
    po_res = client.post(
        "/api/v1/purchase-orders",
        headers=headers,
        json={
            "supplier_id": 1,
            "warehouse_id": 1,
            "status": "ORDERED",
            "items": [{"product_id": 1, "quantity_ordered": 30, "unit_cost": 95.0}],
        },
    )
    assert po_res.status_code == 201
    po = po_res.get_json()["purchase_order"]
    po_id = po["id"]
    item_id = po["items"][0]["id"]
    assert po["total_amount"] == 2850.0

    # 2. Partial receive (10 of 30) with idempotency key
    r1 = client.post(
        f"/api/v1/purchase-orders/{po_id}/receive",
        headers=headers,
        json={"idempotency_key": "rcp-key-1", "items": [{"purchase_order_item_id": item_id, "quantity_received": 10}]},
    )
    assert r1.status_code == 200
    assert r1.get_json()["purchase_order"]["status"] == "PARTIALLY_RECEIVED"

    # 3. Duplicate submission with same idempotency key must return 409
    dup = client.post(
        f"/api/v1/purchase-orders/{po_id}/receive",
        headers=headers,
        json={"idempotency_key": "rcp-key-1", "items": [{"purchase_order_item_id": item_id, "quantity_received": 10}]},
    )
    assert dup.status_code == 409

    # 4. Receiving more than remaining (25 > 20) must be rejected (400)
    over = client.post(
        f"/api/v1/purchase-orders/{po_id}/receive",
        headers=headers,
        json={"idempotency_key": "rcp-key-over", "items": [{"purchase_order_item_id": item_id, "quantity_received": 25}]},
    )
    assert over.status_code == 400

    # 5. Receive remaining 20 -> status becomes RECEIVED and stock increases by 30 total (50 -> 80)
    r2 = client.post(
        f"/api/v1/purchase-orders/{po_id}/receive",
        headers=headers,
        json={"idempotency_key": "rcp-key-2", "items": [{"purchase_order_item_id": item_id, "quantity_received": 20}]},
    )
    assert r2.status_code == 200
    assert r2.get_json()["purchase_order"]["status"] == "RECEIVED"

    prod = client.get("/api/v1/products/1", headers=headers).get_json()["product"]
    wh1 = [w for w in prod["warehouse_stocks"] if w["warehouse_id"] == 1][0]
    assert wh1["quantity_on_hand"] == 80
