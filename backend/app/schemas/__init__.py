from marshmallow import Schema, fields, validate, validates_schema, ValidationError


class LoginSchema(Schema):
    username = fields.String(required=True, validate=validate.Length(min=1, max=150))
    password = fields.String(required=True, validate=validate.Length(min=1, max=200))


class ChangePasswordSchema(Schema):
    current_password = fields.String(required=True)
    new_password = fields.String(required=True, validate=validate.Length(min=8, max=128))


class UserCreateSchema(Schema):
    username = fields.String(required=True, validate=validate.Length(min=3, max=80))
    email = fields.Email(required=True)
    full_name = fields.String(required=True, validate=validate.Length(min=2, max=150))
    password = fields.String(required=True, validate=validate.Length(min=8, max=128))
    role = fields.String(
        required=True,
        validate=validate.OneOf(["ADMIN", "STOCK_MANAGER", "ANALYST", "VIEWER"]),
    )
    is_active = fields.Boolean(load_default=True)


class UserUpdateSchema(Schema):
    email = fields.Email()
    full_name = fields.String(validate=validate.Length(min=2, max=150))
    role = fields.String(
        validate=validate.OneOf(["ADMIN", "STOCK_MANAGER", "ANALYST", "VIEWER"])
    )
    is_active = fields.Boolean()
    password = fields.String(validate=validate.Length(min=8, max=128))


class CategorySchema(Schema):
    code = fields.String(required=True, validate=validate.Length(min=2, max=32))
    name = fields.String(required=True, validate=validate.Length(min=2, max=120))
    description = fields.String(allow_none=True, validate=validate.Length(max=500))


class SupplierSchema(Schema):
    company_name = fields.String(required=True, validate=validate.Length(min=2, max=160))
    contact_person = fields.String(required=True, validate=validate.Length(min=2, max=120))
    email = fields.Email(required=True)
    phone = fields.String(required=True, validate=validate.Length(min=5, max=40))
    address = fields.String(required=True, validate=validate.Length(min=3, max=255))
    lead_time_days = fields.Integer(load_default=7, validate=validate.Range(min=1, max=180))
    status = fields.String(load_default="ACTIVE", validate=validate.OneOf(["ACTIVE", "INACTIVE"]))


class WarehouseSchema(Schema):
    code = fields.String(required=True, validate=validate.Length(min=2, max=32))
    name = fields.String(required=True, validate=validate.Length(min=2, max=120))
    location = fields.String(required=True, validate=validate.Length(min=2, max=255))
    city = fields.String(required=True, validate=validate.Length(min=2, max=100))
    capacity = fields.Integer(load_default=10000, validate=validate.Range(min=1))
    is_active = fields.Boolean(load_default=True)


class ProductSchema(Schema):
    sku = fields.String(required=True, validate=validate.Length(min=2, max=64))
    name = fields.String(required=True, validate=validate.Length(min=2, max=180))
    description = fields.String(allow_none=True)
    category_id = fields.Integer(required=True)
    supplier_id = fields.Integer(required=True)
    purchase_price = fields.Float(required=True, validate=validate.Range(min=0))
    selling_price = fields.Float(required=True, validate=validate.Range(min=0))
    minimum_stock = fields.Integer(load_default=10, validate=validate.Range(min=0))
    maximum_stock = fields.Integer(load_default=500, validate=validate.Range(min=1))
    safety_stock = fields.Integer(load_default=15, validate=validate.Range(min=0))
    lead_time_days = fields.Integer(load_default=7, validate=validate.Range(min=1, max=180))
    unit = fields.String(load_default="UNIT", validate=validate.Length(min=1, max=32))
    status = fields.String(load_default="ACTIVE", validate=validate.OneOf(["ACTIVE", "ARCHIVED"]))
    initial_stock = fields.Integer(load_default=0, validate=validate.Range(min=0))
    warehouse_id = fields.Integer(allow_none=True)

    @validates_schema
    def validate_thresholds(self, data, **kwargs):
        min_s = data.get("minimum_stock", 0)
        max_s = data.get("maximum_stock", 500)
        if min_s is not None and max_s is not None and max_s < min_s:
            raise ValidationError("maximum_stock must be greater than or equal to minimum_stock")


class StockMovementCreateSchema(Schema):
    product_id = fields.Integer(required=True)
    warehouse_id = fields.Integer(required=True)
    target_warehouse_id = fields.Integer(allow_none=True)
    movement_type = fields.String(
        required=True,
        validate=validate.OneOf(["STOCK_IN", "STOCK_OUT", "ADJUSTMENT", "TRANSFER"]),
    )
    quantity = fields.Integer(required=True, validate=validate.Range(min=1))
    adjustment_direction = fields.String(
        load_default="INCREASE",
        validate=validate.OneOf(["INCREASE", "DECREASE"]),
    )
    reason = fields.String(
        load_default="OTHER",
        validate=validate.OneOf([
            "SALE", "CONSUMPTION", "PURCHASE_RECEIPT", "RETURN",
            "DAMAGE", "CYCLE_COUNT", "TRANSFER", "INITIAL", "OTHER",
        ]),
    )
    reference = fields.String(allow_none=True, validate=validate.Length(max=100))
    notes = fields.String(allow_none=True, validate=validate.Length(max=1000))

    @validates_schema
    def validate_transfer(self, data, **kwargs):
        if data.get("movement_type") == "TRANSFER":
            target = data.get("target_warehouse_id")
            if not target:
                raise ValidationError("target_warehouse_id is required for TRANSFER")
            if target == data.get("warehouse_id"):
                raise ValidationError("Source and target warehouse must be different")


class PurchaseOrderItemInputSchema(Schema):
    product_id = fields.Integer(required=True)
    quantity_ordered = fields.Integer(required=True, validate=validate.Range(min=1))
    unit_cost = fields.Float(allow_none=True, validate=validate.Range(min=0))


class PurchaseOrderCreateSchema(Schema):
    supplier_id = fields.Integer(required=True)
    warehouse_id = fields.Integer(required=True)
    order_date = fields.Date(allow_none=True)
    expected_delivery_date = fields.Date(allow_none=True)
    status = fields.String(
        load_default="DRAFT",
        validate=validate.OneOf(["DRAFT", "PENDING", "APPROVED", "ORDERED"]),
    )
    notes = fields.String(allow_none=True)
    items = fields.List(fields.Nested(PurchaseOrderItemInputSchema), required=True, validate=validate.Length(min=1))


class PurchaseOrderUpdateSchema(Schema):
    status = fields.String(
        validate=validate.OneOf(["DRAFT", "PENDING", "APPROVED", "ORDERED", "CANCELLED"])
    )
    expected_delivery_date = fields.Date(allow_none=True)
    notes = fields.String(allow_none=True)


class PurchaseOrderReceiveItemSchema(Schema):
    purchase_order_item_id = fields.Integer(required=True)
    quantity_received = fields.Integer(required=True, validate=validate.Range(min=1))


class PurchaseOrderReceiveSchema(Schema):
    idempotency_key = fields.String(allow_none=True, validate=validate.Length(max=100))
    notes = fields.String(allow_none=True)
    items = fields.List(fields.Nested(PurchaseOrderReceiveItemSchema), required=True, validate=validate.Length(min=1))


class ForecastGenerateSchema(Schema):
    product_id = fields.Integer(required=True)
    warehouse_id = fields.Integer(allow_none=True)
    horizon_days = fields.Integer(load_default=14, validate=validate.OneOf([7, 14, 30]))
