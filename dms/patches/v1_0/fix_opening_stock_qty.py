"""Correct the opening qty on already-submitted opening stock documents.

The opening row (Stock Reconciliation "Opening Stock" or Stock Entry with is_opening = Yes)
is changed in place, then a Repost Item Valuation recalculates the stock ledger, Bin and GL
of the opening document and every later transaction.

For a new list: replace ITEMS and add a new dated line for this patch in patches.txt.
"""

import frappe
from frappe.utils import flt

WAREHOUSE = "LUXURY MAIN WAREHOUSE - LSG"

# (item_code, correct opening qty, uom)
ITEMS = [
	("LXS-071", 93, "PKT"),
	("LXR-137", 288, "PCS"),
	("LXO-249", 135, "PCS"),
]


def execute():
	if not frappe.db.exists("Warehouse", WAREHOUSE):
		print(f"[fix_opening_stock_qty] Warehouse {WAREHOUSE} not found, nothing to do")
		return

	for item_code, opening_qty, uom in ITEMS:
		fix_item(item_code, flt(opening_qty), uom)


def fix_item(item_code, new_qty, uom):
	skip_reason = validate_item(item_code, uom)
	if skip_reason:
		return log(item_code, f"skipped: {skip_reason}")

	sles = get_opening_sles(item_code)
	if len(sles) != 1:
		return log(item_code, f"skipped: found {len(sles)} opening entries, expected 1")

	sle = sles[0]
	if sle.serial_and_batch_bundle:
		return log(item_code, "skipped: opening uses a serial/batch bundle")

	old_qty = get_opening_qty(sle)
	delta = new_qty - old_qty
	if not delta:
		return log(item_code, f"skipped: opening qty is already {new_qty}")

	current_qty = get_current_qty(item_code)
	if current_qty + delta < 0:
		return log(
			item_code,
			f"skipped: stock would go negative ({current_qty} + ({delta})); more was issued than {new_qty}",
		)

	if sle.voucher_type == "Stock Reconciliation":
		update_reconciliation_row(sle, new_qty, delta)
	else:
		update_stock_entry_row(sle, new_qty, delta)

	frappe.get_doc(sle.voucher_type, sle.voucher_no).add_comment(
		"Comment", f"Opening qty of {item_code} changed from {old_qty} to {new_qty} by DMS patch"
	)
	status = repost_from(sle)
	final_qty = get_current_qty(item_code)
	log(
		item_code,
		f"{sle.voucher_type} {sle.voucher_no}: opening {old_qty} -> {new_qty}, "
		f"balance {current_qty} -> {final_qty}, repost {status}",
	)


def validate_item(item_code, uom):
	stock_uom = frappe.db.get_value("Item", item_code, "stock_uom")
	if not stock_uom:
		return "item not found"
	if stock_uom != uom:
		return f"sheet UOM {uom} is not the item's stock UOM {stock_uom}"


def get_opening_sles(item_code):
	return frappe.db.sql(
		"""
		select sle.name, sle.item_code, sle.voucher_type, sle.voucher_no, sle.voucher_detail_no,
			sle.actual_qty, sle.qty_after_transaction, sle.valuation_rate, sle.incoming_rate,
			sle.serial_and_batch_bundle, sle.posting_date, sle.posting_time, sle.company
		from `tabStock Ledger Entry` sle
		left join `tabStock Reconciliation` sr
			on sle.voucher_type = 'Stock Reconciliation' and sr.name = sle.voucher_no
		left join `tabStock Entry` se
			on sle.voucher_type = 'Stock Entry' and se.name = sle.voucher_no
		where sle.item_code = %(item_code)s and sle.warehouse = %(warehouse)s
			and sle.is_cancelled = 0
			and (sr.purpose = 'Opening Stock' or (se.is_opening = 'Yes' and sle.actual_qty > 0))
		""",
		{"item_code": item_code, "warehouse": WAREHOUSE},
		as_dict=True,
	)


def get_opening_qty(sle):
	# read the ledger, not the document row: the row can be changed while the ledger was not
	if sle.voucher_type == "Stock Reconciliation":
		return flt(sle.qty_after_transaction)
	return flt(sle.actual_qty)


def get_current_qty(item_code):
	return flt(
		frappe.db.get_value("Bin", {"item_code": item_code, "warehouse": WAREHOUSE}, "actual_qty")
	)


def update_reconciliation_row(sle, new_qty, delta):
	row = frappe.db.get_value(
		"Stock Reconciliation Item",
		sle.voucher_detail_no,
		["valuation_rate", "current_qty", "current_amount"],
		as_dict=True,
	)
	rate = flt(row.valuation_rate)
	amount = new_qty * rate
	frappe.db.set_value(
		"Stock Reconciliation Item",
		sle.voucher_detail_no,
		{
			"qty": new_qty,
			"amount": amount,
			"quantity_difference": new_qty - flt(row.current_qty),
			"amount_difference": amount - flt(row.current_amount),
		},
		update_modified=False,
	)
	frappe.db.set_value(
		"Stock Ledger Entry",
		sle.name,
		# with inventory dimensions (Rack, Shelf) the repost adds actual_qty and does not
		# keep qty_after_transaction, so change both
		{
			"actual_qty": flt(sle.actual_qty) + delta,
			"qty_after_transaction": flt(sle.qty_after_transaction) + delta,
		},
		update_modified=False,
	)


def update_stock_entry_row(sle, new_qty, delta):
	row = frappe.db.get_value(
		"Stock Entry Detail",
		sle.voucher_detail_no,
		["conversion_factor", "basic_rate", "valuation_rate", "additional_cost"],
		as_dict=True,
	)
	conversion_factor = flt(row.conversion_factor) or 1
	basic_amount = new_qty * flt(row.basic_rate)
	frappe.db.set_value(
		"Stock Entry Detail",
		sle.voucher_detail_no,
		{
			"qty": new_qty / conversion_factor,
			"transfer_qty": new_qty,
			"basic_amount": basic_amount,
			"amount": basic_amount + flt(row.additional_cost),
		},
		update_modified=False,
	)
	frappe.db.set_value(
		"Stock Ledger Entry",
		sle.name,
		{
			"actual_qty": new_qty,
			"qty_after_transaction": flt(sle.qty_after_transaction) + delta,
		},
		update_modified=False,
	)
	update_stock_entry_totals(sle.voucher_no)


def update_stock_entry_totals(stock_entry):
	totals = frappe.db.sql(
		"""
		select
			sum(case when ifnull(t_warehouse, '') != '' then amount else 0 end) as incoming,
			sum(case when ifnull(s_warehouse, '') != '' then amount else 0 end) as outgoing
		from `tabStock Entry Detail` where parent = %s
		""",
		stock_entry,
		as_dict=True,
	)[0]
	incoming, outgoing = flt(totals.incoming), flt(totals.outgoing)
	frappe.db.set_value(
		"Stock Entry",
		stock_entry,
		{
			"total_incoming_value": incoming,
			"value_difference": incoming - outgoing,
			"total_amount": incoming,
		},
		update_modified=False,
	)


def repost_from(sle):
	"""Recalculate SLEs, Bin and GL from the opening document onwards, right now."""
	from erpnext.stock.doctype.repost_item_valuation.repost_item_valuation import repost

	riv = frappe.get_doc(
		{
			"doctype": "Repost Item Valuation",
			"based_on": "Item and Warehouse",
			"item_code": sle.item_code,
			"warehouse": WAREHOUSE,
			"posting_date": sle.posting_date,
			"posting_time": sle.posting_time,
			"company": sle.company,
			"allow_negative_stock": 1,
		}
	)
	riv.flags.ignore_permissions = True
	riv.submit()
	repost(riv)
	return frappe.db.get_value("Repost Item Valuation", riv.name, "status")


def log(item_code, message):
	print(f"[fix_opening_stock_qty] {item_code}: {message}")
