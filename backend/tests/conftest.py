import os
import sys
import pytest

BACKEND_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if BACKEND_DIR not in sys.path:
    sys.path.insert(0, BACKEND_DIR)

from app import create_app
from app.extensions import db
from app.models.user import Role, User, AppSetting
from app.models.catalog import Category, Supplier, Warehouse, Product
from app.models.inventory import InventoryLevel


@pytest.fixture()
def app():
    application = create_app("testing")
    with application.app_context():
        db.create_all()
        _seed_test_baseline()
        yield application
        db.session.remove()
        db.drop_all()


@pytest.fixture()
def client(app):
    return app.test_client()


def _seed_test_baseline():
    roles = {
        "ADMIN": Role(id=1, name="ADMIN", description="Admin"),
        "STOCK_MANAGER": Role(id=2, name="STOCK_MANAGER", description="Manager"),
        "ANALYST": Role(id=3, name="ANALYST", description="Analyst"),
        "VIEWER": Role(id=4, name="VIEWER", description="Viewer"),
    }
    db.session.add_all(roles.values())
    db.session.flush()

    for uname, rname in [("admin", "ADMIN"), ("manager", "STOCK_MANAGER"), ("analyst", "ANALYST"), ("viewer", "VIEWER")]:
        u = User(
            username=uname,
            email=f"{uname}@test.local",
            full_name=uname.title(),
            role_id=roles[rname].id,
            is_active=True,
        )
        u.set_password("Password123!")
        db.session.add(u)

    db.session.add(AppSetting(setting_key="currency", setting_value="MAD"))
    db.session.add(AppSetting(setting_key="replenishment_coverage_days", setting_value="30"))

    cat = Category(code="ELEC", name="Electronics", description="Test category")
    sup = Supplier(
        company_name="Atlas Supply",
        contact_person="Karim",
        email="atlas@test.local",
        phone="+212520000000",
        address="Casablanca",
        lead_time_days=5,
        status="ACTIVE",
    )
    wh1 = Warehouse(code="WH-CAS", name="Casablanca Hub", location="Sapino", city="Casablanca", capacity=5000)
    wh2 = Warehouse(code="WH-RAB", name="Rabat Depot", location="Technopolis", city="Rabat", capacity=3000)
    db.session.add_all([cat, sup, wh1, wh2])
    db.session.flush()

    prod = Product(
        sku="SP-TEST-001",
        name="Test Industrial Sensor",
        category_id=cat.id,
        supplier_id=sup.id,
        purchase_price=100.00,
        selling_price=150.00,
        minimum_stock=10,
        maximum_stock=200,
        safety_stock=15,
        lead_time_days=5,
        unit="UNIT",
        status="ACTIVE",
    )
    db.session.add(prod)
    db.session.flush()

    db.session.add(InventoryLevel(product_id=prod.id, warehouse_id=wh1.id, quantity_on_hand=50, reserved_quantity=0))
    db.session.add(InventoryLevel(product_id=prod.id, warehouse_id=wh2.id, quantity_on_hand=10, reserved_quantity=0))
    db.session.commit()


def login_as(client, username="admin", password="Password123!"):
    resp = client.post("/api/v1/auth/login", json={"username": username, "password": password})
    assert resp.status_code == 200, resp.get_json()
    token = resp.get_json()["access_token"]
    return {"Authorization": f"Bearer {token}"}
