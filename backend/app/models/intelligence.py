from app.extensions import db
from app.models.user import utcnow


class DemandForecast(db.Model):
    __tablename__ = "demand_forecasts"

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    product_id = db.Column(db.Integer, db.ForeignKey("products.id"), nullable=False, index=True)
    warehouse_id = db.Column(db.Integer, db.ForeignKey("warehouses.id"), nullable=True)
    forecast_date = db.Column(db.Date, nullable=False, index=True)
    horizon_days = db.Column(db.Integer, nullable=False)
    predicted_quantity = db.Column(db.Numeric(12, 2), nullable=False)
    lower_bound = db.Column(db.Numeric(12, 2), nullable=True)
    upper_bound = db.Column(db.Numeric(12, 2), nullable=True)
    model_name = db.Column(db.String(100), nullable=False)
    model_version = db.Column(db.String(50), nullable=False)
    mae = db.Column(db.Numeric(10, 4), nullable=True)
    rmse = db.Column(db.Numeric(10, 4), nullable=True)
    wape = db.Column(db.Numeric(10, 4), nullable=True)
    generated_by = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=True)
    generated_at = db.Column(db.DateTime, nullable=False, default=utcnow, index=True)

    product = db.relationship("Product")
    warehouse = db.relationship("Warehouse")

    def to_dict(self):
        return {
            "id": self.id,
            "product_id": self.product_id,
            "warehouse_id": self.warehouse_id,
            "forecast_date": self.forecast_date.isoformat() if self.forecast_date else None,
            "horizon_days": self.horizon_days,
            "predicted_quantity": float(self.predicted_quantity),
            "lower_bound": float(self.lower_bound) if self.lower_bound is not None else None,
            "upper_bound": float(self.upper_bound) if self.upper_bound is not None else None,
            "model_name": self.model_name,
            "model_version": self.model_version,
            "mae": float(self.mae) if self.mae is not None else None,
            "rmse": float(self.rmse) if self.rmse is not None else None,
            "wape": float(self.wape) if self.wape is not None else None,
            "generated_at": self.generated_at.isoformat() if self.generated_at else None,
        }


class ReplenishmentRecommendation(db.Model):
    __tablename__ = "replenishment_recommendations"

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    product_id = db.Column(db.Integer, db.ForeignKey("products.id"), nullable=False, index=True)
    warehouse_id = db.Column(db.Integer, db.ForeignKey("warehouses.id"), nullable=True)
    current_stock = db.Column(db.Integer, nullable=False)
    incoming_stock = db.Column(db.Integer, nullable=False, default=0)
    avg_daily_demand = db.Column(db.Numeric(12, 4), nullable=False)
    forecasted_demand = db.Column(db.Numeric(12, 2), nullable=False)
    lead_time_days = db.Column(db.Integer, nullable=False)
    safety_stock = db.Column(db.Integer, nullable=False)
    reorder_point = db.Column(db.Numeric(12, 2), nullable=False)
    expected_days_of_stock = db.Column(db.Numeric(10, 2), nullable=True)
    recommended_order_qty = db.Column(db.Integer, nullable=False)
    urgency = db.Column(db.Enum("CRITICAL", "HIGH", "MEDIUM", "LOW", name="rec_urgency_enum"), nullable=False, index=True)
    stockout_risk_pct = db.Column(db.Numeric(5, 2), nullable=False, default=0)
    explanation = db.Column(db.Text, nullable=False)
    status = db.Column(db.Enum("OPEN", "CONVERTED_TO_PO", "DISMISSED", name="rec_status_enum"), nullable=False, default="OPEN")
    purchase_order_id = db.Column(db.Integer, db.ForeignKey("purchase_orders.id"), nullable=True)
    generated_at = db.Column(db.DateTime, nullable=False, default=utcnow)

    product = db.relationship("Product")
    warehouse = db.relationship("Warehouse")

    def to_dict(self):
        return {
            "id": self.id,
            "product_id": self.product_id,
            "sku": self.product.sku if self.product else None,
            "product_name": self.product.name if self.product else None,
            "supplier_id": self.product.supplier_id if self.product else None,
            "supplier_name": self.product.supplier.company_name if self.product and self.product.supplier else None,
            "unit_cost": float(self.product.purchase_price) if self.product else 0.0,
            "warehouse_id": self.warehouse_id,
            "warehouse_name": self.warehouse.name if self.warehouse else "All Warehouses",
            "current_stock": self.current_stock,
            "incoming_stock": self.incoming_stock,
            "avg_daily_demand": float(self.avg_daily_demand),
            "forecasted_demand": float(self.forecasted_demand),
            "lead_time_days": self.lead_time_days,
            "safety_stock": self.safety_stock,
            "reorder_point": float(self.reorder_point),
            "expected_days_of_stock": float(self.expected_days_of_stock) if self.expected_days_of_stock is not None else None,
            "recommended_order_qty": self.recommended_order_qty,
            "estimated_cost": round(self.recommended_order_qty * float(self.product.purchase_price), 2) if self.product else 0.0,
            "urgency": self.urgency,
            "stockout_risk_pct": float(self.stockout_risk_pct),
            "explanation": self.explanation,
            "status": self.status,
            "purchase_order_id": self.purchase_order_id,
            "generated_at": self.generated_at.isoformat() if self.generated_at else None,
        }


class Alert(db.Model):
    __tablename__ = "alerts"

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    alert_type = db.Column(
        db.Enum(
            "LOW_STOCK", "OUT_OF_STOCK", "OVERSTOCK",
            "PREDICTED_STOCKOUT", "DELAYED_PO", "UNUSUAL_DEMAND",
            name="alert_type_enum",
        ),
        nullable=False,
    )
    severity = db.Column(db.Enum("CRITICAL", "HIGH", "MEDIUM", "LOW", name="alert_severity_enum"), nullable=False, index=True)
    product_id = db.Column(db.Integer, db.ForeignKey("products.id"), nullable=True)
    warehouse_id = db.Column(db.Integer, db.ForeignKey("warehouses.id"), nullable=True)
    purchase_order_id = db.Column(db.Integer, db.ForeignKey("purchase_orders.id"), nullable=True)
    title = db.Column(db.String(200), nullable=False)
    message = db.Column(db.Text, nullable=False)
    dedup_key = db.Column(db.String(150), unique=True, nullable=False)
    is_read = db.Column(db.Boolean, nullable=False, default=False, index=True)
    read_by = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=True)
    read_at = db.Column(db.DateTime, nullable=True)
    is_resolved = db.Column(db.Boolean, nullable=False, default=False)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow, index=True)
    updated_at = db.Column(db.DateTime, nullable=False, default=utcnow, onupdate=utcnow)

    product = db.relationship("Product")
    warehouse = db.relationship("Warehouse")

    def to_dict(self):
        return {
            "id": self.id,
            "alert_type": self.alert_type,
            "severity": self.severity,
            "product_id": self.product_id,
            "sku": self.product.sku if self.product else None,
            "product_name": self.product.name if self.product else None,
            "warehouse_id": self.warehouse_id,
            "warehouse_name": self.warehouse.name if self.warehouse else None,
            "purchase_order_id": self.purchase_order_id,
            "title": self.title,
            "message": self.message,
            "is_read": bool(self.is_read),
            "read_at": self.read_at.isoformat() if self.read_at else None,
            "is_resolved": bool(self.is_resolved),
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
        }
