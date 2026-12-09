from app.extensions import db
from app.models.user import utcnow


class Category(db.Model):
    __tablename__ = "categories"

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    code = db.Column(db.String(32), unique=True, nullable=False)
    name = db.Column(db.String(120), unique=True, nullable=False)
    description = db.Column(db.String(500), nullable=True)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)
    updated_at = db.Column(db.DateTime, nullable=False, default=utcnow, onupdate=utcnow)

    products = db.relationship("Product", back_populates="category", lazy="dynamic")

    def to_dict(self):
        return {
            "id": self.id,
            "code": self.code,
            "name": self.name,
            "description": self.description,
            "product_count": self.products.filter_by(status="ACTIVE").count(),
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }


class Supplier(db.Model):
    __tablename__ = "suppliers"

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    company_name = db.Column(db.String(160), nullable=False, index=True)
    contact_person = db.Column(db.String(120), nullable=False)
    email = db.Column(db.String(150), unique=True, nullable=False)
    phone = db.Column(db.String(40), nullable=False)
    address = db.Column(db.String(255), nullable=False)
    lead_time_days = db.Column(db.Integer, nullable=False, default=7)
    status = db.Column(db.Enum("ACTIVE", "INACTIVE", name="supplier_status"), nullable=False, default="ACTIVE", index=True)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)
    updated_at = db.Column(db.DateTime, nullable=False, default=utcnow, onupdate=utcnow)

    products = db.relationship("Product", back_populates="supplier", lazy="dynamic")
    purchase_orders = db.relationship("PurchaseOrder", back_populates="supplier", lazy="dynamic")

    def to_dict(self):
        return {
            "id": self.id,
            "company_name": self.company_name,
            "contact_person": self.contact_person,
            "email": self.email,
            "phone": self.phone,
            "address": self.address,
            "lead_time_days": self.lead_time_days,
            "status": self.status,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
        }


class Warehouse(db.Model):
    __tablename__ = "warehouses"

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    code = db.Column(db.String(32), unique=True, nullable=False)
    name = db.Column(db.String(120), nullable=False)
    location = db.Column(db.String(255), nullable=False)
    city = db.Column(db.String(100), nullable=False)
    capacity = db.Column(db.Integer, nullable=False, default=10000)
    is_active = db.Column(db.Boolean, nullable=False, default=True)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)
    updated_at = db.Column(db.DateTime, nullable=False, default=utcnow, onupdate=utcnow)

    inventory_levels = db.relationship("InventoryLevel", back_populates="warehouse", lazy="dynamic")

    def to_dict(self):
        return {
            "id": self.id,
            "code": self.code,
            "name": self.name,
            "location": self.location,
            "city": self.city,
            "capacity": self.capacity,
            "is_active": bool(self.is_active),
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }


class Product(db.Model):
    __tablename__ = "products"

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    sku = db.Column(db.String(64), unique=True, nullable=False)
    name = db.Column(db.String(180), nullable=False, index=True)
    description = db.Column(db.Text, nullable=True)
    category_id = db.Column(db.Integer, db.ForeignKey("categories.id"), nullable=False, index=True)
    supplier_id = db.Column(db.Integer, db.ForeignKey("suppliers.id"), nullable=False, index=True)
    purchase_price = db.Column(db.Numeric(12, 2), nullable=False)
    selling_price = db.Column(db.Numeric(12, 2), nullable=False)
    minimum_stock = db.Column(db.Integer, nullable=False, default=10)
    maximum_stock = db.Column(db.Integer, nullable=False, default=500)
    safety_stock = db.Column(db.Integer, nullable=False, default=15)
    lead_time_days = db.Column(db.Integer, nullable=False, default=7)
    unit = db.Column(db.String(32), nullable=False, default="UNIT")
    status = db.Column(db.Enum("ACTIVE", "ARCHIVED", name="product_status"), nullable=False, default="ACTIVE", index=True)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)
    updated_at = db.Column(db.DateTime, nullable=False, default=utcnow, onupdate=utcnow)

    category = db.relationship("Category", back_populates="products")
    supplier = db.relationship("Supplier", back_populates="products")
    inventory_levels = db.relationship("InventoryLevel", back_populates="product", lazy="dynamic")
    movements = db.relationship("StockMovement", back_populates="product", lazy="dynamic")

    def total_stock(self) -> int:
        return sum(lvl.quantity_on_hand for lvl in self.inventory_levels)

    def stock_status(self, current_stock: int | None = None) -> str:
        qty = self.total_stock() if current_stock is None else current_stock
        if qty <= 0:
            return "OUT_OF_STOCK"
        if qty <= self.minimum_stock:
            return "LOW_STOCK"
        if qty > self.maximum_stock:
            return "OVERSTOCK"
        return "NORMAL"

    def to_dict(self, warehouse_id: int | None = None):
        if warehouse_id is not None:
            lvl = self.inventory_levels.filter_by(warehouse_id=warehouse_id).first()
            current_stock = lvl.quantity_on_hand if lvl else 0
        else:
            current_stock = self.total_stock()

        return {
            "id": self.id,
            "sku": self.sku,
            "name": self.name,
            "description": self.description,
            "category_id": self.category_id,
            "category_name": self.category.name if self.category else None,
            "supplier_id": self.supplier_id,
            "supplier_name": self.supplier.company_name if self.supplier else None,
            "purchase_price": float(self.purchase_price),
            "selling_price": float(self.selling_price),
            "current_stock": current_stock,
            "minimum_stock": self.minimum_stock,
            "maximum_stock": self.maximum_stock,
            "safety_stock": self.safety_stock,
            "lead_time_days": self.lead_time_days,
            "unit": self.unit,
            "status": self.status,
            "stock_health": self.stock_status(current_stock),
            "inventory_value": round(current_stock * float(self.purchase_price), 2),
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
        }
