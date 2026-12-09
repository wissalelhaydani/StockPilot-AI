from app.extensions import db
from app.models.user import utcnow


class PurchaseOrder(db.Model):
    __tablename__ = "purchase_orders"

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    po_number = db.Column(db.String(64), unique=True, nullable=False)
    supplier_id = db.Column(db.Integer, db.ForeignKey("suppliers.id"), nullable=False, index=True)
    warehouse_id = db.Column(db.Integer, db.ForeignKey("warehouses.id"), nullable=False)
    status = db.Column(
        db.Enum(
            "DRAFT", "PENDING", "APPROVED", "ORDERED",
            "PARTIALLY_RECEIVED", "RECEIVED", "CANCELLED",
            name="po_status_enum",
        ),
        nullable=False,
        default="DRAFT",
        index=True,
    )
    order_date = db.Column(db.Date, nullable=False, index=True)
    expected_delivery_date = db.Column(db.Date, nullable=True)
    received_date = db.Column(db.Date, nullable=True)
    total_amount = db.Column(db.Numeric(14, 2), nullable=False, default=0)
    notes = db.Column(db.Text, nullable=True)
    created_by = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    approved_by = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=True)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)
    updated_at = db.Column(db.DateTime, nullable=False, default=utcnow, onupdate=utcnow)

    supplier = db.relationship("Supplier", back_populates="purchase_orders")
    warehouse = db.relationship("Warehouse")
    creator = db.relationship("User", foreign_keys=[created_by])
    approver = db.relationship("User", foreign_keys=[approved_by])
    items = db.relationship("PurchaseOrderItem", back_populates="purchase_order", cascade="all, delete-orphan")
    receipts = db.relationship("PurchaseReceipt", back_populates="purchase_order")

    def to_dict(self, include_items=True):
        data = {
            "id": self.id,
            "po_number": self.po_number,
            "supplier_id": self.supplier_id,
            "supplier_name": self.supplier.company_name if self.supplier else None,
            "warehouse_id": self.warehouse_id,
            "warehouse_name": self.warehouse.name if self.warehouse else None,
            "status": self.status,
            "order_date": self.order_date.isoformat() if self.order_date else None,
            "expected_delivery_date": self.expected_delivery_date.isoformat() if self.expected_delivery_date else None,
            "received_date": self.received_date.isoformat() if self.received_date else None,
            "total_amount": float(self.total_amount),
            "notes": self.notes,
            "created_by": self.created_by,
            "creator_name": self.creator.full_name if self.creator else None,
            "approved_by": self.approved_by,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }
        if include_items:
            data["items"] = [item.to_dict() for item in self.items]
        return data


class PurchaseOrderItem(db.Model):
    __tablename__ = "purchase_order_items"
    __table_args__ = (
        db.UniqueConstraint("purchase_order_id", "product_id", name="uq_po_item_product"),
    )

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    purchase_order_id = db.Column(db.Integer, db.ForeignKey("purchase_orders.id"), nullable=False)
    product_id = db.Column(db.Integer, db.ForeignKey("products.id"), nullable=False)
    quantity_ordered = db.Column(db.Integer, nullable=False)
    quantity_received = db.Column(db.Integer, nullable=False, default=0)
    unit_cost = db.Column(db.Numeric(12, 2), nullable=False)
    line_total = db.Column(db.Numeric(14, 2), nullable=False)

    purchase_order = db.relationship("PurchaseOrder", back_populates="items")
    product = db.relationship("Product")

    def to_dict(self):
        return {
            "id": self.id,
            "purchase_order_id": self.purchase_order_id,
            "product_id": self.product_id,
            "sku": self.product.sku if self.product else None,
            "product_name": self.product.name if self.product else None,
            "quantity_ordered": self.quantity_ordered,
            "quantity_received": self.quantity_received,
            "quantity_remaining": max(self.quantity_ordered - self.quantity_received, 0),
            "unit_cost": float(self.unit_cost),
            "line_total": float(self.line_total),
        }


class PurchaseReceipt(db.Model):
    __tablename__ = "purchase_receipts"

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    receipt_number = db.Column(db.String(64), unique=True, nullable=False)
    purchase_order_id = db.Column(db.Integer, db.ForeignKey("purchase_orders.id"), nullable=False, index=True)
    warehouse_id = db.Column(db.Integer, db.ForeignKey("warehouses.id"), nullable=False)
    received_by = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    received_at = db.Column(db.DateTime, nullable=False, default=utcnow)
    notes = db.Column(db.Text, nullable=True)
    idempotency_key = db.Column(db.String(100), unique=True, nullable=True)

    purchase_order = db.relationship("PurchaseOrder", back_populates="receipts")
    items = db.relationship("PurchaseReceiptItem", back_populates="receipt", cascade="all, delete-orphan")

    def to_dict(self):
        return {
            "id": self.id,
            "receipt_number": self.receipt_number,
            "purchase_order_id": self.purchase_order_id,
            "warehouse_id": self.warehouse_id,
            "received_by": self.received_by,
            "received_at": self.received_at.isoformat() if self.received_at else None,
            "notes": self.notes,
            "items": [i.to_dict() for i in self.items],
        }


class PurchaseReceiptItem(db.Model):
    __tablename__ = "purchase_receipt_items"

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    purchase_receipt_id = db.Column(db.Integer, db.ForeignKey("purchase_receipts.id"), nullable=False)
    purchase_order_item_id = db.Column(db.Integer, db.ForeignKey("purchase_order_items.id"), nullable=False)
    product_id = db.Column(db.Integer, db.ForeignKey("products.id"), nullable=False)
    quantity_received = db.Column(db.Integer, nullable=False)

    receipt = db.relationship("PurchaseReceipt", back_populates="items")

    def to_dict(self):
        return {
            "id": self.id,
            "purchase_order_item_id": self.purchase_order_item_id,
            "product_id": self.product_id,
            "quantity_received": self.quantity_received,
        }
