"""Add opening stock for new items that have no stock yet.

One Stock Reconciliation (purpose "Opening Stock") is created and submitted with a row for
each valid item in ITEMS. An item is skipped when it is not found, when the sheet UOM is not its
stock UOM, or when it already has stock ledger entries in the warehouse.

For a new list: replace ITEMS and add a new dated line for this patch in patches.txt.
"""

import frappe
from frappe.utils import flt, nowdate, nowtime

WAREHOUSE = "LUXURY MAIN WAREHOUSE - LSG"

# (item_code, opening qty, uom, valuation rate, rack, shelf)
ITEMS = [
	("LXL-071", 216, "PCS", 0.7, "R15", "AH"),
	("LXQ-353", 96, "PCS", 1.06, "R3", "H3"),
	("LXR-173", 18, "PCS", 11.2, "R2", "F6"),
	("LXO-249 YL", 88, "PCS", 0.63, "R17", "AR1"),
	("LXP-065", 55, "PCS", 4.57, "R3", "I4"),
]


def execute():
	if not frappe.db.exists("Warehouse", WAREHOUSE):
		print(f"[add_opening_stock] Warehouse {WAREHOUSE} not found, nothing to do")
		return

	rows = [row for row in (build_row(*item) for item in ITEMS) if row]
	if not rows:
		print("[add_opening_stock] No valid items, nothing to do")
		return

	reconciliation = create_reconciliation(rows)
	for row in rows:
		log(
			row["item_code"],
			f"{reconciliation.name}: opening {row['qty']} @ {row['valuation_rate']}, "
			f"rack {row['rack']}, shelf {row['shelf']}",
		)


def build_row(item_code, qty, uom, valuation_rate, rack, shelf):
	skip_reason = validate_item(item_code, uom)
	if skip_reason:
		return log(item_code, f"skipped: {skip_reason}")

	ensure_dimension_value("Rack", "rack_name", rack)
	ensure_dimension_value("Shelves", "shelf_name", shelf)
	return {
		"item_code": item_code,
		"warehouse": WAREHOUSE,
		"qty": flt(qty),
		"valuation_rate": flt(valuation_rate),
		"rack": rack,
		"shelf": shelf,
	}


def validate_item(item_code, uom):
	stock_uom = frappe.db.get_value("Item", item_code, "stock_uom")
	if not stock_uom:
		return "item not found"
	if stock_uom != uom:
		return f"sheet UOM {uom} is not the item's stock UOM {stock_uom}"
	if frappe.db.exists(
		"Stock Ledger Entry", {"item_code": item_code, "warehouse": WAREHOUSE, "is_cancelled": 0}
	):
		return f"item already has stock entries in {WAREHOUSE}"


def ensure_dimension_value(doctype, name_field, value):
	if value and not frappe.db.exists(doctype, value):
		frappe.get_doc({"doctype": doctype, name_field: value}).insert(ignore_permissions=True)


def create_reconciliation(rows):
	from erpnext.stock.doctype.stock_reconciliation.stock_reconciliation import get_difference_account

	company = frappe.db.get_value("Warehouse", WAREHOUSE, "company")
	doc = frappe.get_doc(
		{
			"doctype": "Stock Reconciliation",
			"purpose": "Opening Stock",
			"company": company,
			"set_posting_time": 1,
			"posting_date": nowdate(),
			"posting_time": nowtime(),
			"expense_account": get_difference_account("Opening Stock", company),
			"items": rows,
		}
	)
	doc.flags.ignore_permissions = True
	doc.insert()
	doc.submit()
	doc.add_comment("Comment", "Opening stock added by DMS patch")
	return doc


def log(item_code, message):
	print(f"[add_opening_stock] {item_code}: {message}")
