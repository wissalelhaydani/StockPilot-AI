from tests.conftest import login_as


def test_product_crud_lifecycle(client):
    headers = login_as(client, "manager")

    # Create
    create_res = client.post(
        "/api/v1/products",
        headers=headers,
        json={
            "sku": "SP-NEW-100",
            "name": "Precision Relay",
            "category_id": 1,
            "supplier_id": 1,
            "purchase_price": 45.5,
            "selling_price": 75.0,
            "minimum_stock": 5,
            "maximum_stock": 100,
            "safety_stock": 8,
            "lead_time_days": 4,
            "initial_stock": 0,
        },
    )
    assert create_res.status_code == 201
    pid = create_res.get_json()["product"]["id"]

    # Read
    get_res = client.get(f"/api/v1/products/{pid}", headers=headers)
    assert get_res.status_code == 200
    assert get_res.get_json()["product"]["sku"] == "SP-NEW-100"

    # Update
    upd_res = client.put(
        f"/api/v1/products/{pid}",
        headers=headers,
        json={"name": "Precision Relay v2", "selling_price": 82.0},
    )
    assert upd_res.status_code == 200
    assert upd_res.get_json()["product"]["name"] == "Precision Relay v2"

    # Delete (succeeds because no movements exist)
    del_res = client.delete(f"/api/v1/products/{pid}", headers=headers)
    assert del_res.status_code == 204


def test_duplicate_sku_returns_409(client):
    headers = login_as(client, "manager")
    resp = client.post(
        "/api/v1/products",
        headers=headers,
        json={
            "sku": "SP-TEST-001",
            "name": "Duplicate",
            "category_id": 1,
            "supplier_id": 1,
            "purchase_price": 10,
            "selling_price": 15,
        },
    )
    assert resp.status_code == 409


def test_invalid_product_payload_returns_400(client):
    headers = login_as(client, "manager")
    resp = client.post(
        "/api/v1/products",
        headers=headers,
        json={
            "sku": "SP-BAD-1",
            "name": "Invalid Thresholds",
            "category_id": 1,
            "supplier_id": 1,
            "purchase_price": -5,
            "selling_price": 10,
            "minimum_stock": 100,
            "maximum_stock": 20,
        },
    )
    assert resp.status_code == 400


def test_delete_product_with_movements_blocked_and_archived(client):
    headers = login_as(client, "manager")
    # Record a movement on product #1
    mov = client.post(
        "/api/v1/movements",
        headers=headers,
        json={"product_id": 1, "warehouse_id": 1, "movement_type": "STOCK_IN", "quantity": 5, "reason": "RETURN"},
    )
    assert mov.status_code == 201

    # Destructive delete must be blocked with 409
    del_res = client.delete("/api/v1/products/1", headers=headers)
    assert del_res.status_code == 409

    # Explicit archive succeeds
    arch_res = client.delete("/api/v1/products/1?archive=true", headers=headers)
    assert arch_res.status_code == 200
    assert arch_res.get_json()["product"]["status"] == "ARCHIVED"
