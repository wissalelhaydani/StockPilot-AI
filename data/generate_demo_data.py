"""
StockPilot AI — Reproducible Synthetic Dataset & Idempotent SQL Seed Generator
------------------------------------------------------------------------------
Generates realistic B2B inventory, supplier, purchase order, and 18-month
time-series demand data (clearly identified as synthetic demonstration data).

Fixed random seed = 42 for full reproducibility.
Outputs:
  - data/raw/*.csv
  - database/seed.sql (idempotent INSERT IGNORE statements)
"""

import csv
import os
from datetime import date, datetime, timedelta
import numpy as np
import pandas as pd
from werkzeug.security import generate_password_hash

SEED = 42
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW_DIR = os.path.join(BASE_DIR, "data", "raw")
SEED_SQL_PATH = os.path.join(BASE_DIR, "database", "seed.sql")


def sql_str(val) -> str:
    if val is None:
        return "NULL"
    s = str(val).replace("\\", "\\\\").replace("'", "\\'")
    return f"'{s}'"


def main():
    os.makedirs(RAW_DIR, exist_ok=True)
    rng = np.random.default_rng(SEED)
    today = date.today()
    start_date = today - timedelta(days=540)  # 18 months history

    # 1. Demo Users (all 4 RBAC roles)
    users = [
        (1, "admin", "admin@stockpilot.local", "Salma Bennani", 1, "Admin@StockPilot2026!"),
        (2, "manager", "manager@stockpilot.local", "Karim El Amrani", 2, "Manager@StockPilot2026!"),
        (3, "analyst", "analyst@stockpilot.local", "Nadia Chraibi", 3, "Analyst@StockPilot2026!"),
        (4, "viewer", "viewer@stockpilot.local", "Youssef Tazi", 4, "Viewer@StockPilot2026!"),
    ]

    # 2. Warehouses (3)
    warehouses = [
        (1, "WH-CAS", "Casablanca Central Hub", "Zone Industrielle Sapino, Lot 42", "Casablanca", 35000),
        (2, "WH-RAB", "Rabat Regional Depot", "Technopolis Logistics Park, B3", "Rabat", 20000),
        (3, "WH-TNG", "Tangier Port Logistics", "Tangier Free Zone, Module 18", "Tangier", 25000),
    ]

    # 3. Categories (10)
    categories = [
        (1, "ELEC", "Industrial Electronics", "Sensors, controllers, relays, and power modules"),
        (2, "COMP", "IT & Peripherals", "Workstations, barcode scanners, printers, and accessories"),
        (3, "NETW", "Networking Hardware", "Switches, industrial routers, fiber optics, and cabling"),
        (4, "PACK", "Packaging Materials", "Corrugated boxes, stretch film, pallet wraps, and labels"),
        (5, "TOOL", "Industrial Tooling", "Precision tools, torque drivers, and maintenance kits"),
        (6, "SAFE", "Safety & PPE", "Helmets, high-vis vests, safety gloves, and eyewear"),
        (7, "HVAC", "HVAC & Energy", "Cooling fans, thermostats, UPS units, and filters"),
        (8, "OFFC", "Office & Operations", "Thermal paper rolls, toner cartridges, and stationery"),
        (9, "CONS", "Maintenance Consumables", "Lubricants, adhesives, fasteners, and seals"),
        (10, "LOGI", "Warehouse Equipment", "Pallet jacks, shelving brackets, and RFID tags"),
    ]

    # 4. Suppliers (18)
    supplier_names = [
        "Atlas Industrial Supply", "Maghreb Tech Distribution", "CasaPack Solutions",
        "NordAfrica Logistics Equip", "Rabat Precision Tools", "Mediterranee Cables & Net",
        "Souss Safety Systems", "Anfa Office & Print", "Tanger Med Components",
        "Atlas HVAC Engineering", "Fes Fasteners & Seals", "Maroc Barcode & AutoID",
        "Iberia Maghreb Hardware", "Kenitra Packaging Corp", "Agadir Energy & UPS",
        "Oujda MRO Supplies", "Settat Industrial Bearings", "GlobalLink Euro-Maroc",
    ]
    cities = ["Casablanca", "Rabat", "Tangier", "Kenitra", "Marrakech", "Fes", "Agadir"]
    suppliers = []
    for idx, cname in enumerate(supplier_names, start=1):
        city = cities[(idx - 1) % len(cities)]
        lead_time = int(rng.integers(3, 18))
        suppliers.append({
            "id": idx,
            "company_name": cname,
            "contact_person": f"Contact {cname.split()[0]}",
            "email": f"procurement@{cname.lower().replace(' ', '').replace('&', '')}.ma",
            "phone": f"+212-5{20 + (idx % 9)}-{100000 + idx * 137}",
            "address": f"Parc Industriel {idx * 4}, {city}, Morocco",
            "lead_time_days": lead_time,
            "status": "ACTIVE" if idx <= 17 else "INACTIVE",
        })

    # 5. Products (160)
    adjectives = ["Pro", "Industrial", "Heavy-Duty", "Compact", "Smart", "Precision", "Standard", "Eco"]
    cat_nouns = {
        1: ["PLC Module", "Proximity Sensor", "24V Power Supply", "Relay Switch", "Thermal Controller"],
        2: ["Barcode Scanner", "Thermal Label Printer", "POS Terminal", "USB-C Dock", "Rugged Tablet"],
        3: ["Gigabit Switch", "Industrial Router", "Cat6 Patch Cable", "SFP Fiber Module", "Access Point"],
        4: ["Corrugated Carton", "Stretch Film Roll", "Thermal Shipping Label", "Kraft Tape", "Pallet Strap"],
        5: ["Torque Wrench", "Digital Multimeter", "Crimping Pliers", "Drill Bit Set", "Hex Key Kit"],
        6: ["Safety Helmet", "Cut-Resistant Gloves", "High-Vis Vest", "Protective Goggles", "Ear Defenders"],
        7: ["Panel Cooling Fan", "Smart Thermostat", "Line-Interactive UPS", "HEPA Filter", "Surge Protector"],
        8: ["Toner Cartridge", "A4 Paper Ream", "Thermal Receipt Roll", "Archive Binder", "Dry-Erase Kit"],
        9: ["Silicone Lubricant", "Epoxy Adhesive", "Stainless Bolt Pack", "O-Ring Seal Kit", "Cable Tie Pack"],
        10: ["RFID Pallet Tag", "Shelf Bin Divider", "Safety Bollard", "Floor Marking Tape", "Hand Truck Wheel"],
    }

    products = []
    profiles = []  # ML demand profile per product
    for pid in range(1, 161):
        cat_id = ((pid - 1) % 10) + 1
        sup_id = ((pid - 1) % 17) + 1
        adj = adjectives[(pid - 1) % len(adjectives)]
        noun = cat_nouns[cat_id][((pid - 1) // 10) % len(cat_nouns[cat_id])]
        sku = f"SP-{cat_id:02d}{pid:03d}"
        name = f"{adj} {noun} #{pid:03d}"

        purchase_price = round(float(rng.uniform(25.0, 2400.0)), 2)
        margin = float(rng.uniform(1.22, 1.55))
        selling_price = round(purchase_price * margin, 2)

        # Assign demand tier: 25% fast, 45% medium, 25% slow, 5% very low / intermittent
        tier_roll = rng.random()
        if tier_roll < 0.25:
            base_daily = float(rng.uniform(8.0, 22.0))
            tier = "FAST"
        elif tier_roll < 0.70:
            base_daily = float(rng.uniform(2.5, 8.0))
            tier = "MEDIUM"
        elif tier_roll < 0.95:
            base_daily = float(rng.uniform(0.5, 2.5))
            tier = "SLOW"
        else:
            base_daily = float(rng.uniform(0.1, 0.5))
            tier = "INTERMITTENT"

        lead_time = suppliers[sup_id - 1]["lead_time_days"]
        safety_stock = max(int(round(base_daily * 4.5)), 5)
        min_stock = max(int(round(base_daily * 3.0)), 4)
        max_stock = max(int(round(base_daily * 45.0)) + safety_stock, 80)

        products.append({
            "id": pid,
            "sku": sku,
            "name": name,
            "description": f"Synthetic demo product ({tier.lower()} mover) in category {categories[cat_id-1][2]}.",
            "category_id": cat_id,
            "supplier_id": sup_id,
            "purchase_price": purchase_price,
            "selling_price": selling_price,
            "minimum_stock": min_stock,
            "maximum_stock": max_stock,
            "safety_stock": safety_stock,
            "lead_time_days": lead_time,
            "unit": "BOX" if cat_id == 4 else "UNIT",
            "status": "ACTIVE",
        })
        profiles.append({
            "base_daily": base_daily,
            "trend": float(rng.uniform(-0.0004, 0.0012)),
            "season_amp": float(rng.uniform(0.15, 0.35)),
            "season_phase": float(rng.uniform(0, 2 * np.pi)),
            "tier": tier,
        })

    # 6. Simulate 18 months of daily movements & realistic ending stock levels
    num_days = (today - start_date).days + 1
    wh_weights = [0.55, 0.25, 0.20]
    movements = []
    inventory_levels = {}  # (pid, wh_id) -> qty
    mov_id = 1

    # Initialize starting stock per product and warehouse
    for p in products:
        pid = p["id"]
        prof = profiles[pid - 1]
        for wh_id, w in zip([1, 2, 3], wh_weights):
            init_qty = max(int(round(prof["base_daily"] * 35 * w)), 10)
            inventory_levels[(pid, wh_id)] = init_qty

    for day_offset in range(num_days):
        cur_date = start_date + timedelta(days=day_offset)
        dow = cur_date.weekday()
        weekend_factor = 0.55 if dow >= 5 else (1.15 if dow in (1, 2, 3) else 1.0)
        year_frac = 2.0 * np.pi * (cur_date.timetuple().tm_yday / 365.0)

        for p in products:
            pid = p["id"]
            prof = profiles[pid - 1]
            seasonal = 1.0 + prof["season_amp"] * np.sin(year_frac + prof["season_phase"])
            trend_mult = max(0.6, 1.0 + prof["trend"] * day_offset)
            spike = 2.3 if rng.random() < 0.012 else 1.0  # occasional demand spike

            expected_total = prof["base_daily"] * weekend_factor * seasonal * trend_mult * spike

            # Distribute across 1-3 warehouses per day to keep dataset dense yet fast
            for wh_id, w in zip([1, 2, 3], wh_weights):
                lam = expected_total * w
                if lam < 0.05:
                    continue
                # Slow/intermittent movers don't sell every single day
                if prof["tier"] in ("SLOW", "INTERMITTENT") and rng.random() > 0.38:
                    continue
                qty_out = int(rng.poisson(lam))
                if qty_out <= 0:
                    continue

                cur_stock = inventory_levels[(pid, wh_id)]
                # Replenish before stock hits 0 during historical simulation (except final 20 days for some products so alerts/recommendations shine!)
                is_recent = (today - cur_date).days <= 18
                if cur_stock < qty_out:
                    if is_recent and pid % 7 in (0, 1):
                        # Let some products run low or out of stock for live demo alerts
                        qty_out = min(qty_out, cur_stock)
                    else:
                        replenish_qty = max(int(round(prof["base_daily"] * 28 * w)), 25)
                        before_in = cur_stock
                        after_in = before_in + replenish_qty
                        inventory_levels[(pid, wh_id)] = after_in
                        movements.append((
                            mov_id, pid, wh_id, None, "STOCK_IN", replenish_qty,
                            before_in, after_in, "PURCHASE_RECEIPT",
                            f"HIST-RCP-{cur_date.strftime('%Y%m')}", "Scheduled historical replenishment",
                            2, f"{cur_date.isoformat()} 09:00:00",
                        ))
                        mov_id += 1
                        cur_stock = after_in

                if qty_out <= 0:
                    continue
                before_out = cur_stock
                after_out = before_out - qty_out
                inventory_levels[(pid, wh_id)] = after_out
                reason = "SALE" if pid % 3 != 0 else "CONSUMPTION"
                movements.append((
                    mov_id, pid, wh_id, None, "STOCK_OUT", qty_out,
                    before_out, after_out, reason,
                    f"ORD-{cur_date.strftime('%Y%m%d')}-{pid:03d}", None,
                    2 if pid % 2 == 0 else 1, f"{cur_date.isoformat()} 14:30:00",
                ))
                mov_id += 1

    # Force a realistic mix of Low Stock, Out of Stock, and Overstock on current snapshot
    for p in products:
        pid = p["id"]
        if pid % 19 == 0:
            # Out of stock in all warehouses
            for wh_id in (1, 2, 3):
                inventory_levels[(pid, wh_id)] = 0
        elif pid % 11 == 0:
            # Low stock
            inventory_levels[(pid, 1)] = max(1, p["minimum_stock"] // 2)
            inventory_levels[(pid, 2)] = 0
            inventory_levels[(pid, 3)] = 0

    # 7. Sample Purchase Orders (16 realistic POs across statuses)
    purchase_orders = []
    po_items = []
    po_item_id = 1
    statuses = [
        "RECEIVED", "RECEIVED", "RECEIVED", "RECEIVED", "RECEIVED", "RECEIVED",
        "ORDERED", "ORDERED", "ORDERED", "APPROVED", "PARTIALLY_RECEIVED",
        "PENDING", "PENDING", "DRAFT", "DRAFT", "CANCELLED",
    ]
    for po_id, status in enumerate(statuses, start=1):
        sup = suppliers[(po_id - 1) % 16]
        wh_id = ((po_id - 1) % 3) + 1
        # Make 2 ORDERED POs overdue to trigger DELAYED_PO alert demo
        if po_id in (7, 8):
            order_d = today - timedelta(days=sup["lead_time_days"] + 6)
            expected_d = today - timedelta(days=4)
        elif status == "RECEIVED":
            order_d = today - timedelta(days=20 + po_id * 3)
            expected_d = order_d + timedelta(days=sup["lead_time_days"])
        else:
            order_d = today - timedelta(days=2)
            expected_d = today + timedelta(days=sup["lead_time_days"])
        received_d = expected_d - timedelta(days=1) if (status == "RECEIVED" and po_id % 4 != 0) else (expected_d + timedelta(days=2) if status == "RECEIVED" else None)

        # Pick 2-3 products from this supplier or fallback
        sup_prods = [pr for pr in products if pr["supplier_id"] == sup["id"]][:3]
        if not sup_prods:
            sup_prods = products[:2]

        total_amt = 0.0
        for pr in sup_prods:
            qty_ord = int(rng.integers(25, 120))
            qty_rec = qty_ord if status == "RECEIVED" else (qty_ord // 2 if status == "PARTIALLY_RECEIVED" else 0)
            unit_cost = pr["purchase_price"]
            line_tot = round(qty_ord * unit_cost, 2)
            total_amt += line_tot
            po_items.append((po_item_id, po_id, pr["id"], qty_ord, qty_rec, unit_cost, line_tot))
            po_item_id += 1

        purchase_orders.append((
            po_id,
            f"PO-{today.year}-{po_id:04d}",
            sup["id"],
            wh_id,
            status,
            order_d.isoformat(),
            expected_d.isoformat(),
            received_d.isoformat() if received_d else None,
            round(total_amt, 2),
            f"Demo purchase order ({status.lower()})",
            2,
            1 if status not in ("DRAFT", "PENDING") else None,
        ))

    # 8. Export CSV files to data/raw/
    pd.DataFrame(categories, columns=["id", "code", "name", "description"]).to_csv(
        os.path.join(RAW_DIR, "categories.csv"), index=False
    )
    pd.DataFrame(suppliers).to_csv(os.path.join(RAW_DIR, "suppliers.csv"), index=False)
    pd.DataFrame(warehouses, columns=["id", "code", "name", "location", "city", "capacity"]).to_csv(
        os.path.join(RAW_DIR, "warehouses.csv"), index=False
    )
    pd.DataFrame(products).to_csv(os.path.join(RAW_DIR, "products.csv"), index=False)
    pd.DataFrame(
        movements,
        columns=[
            "id", "product_id", "warehouse_id", "target_warehouse_id",
            "movement_type", "quantity", "quantity_before", "quantity_after",
            "reason", "reference", "notes", "user_id", "movement_date",
        ],
    ).to_csv(os.path.join(RAW_DIR, "stock_movements.csv"), index=False)
    pd.DataFrame(
        purchase_orders,
        columns=[
            "id", "po_number", "supplier_id", "warehouse_id", "status",
            "order_date", "expected_delivery_date", "received_date",
            "total_amount", "notes", "created_by", "approved_by",
        ],
    ).to_csv(os.path.join(RAW_DIR, "purchase_orders.csv"), index=False)

    # 9. Write idempotent database/seed.sql
    with open(SEED_SQL_PATH, "w", encoding="utf-8") as f:
        f.write("-- ============================================================================\n")
        f.write("-- StockPilot AI — Idempotent Synthetic Demonstration Seed Data (seed=42)\n")
        f.write("-- Safe to re-run without duplicating records (INSERT IGNORE).\n")
        f.write("-- ============================================================================\n\n")
        f.write("USE stockpilot_db;\nSET NAMES utf8mb4;\n\n")

        f.write("-- Demo Users (passwords hashed with Werkzeug PBKDF2)\n")
        f.write("INSERT IGNORE INTO users (id, username, email, password_hash, full_name, role_id, is_active) VALUES\n")
        user_rows = []
        for uid, uname, email, fname, rid, raw_pw in users:
            pw_hash = generate_password_hash(raw_pw)
            user_rows.append(f"  ({uid}, {sql_str(uname)}, {sql_str(email)}, {sql_str(pw_hash)}, {sql_str(fname)}, {rid}, 1)")
        f.write(",\n".join(user_rows) + ";\n\n")

        f.write("-- Warehouses\n")
        f.write("INSERT IGNORE INTO warehouses (id, code, name, location, city, capacity, is_active) VALUES\n")
        wh_rows = [
            f"  ({wid}, {sql_str(code)}, {sql_str(name)}, {sql_str(loc)}, {sql_str(city)}, {cap}, 1)"
            for wid, code, name, loc, city, cap in warehouses
        ]
        f.write(",\n".join(wh_rows) + ";\n\n")

        f.write("-- Categories\n")
        f.write("INSERT IGNORE INTO categories (id, code, name, description) VALUES\n")
        cat_rows = [
            f"  ({cid}, {sql_str(code)}, {sql_str(name)}, {sql_str(desc)})"
            for cid, code, name, desc in categories
        ]
        f.write(",\n".join(cat_rows) + ";\n\n")

        f.write("-- Suppliers\n")
        f.write("INSERT IGNORE INTO suppliers (id, company_name, contact_person, email, phone, address, lead_time_days, status) VALUES\n")
        sup_rows = [
            f"  ({s['id']}, {sql_str(s['company_name'])}, {sql_str(s['contact_person'])}, {sql_str(s['email'])}, {sql_str(s['phone'])}, {sql_str(s['address'])}, {s['lead_time_days']}, {sql_str(s['status'])})"
            for s in suppliers
        ]
        f.write(",\n".join(sup_rows) + ";\n\n")

        f.write("-- Products (160 synthetic SKUs)\n")
        f.write("INSERT IGNORE INTO products (id, sku, name, description, category_id, supplier_id, purchase_price, selling_price, minimum_stock, maximum_stock, safety_stock, lead_time_days, unit, status) VALUES\n")
        prod_rows = [
            f"  ({p['id']}, {sql_str(p['sku'])}, {sql_str(p['name'])}, {sql_str(p['description'])}, {p['category_id']}, {p['supplier_id']}, {p['purchase_price']:.2f}, {p['selling_price']:.2f}, {p['minimum_stock']}, {p['maximum_stock']}, {p['safety_stock']}, {p['lead_time_days']}, {sql_str(p['unit'])}, {sql_str(p['status'])})"
            for p in products
        ]
        f.write(",\n".join(prod_rows) + ";\n\n")

        f.write("-- Inventory Levels\n")
        lvl_rows = [
            f"  ({pid}, {wh_id}, {qty}, 0)"
            for (pid, wh_id), qty in sorted(inventory_levels.items())
        ]
        f.write("INSERT IGNORE INTO inventory_levels (product_id, warehouse_id, quantity_on_hand, reserved_quantity) VALUES\n")
        f.write(",\n".join(lvl_rows) + ";\n\n")

        f.write("-- Purchase Orders & Items\n")
        f.write("INSERT IGNORE INTO purchase_orders (id, po_number, supplier_id, warehouse_id, status, order_date, expected_delivery_date, received_date, total_amount, notes, created_by, approved_by) VALUES\n")
        po_sql_rows = [
            f"  ({po[0]}, {sql_str(po[1])}, {po[2]}, {po[3]}, {sql_str(po[4])}, {sql_str(po[5])}, {sql_str(po[6])}, {sql_str(po[7])}, {po[8]:.2f}, {sql_str(po[9])}, {po[10]}, {po[11] if po[11] is not None else 'NULL'})"
            for po in purchase_orders
        ]
        f.write(",\n".join(po_sql_rows) + ";\n\n")

        f.write("INSERT IGNORE INTO purchase_order_items (id, purchase_order_id, product_id, quantity_ordered, quantity_received, unit_cost, line_total) VALUES\n")
        poi_sql_rows = [
            f"  ({it[0]}, {it[1]}, {it[2]}, {it[3]}, {it[4]}, {it[5]:.2f}, {it[6]:.2f})"
            for it in po_items
        ]
        f.write(",\n".join(poi_sql_rows) + ";\n\n")

        # Chunk stock movements into batches of 500 for fast MySQL import
        f.write("-- Historical Stock Movements (18 months synthetic time-series)\n")
        batch_size = 500
        for i in range(0, len(movements), batch_size):
            batch = movements[i:i + batch_size]
            f.write(
                "INSERT IGNORE INTO stock_movements (id, product_id, warehouse_id, target_warehouse_id, movement_type, quantity, quantity_before, quantity_after, reason, reference, notes, user_id, movement_date, created_at) VALUES\n"
            )
            m_rows = [
                f"  ({m[0]}, {m[1]}, {m[2]}, NULL, {sql_str(m[4])}, {m[5]}, {m[6]}, {m[7]}, {sql_str(m[8])}, {sql_str(m[9])}, {sql_str(m[10])}, {m[11]}, {sql_str(m[12])}, {sql_str(m[12])})"
                for m in batch
            ]
            f.write(",\n".join(m_rows) + ";\n\n")

        # Seed initial alerts for out-of-stock / low-stock / delayed POs
        alert_rows = []
        for p in products:
            total_qty = sum(inventory_levels[(p["id"], wh)] for wh in (1, 2, 3))
            if total_qty <= 0:
                alert_rows.append(
                    f"  ('OUT_OF_STOCK', 'CRITICAL', {p['id']}, NULL, NULL, {sql_str('Out of stock: ' + p['sku'])}, {sql_str(p['name'] + ' has 0 units across all warehouses.')}, {sql_str('OUT_OF_STOCK:p:' + str(p['id']) + ':all')}, 0, 0)"
                )
            elif total_qty <= p["minimum_stock"]:
                minimum_stock = p["minimum_stock"]

                message = (
                    f"{p['name']} has {total_qty} units "
                    f"(min: {minimum_stock})."
                )

                alert_rows.append(
                    f"  ('LOW_STOCK', 'HIGH', {p['id']}, NULL, NULL, "
                    f"{sql_str('Low stock: ' + p['sku'])}, "
                    f"{sql_str(message)}, "
                    f"{sql_str('LOW_STOCK:p:' + str(p['id']) + ':all')}, 0, 0)"
                )
        for po in purchase_orders:
            if po[4] == "ORDERED" and po[6] < today.isoformat():
                alert_rows.append(
                    f"  ('DELAYED_PO', 'HIGH', NULL, {po[3]}, {po[0]}, {sql_str('Delayed Purchase Order: ' + po[1])}, {sql_str(f'Order {po[1]} is past expected delivery date ({po[6]}).')}, {sql_str('DELAYED_PO:' + str(po[0]))}, 0, 0)"
                )
        if alert_rows:
            f.write("-- Initial Alerts\n")
            f.write("INSERT IGNORE INTO alerts (alert_type, severity, product_id, warehouse_id, purchase_order_id, title, message, dedup_key, is_read, is_resolved) VALUES\n")
            f.write(",\n".join(alert_rows) + ";\n")

    print(f"Generated {len(products)} products, {len(suppliers)} suppliers, {len(movements)} stock movements.")
    print(f"CSV files written to: {RAW_DIR}")
    print(f"Idempotent SQL seed written to: {SEED_SQL_PATH} ({os.path.getsize(SEED_SQL_PATH) / (1024*1024):.2f} MB)")


if __name__ == "__main__":
    main()
