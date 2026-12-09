from app.extensions import db
from app.models.user import utcnow


class InventoryLevel(db.Model):
    __tablename__ = "inventory_levels"
    __table_args__ = (
        db.UniqueConstraint("product_id", "warehouse_id", name="uq_inventory_product_warehouse"),
    )

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    product_id = db.Column(db.Integer, db.ForeignKey("products.id"), nullable=False)
    warehouse_id = db.Column(db.Integer, db.ForeignKey("warehouses.id"), nullable=False, index=True)
    quantity_on_hand = db.Column(db.Integer, nullable=False, default=0, index=True)
    reserved_quantity = db.Column(db.Integer, nullable=False, default=0)
    updated_at = db.Column(db.DateTime, nullable=False, default=utcnow, onupdate=utcnow)

    product = db.relationship("Product", back_populates="inventory_levels")
    warehouse = db.relationship("Warehouse", back_populates="inventory_levels")

    @property
    def available_quantity(self) -> int:
        return max(self.quantity_on_hand - self.reserved_quantity, 0)

    def to_dict(self):
        return {
            "id": self.id,
            "product_id": self.product_id,
            "sku": self.product.sku if self.product else None,
            "product_name": self.product.name if self.product else None,
            "category_name": self.product.category.name if self.product and self.product.category else None,
            "warehouse_id": self.warehouse_id,
            "warehouse_code": self.warehouse.code if self.warehouse else None,
            "warehouse_name": self.warehouse.name if self.warehouse else None,
            "quantity_on_hand": self.quantity_on_hand,
            "reserved_quantity": self.reserved_quantity,
            "available_quantity": self.available_quantity,
            "minimum_stock": self.product.minimum_stock if self.product else 0,
            "maximum_stock": self.product.maximum_stock if self.product else 0,
            "safety_stock": self.product.safety_stock if self.product else 0,
            "unit_cost": float(self.product.purchase_price) if self.product else 0.0,
            "stock_value": round(self.quantity_on_hand * float(self.product.purchase_price), 2) if self.product else 0.0,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
        }


class StockMovement(db.Model):
    __tablename__ = "stock_movements"

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    product_id = db.Column(db.Integer, db.ForeignKey("products.id"), nullable=False, index=True)
    warehouse_id = db.Column(db.Integer, db.ForeignKey("warehouses.id"), nullable=False, index=True)
    target_warehouse_id = db.Column(db.Integer, db.ForeignKey("warehouses.id"), nullable=True)
    movement_type = db.Column(
        db.Enum("STOCK_IN", "STOCK_OUT", "ADJUSTMENT", "TRANSFER_OUT", "TRANSFER_IN", name="movement_type_enum"),
        nullable=False,
    )
    quantity = db.Column(db.Integer, nullable=False)
    quantity_before = db.Column(db.Integer, nullable=False)
    quantity_after = db.Column(db.Integer, nullable=False)
    reason = db.Column(
        db.Enum(
            "SALE", "CONSUMPTION", "PURCHASE_RECEIPT", "RETURN", "DAMAGE",
            "CYCLE_COUNT", "TRANSFER", "INITIAL", "OTHER",
            name="movement_reason_enum",
        ),
        nullable=False,
        default="OTHER",
    )
    reference = db.Column(db.String(100), nullable=True)
    notes = db.Column(db.Text, nullable=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    movement_date = db.Column(db.DateTime, nullable=False, default=utcnow, index=True)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)

    product = db.relationship("Product", back_populates="movements")
    warehouse = db.relationship("Warehouse", foreign_keys=[warehouse_id])
    target_warehouse = db.relationship("Warehouse", foreign_keys=[target_warehouse_id])
    user = db.relationship("User")

    def to_dict(self):
        return {
            "id": self.id,
            "product_id": self.product_id,
            "sku": self.product.sku if self.product else None,
            "product_name": self.product.name if self.product else None,
            "warehouse_id": self.warehouse_id,
            "warehouse_name": self.warehouse.name if self.warehouse else None,
            "target_warehouse_id": self.target_warehouse_id,
            "target_warehouse_name": self.target_warehouse.name if self.target_warehouse else None,
            "movement_type": self.movement_type,
            "quantity": self.quantity,
            "quantity_before": self.quantity_before,
            "quantity_after": self.quantity_after,
            "reason": self.reason,
            "reference": self.reference,
            "notes": self.notes,
            "user_id": self.user_id,
            "username": self.user.username if self.user else None,
            "movement_date": self.movement_date.isoformat() if self.movement_date else None,
        }
