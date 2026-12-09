from tests.conftest import login_as


def test_stock_in_and_out_updates_balance(client):
    headers = login_as(client, "manager")

    r_in = client.post(
        "/api/v1/movements",
        headers=headers,
        json={
            "product_id": 1,
            "warehouse_id": 1,
            "movement_type": "STOCK_IN",
            "quantity": 20,
            "reason": "PURCHASE_RECEIPT",
        },
    )
    assert r_in.status_code == 201
    assert r_in.get_json()["movements"][0]["quantity_after"] == 70

    r_out = client.post(
        "/api/v1/movements",
        headers=headers,
        json={
            "product_id": 1,
            "warehouse_id": 1,
            "movement_type": "STOCK_OUT",
            "quantity": 15,
            "reason": "SALE",
        },
    )
    assert r_out.status_code == 201
    assert r_out.get_json()["movements"][0]["quantity_after"] == 55


def test_insufficient_stock_rejected_and_atomic(client):
    headers = login_as(client, "manager")
    resp = client.post(
        "/api/v1/movements",
        headers=headers,
        json={
            "product_id": 1,
            "warehouse_id": 1,
            "movement_type": "STOCK_OUT",
            "quantity": 999,
            "reason": "SALE",
        },
    )
    assert resp.status_code == 409

    # Stock remains unchanged at 50
    prod = client.get("/api/v1/products/1", headers=headers).get_json()["product"]
    wh1 = [w for w in prod["warehouse_stocks"] if w["warehouse_id"] == 1][0]
    assert wh1["quantity_on_hand"] == 50


def test_invalid_zero_or_negative_quantity_rejected(client):
    headers = login_as(client, "manager")
    for bad_qty in (0, -5):
        resp = client.post(
            "/api/v1/movements",
            headers=headers,
            json={
                "product_id": 1,
                "warehouse_id": 1,
                "movement_type": "STOCK_IN",
                "quantity": bad_qty,
                "reason": "OTHER",
            },
        )
        assert resp.status_code == 400


def test_warehouse_transfer_updates_both_warehouses(client):
    headers = login_as(client, "manager")
    resp = client.post(
        "/api/v1/movements",
        headers=headers,
        json={
            "product_id": 1,
            "warehouse_id": 1,
            "target_warehouse_id": 2,
            "movement_type": "TRANSFER",
            "quantity": 12,
            "reason": "TRANSFER",
        },
    )
    assert resp.status_code == 201
    assert len(resp.get_json()["movements"]) == 2

    prod = client.get("/api/v1/products/1", headers=headers).get_json()["product"]
    stocks = {w["warehouse_id"]: w["quantity_on_hand"] for w in prod["warehouse_stocks"]}
    assert stocks[1] == 38  # 50 - 12
    assert stocks[2] == 22  # 10 + 12
