import csv
import io
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from app.models.catalog import Product, Supplier
from app.models.inventory import InventoryLevel, StockMovement
from app.models.procurement import PurchaseOrder
from app.services.catalog_service import supplier_with_metrics
from app.services.forecast_service import get_model_status


def utcnow():
    return datetime.now(timezone.utc).replace(tzinfo=None)


def compute_abc_analysis(days: int = 90, warehouse_id: int | None = None) -> dict:
    days = max(int(days or 90), 7)
    since = utcnow() - timedelta(days=days)
    products = {p.id: p for p in Product.query.filter_by(status="ACTIVE").all()}

    mov_q = StockMovement.query.filter(
        StockMovement.movement_type == "STOCK_OUT",
        StockMovement.reason.in_(["SALE", "CONSUMPTION"]),
        StockMovement.movement_date >= since,
    )
    if warehouse_id:
        mov_q = mov_q.filter(StockMovement.warehouse_id == int(warehouse_id))

    units_sold = defaultdict(int)
    for m in mov_q.all():
        units_sold[m.product_id] += m.quantity

    rows = []
    for pid, p in products.items():
        qty = units_sold.get(pid, 0)
        consumption_value = round(qty * float(p.purchase_price), 2)
        rows.append({
            "product_id": pid,
            "sku": p.sku,
            "name": p.name,
            "category_name": p.category.name if p.category else "",
            "units_consumed": qty,
            "unit_cost": float(p.purchase_price),
            "consumption_value": consumption_value,
            "current_stock": p.total_stock(),
        })

    rows.sort(key=lambda r: r["consumption_value"], reverse=True)
    total_val = sum(r["consumption_value"] for r in rows)

    cumulative = 0.0
    class_counts = {"A": 0, "B": 0, "C": 0}
    class_values = {"A": 0.0, "B": 0.0, "C": 0.0}

    for r in rows:
        if total_val > 0:
            share = (r["consumption_value"] / total_val) * 100.0
            cumulative += share
            if cumulative <= 80.0:
                abc_class = "A"
            elif cumulative <= 95.0:
                abc_class = "B"
            else:
                abc_class = "C"
        else:
            share = 0.0
            abc_class = "C"

        r["value_share_pct"] = round(share, 2)
        r["cumulative_pct"] = round(min(cumulative, 100.0), 2)
        r["abc_class"] = abc_class
        class_counts[abc_class] += 1
        class_values[abc_class] += r["consumption_value"]

    return {
        "period_days": days,
        "total_consumption_value": round(total_val, 2),
        "summary": {
            cls: {
                "product_count": class_counts[cls],
                "total_value": round(class_values[cls], 2),
                "value_pct": round((class_values[cls] / total_val) * 100.0, 1) if total_val > 0 else 0.0,
            }
            for cls in ("A", "B", "C")
        },
        "items": rows,
    }


def get_full_analytics(days: int = 90, warehouse_id: int | None = None) -> dict:
    abc = compute_abc_analysis(days=days, warehouse_id=warehouse_id)
    suppliers = [supplier_with_metrics(s) for s in Supplier.query.all()]
    suppliers.sort(key=lambda s: s["total_spend"], reverse=True)

    since = utcnow() - timedelta(days=days)
    mov_q = StockMovement.query.filter(StockMovement.movement_date >= since)
    if warehouse_id:
        mov_q = mov_q.filter(StockMovement.warehouse_id == int(warehouse_id))

    movement_breakdown = defaultdict(lambda: {"count": 0, "total_units": 0})
    for m in mov_q.all():
        movement_breakdown[m.movement_type]["count"] += 1
        movement_breakdown[m.movement_type]["total_units"] += m.quantity

    # Inventory health distribution
    products = Product.query.filter_by(status="ACTIVE").all()
    health_counts = {"NORMAL": 0, "LOW_STOCK": 0, "OUT_OF_STOCK": 0, "OVERSTOCK": 0}
    for p in products:
        health_counts[p.stock_status()] += 1

    return {
        "period_days": days,
        "inventory_health": health_counts,
        "abc_analysis": abc,
        "supplier_performance": suppliers,
        "movement_analysis": [
            {"movement_type": k, **v} for k, v in movement_breakdown.items()
        ],
        "forecast_performance": get_model_status(),
    }


def export_report_csv(report_type: str, days: int = 90) -> tuple[str, str]:
    output = io.StringIO()
    writer = csv.writer(output)

    if report_type == "abc":
        data = compute_abc_analysis(days=days)
        writer.writerow(["SKU", "Product Name", "Category", "Units Consumed", "Consumption Value", "Share %", "Cumulative %", "ABC Class"])
        for r in data["items"]:
            writer.writerow([
                r["sku"], r["name"], r["category_name"], r["units_consumed"],
                r["consumption_value"], r["value_share_pct"], r["cumulative_pct"], r["abc_class"],
            ])
        return output.getvalue(), f"stockpilot_abc_analysis_{days}d.csv"

    if report_type == "suppliers":
        rows = [supplier_with_metrics(s) for s in Supplier.query.all()]
        writer.writerow(["Company", "Contact", "Email", "Lead Time (d)", "Products", "Orders", "Total Spend", "On-Time Rate %", "Status"])
        for r in rows:
            writer.writerow([
                r["company_name"], r["contact_person"], r["email"], r["lead_time_days"],
                r["product_count"], r["order_count"], r["total_spend"],
                r["on_time_delivery_rate"] if r["on_time_delivery_rate"] is not None else "N/A",
                r["status"],
            ])
        return output.getvalue(), "stockpilot_supplier_performance.csv"

    if report_type == "purchase_orders":
        pos = PurchaseOrder.query.order_by(PurchaseOrder.order_date.desc()).all()
        writer.writerow(["PO Number", "Supplier", "Warehouse", "Status", "Order Date", "Expected Delivery", "Total Amount"])
        for po in pos:
            writer.writerow([
                po.po_number, po.supplier.company_name if po.supplier else "",
                po.warehouse.name if po.warehouse else "", po.status,
                po.order_date.isoformat(),
                po.expected_delivery_date.isoformat() if po.expected_delivery_date else "",
                float(po.total_amount),
            ])
        return output.getvalue(), "stockpilot_purchase_orders.csv"

    # Default: inventory valuation report
    lvls = InventoryLevel.query.join(Product).order_by(Product.sku.asc()).all()
    writer.writerow(["SKU", "Product Name", "Warehouse", "On Hand", "Reserved", "Available", "Unit Cost", "Stock Value"])
    for lvl in lvls:
        d = lvl.to_dict()
        writer.writerow([
            d["sku"], d["product_name"], d["warehouse_name"],
            d["quantity_on_hand"], d["reserved_quantity"], d["available_quantity"],
            d["unit_cost"], d["stock_value"],
        ])
    return output.getvalue(), "stockpilot_inventory_valuation.csv"


def _pdf_escape(text: str) -> str:
    return str(text).replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")


def _build_simple_pdf(title: str, subtitle: str, lines: list[str]) -> bytes:
    """Generate a valid multi-line PDF 1.4 report using standard Helvetica fonts (no external binary deps)."""
    page_lines = [lines[i:i + 44] for i in range(0, max(len(lines), 1), 44)]
    objects = []

    # 1: Catalog, 2: Pages, 3: Font Regular, 4: Font Bold
    objects.append(b"1 0 obj << /Type /Catalog /Pages 2 0 R >> endobj\n")
    page_ids = []
    next_id = 5
    content_and_page_objs = []

    for idx, chunk in enumerate(page_lines):
        content_id = next_id
        page_id = next_id + 1
        next_id += 2
        page_ids.append(page_id)

        stream_cmds = ["BT\n"]
        if idx == 0:
            stream_cmds.append(f"/F2 15 Tf 42 795 Td ({_pdf_escape(title)}) Tj\n")
            stream_cmds.append(f"/F1 9 Tf 0 -18 Td ({_pdf_escape(subtitle)}) Tj\n")
            stream_cmds.append("0 -20 Td\n")
        else:
            stream_cmds.append("42 795 Td\n")
        stream_cmds.append("/F1 9 Tf 14 TL\n")
        for line in chunk:
            stream_cmds.append(f"({_pdf_escape(line)}) Tj T*\n")
        stream_cmds.append("ET\n")
        stream_bytes = "".join(stream_cmds).encode("latin-1", errors="replace")

        content_and_page_objs.append(
            f"{content_id} 0 obj << /Length {len(stream_bytes)} >> stream\n".encode("ascii")
            + stream_bytes
            + b"endstream endobj\n"
        )
        content_and_page_objs.append(
            f"{page_id} 0 obj << /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] "
            f"/Resources << /Font << /F1 3 0 R /F2 4 0 R >> >> /Contents {content_id} 0 R >> endobj\n".encode("ascii")
        )

    kids = " ".join(f"{pid} 0 R" for pid in page_ids)
    objects.append(f"2 0 obj << /Type /Pages /Kids [{kids}] /Count {len(page_ids)} >> endobj\n".encode("ascii"))
    objects.append(b"3 0 obj << /Type /Font /Subtype /Type1 /BaseFont /Courier >> endobj\n")
    objects.append(b"4 0 obj << /Type /Font /Subtype /Type1 /BaseFont /Helvetica-Bold >> endobj\n")
    objects.extend(content_and_page_objs)

    buf = io.BytesIO()
    buf.write(b"%PDF-1.4\n")
    offsets = []
    for obj in objects:
        offsets.append(buf.tell())
        buf.write(obj)

    xref_pos = buf.tell()
    buf.write(f"xref\n0 {len(objects) + 1}\n0000000000 65535 f \n".encode("ascii"))
    for off in offsets:
        buf.write(f"{off:010d} 00000 n \n".encode("ascii"))
    buf.write(
        f"trailer << /Size {len(objects) + 1} /Root 1 0 R >>\nstartxref\n{xref_pos}\n%%EOF\n".encode("ascii")
    )
    return buf.getvalue()


def export_report_pdf(report_type: str, days: int = 90) -> tuple[bytes, str]:
    title = "StockPilot AI - Executive Analytics Report"
    subtitle = f"Type: {report_type.upper()} | Period: Last {days} days | Generated: {utcnow().strftime('%Y-%m-%d %H:%M UTC')}"
    lines = []

    if report_type == "abc":
        abc = compute_abc_analysis(days=days)
        lines.append(f"{'SKU':<12} {'PRODUCT':<28} {'UNITS':>7} {'VALUE':>12} {'SHARE':>7} {'CLS':>4}")
        lines.append("-" * 76)
        for r in abc["items"][:60]:
            lines.append(
                f"{r['sku'][:12]:<12} {r['name'][:28]:<28} {r['units_consumed']:>7} "
                f"{r['consumption_value']:>12.2f} {r['value_share_pct']:>6.1f}% {r['abc_class']:>4}"
            )
        filename = f"stockpilot_abc_report_{days}d.pdf"
    else:
        products = Product.query.filter_by(status="ACTIVE").order_by(Product.sku.asc()).limit(60).all()
        lines.append(f"{'SKU':<12} {'PRODUCT':<28} {'STOCK':>7} {'MIN':>6} {'HEALTH':<13} {'VALUE':>10}")
        lines.append("-" * 80)
        for p in products:
            qty = p.total_stock()
            lines.append(
                f"{p.sku[:12]:<12} {p.name[:28]:<28} {qty:>7} {p.minimum_stock:>6} "
                f"{p.stock_status(qty):<13} {qty * float(p.purchase_price):>10.2f}"
            )
        filename = "stockpilot_inventory_report.pdf"

    return _build_simple_pdf(title, subtitle, lines), filename
