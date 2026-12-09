from tests.conftest import login_as


def test_valid_login_and_me(client):
    headers = login_as(client, "admin", "Password123!")
    resp = client.get("/api/v1/auth/me", headers=headers)
    assert resp.status_code == 200
    assert resp.get_json()["user"]["role"] == "ADMIN"


def test_invalid_password_returns_401(client):
    resp = client.post("/api/v1/auth/login", json={"username": "admin", "password": "WrongPassword!"})
    assert resp.status_code == 401


def test_unauthenticated_access_rejected(client):
    resp = client.get("/api/v1/products")
    assert resp.status_code == 401


def test_rbac_enforcement(client):
    viewer_headers = login_as(client, "viewer")
    # Viewer can read products
    assert client.get("/api/v1/products", headers=viewer_headers).status_code == 200
    # Viewer cannot create products (403)
    resp = client.post(
        "/api/v1/products",
        headers=viewer_headers,
        json={
            "sku": "SP-RBAC-1",
            "name": "Blocked",
            "category_id": 1,
            "supplier_id": 1,
            "purchase_price": 10,
            "selling_price": 20,
        },
    )
    assert resp.status_code == 403

    # Stock Manager cannot access ADMIN-only /users
    manager_headers = login_as(client, "manager")
    assert client.get("/api/v1/users", headers=manager_headers).status_code == 403


def test_login_lockout_after_failed_attempts(client):
    for _ in range(5):
        r = client.post("/api/v1/auth/login", json={"username": "viewer", "password": "bad"})
        assert r.status_code == 401

    locked = client.post("/api/v1/auth/login", json={"username": "viewer", "password": "Password123!"})
    assert locked.status_code == 401
    assert "locked" in locked.get_json()["message"].lower()
