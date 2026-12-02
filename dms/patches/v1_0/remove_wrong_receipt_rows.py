"""Remove rows that were posted to the wrong item codes from a submitted Material Receipt.

Only the given rows and their stock ledger entries are deleted. The Stock Entry stays
submitted with its other rows. Then a Repost Item Valuation recalculates the stock ledger and
Bin of each item, and one more repost recreates the GL of the Stock Entry.

For a new list: replace STOCK_ENTRY and ITEMS and add a new dated line for this patch in patches.txt.
"""

import frappe
from frappe.utils import flt

from dms.patches.v1_0.fix_opening_stock_qty import update_stock_entry_totals

WAREHOUSE = "LUXURY MAIN WAREHOUSE - LSG"
STOCK_ENTRY = "MAT-STE-2026-00001"

# item codes whose rows in STOCK_ENTRY belong to other items
ITEMS = ["LXS-071", "LXR-137", "LXO-249"]


def execute():
	if frappe.db.get_value("Stock Entry", STOCK_ENTRY, "docstatus") != 1:
		print(f"[remove_wrong_receipt_rows] {STOCK_ENTRY} is not submitted, nothing to do")
		return

	removed = [item_code for item_code in ITEMS if remove_row(item_code)]
	if not removed:
		return

	renumber_rows()
	update_stock_entry_totals(STOCK_ENTRY)
	frappe.get_doc("Stock Entry", STOCK_ENTRY).add_comment(
		"Comment",
		f"Rows for {', '.join(removed)} removed by DMS patch: posted to wrong item codes",
	)
	status = repost_accounting()
	print(f"[remove_wrong_receipt_rows] {STOCK_ENTRY}: GL repost {status}")


def remove_row(item_code):
	rows = frappe.get_all(
		"Stock Entry Detail",
		filters={"parent": STOCK_ENTRY, "item_code": item_code, "t_warehouse": WAREHOUSE},
		fields=["name", "serial_and_batch_bundle"],
	)
	if len(rows) != 1:
		return log(item_code, f"skipped: found {len(rows)} rows, expected 1")

	row = rows[0]
	if row.serial_and_batch_bundle:
		return log(item_code, "skipped: row uses a serial/batch bundle")

	sle = frappe.db.get_value(
		"Stock Ledger Entry",
		{"voucher_detail_no": row.name, "is_cancelled": 0},
		["name", "actual_qty", "posting_date", "posting_time", "company"],
		as_dict=True,
	)
	if not sle:
		return log(item_code, "skipped: no stock ledger entry for the row")

	balance_before = get_current_qty(item_code)
	frappe.db.delete("Stock Ledger Entry", {"name": sle.name})
	frappe.db.delete("Stock Entry Detail", {"name": row.name})
	status = repost_item(item_code, sle)
	sync_bin(item_code)
	log(
		item_code,
		f"row removed ({sle.actual_qty}), balance {balance_before} -> {get_current_qty(item_code)}, "
		f"repost {status}",
	)
	return True


def renumber_rows():
	rows = frappe.get_all(
		"Stock Entry Detail", filters={"parent": STOCK_ENTRY}, pluck="name", order_by="idx"
	)
	for idx, name in enumerate(rows, start=1):
		frappe.db.set_value("Stock Entry Detail", name, "idx", idx, update_modified=False)


def get_current_qty(item_code):
	return flt(
		frappe.db.get_value("Bin", {"item_code": item_code, "warehouse": WAREHOUSE}, "actual_qty")
	)


def sync_bin(item_code):
	"""The repost updates the Bin only from SLEs it processed; with no later SLE, set it from the last one."""
	last = frappe.db.get_value(
		"Stock Ledger Entry",
		{"item_code": item_code, "warehouse": WAREHOUSE, "is_cancelled": 0},
		["qty_after_transaction", "stock_value", "valuation_rate"],
		order_by="posting_datetime desc, creation desc",
		as_dict=True,
	) or frappe._dict()
	bin_name = frappe.db.get_value("Bin", {"item_code": item_code, "warehouse": WAREHOUSE})
	if bin_name:
		frappe.db.set_value(
			"Bin",
			bin_name,
			{
				"actual_qty": flt(last.qty_after_transaction),
				"stock_value": flt(last.stock_value),
				"valuation_rate": flt(last.valuation_rate),
			},
		)


def repost_item(item_code, sle):
	"""Recalculate SLEs and Bin of the item from the removed entry onwards."""
	return run_repost(
		{
			"based_on": "Item and Warehouse",
			"item_code": item_code,
			"warehouse": WAREHOUSE,
			"posting_date": sle.posting_date,
			"posting_time": sle.posting_time,
			"company": sle.company,
		}
	)


def repost_accounting():
	"""Recreate the GL of the Stock Entry from its remaining SLEs."""
	posting_date, posting_time, company = frappe.db.get_value(
		"Stock Entry", STOCK_ENTRY, ["posting_date", "posting_time", "company"]
	)
	return run_repost(
		{
			"based_on": "Transaction",
			"voucher_type": "Stock Entry",
			"voucher_no": STOCK_ENTRY,
			"posting_date": posting_date,
			"posting_time": posting_time,
			"company": company,
			"repost_only_accounting_ledgers": 1,
		}
	)


def run_repost(values):
	from erpnext.stock.doctype.repost_item_valuation.repost_item_valuation import repost

	riv = frappe.get_doc({"doctype": "Repost Item Valuation", "allow_negative_stock": 1, **values})
	riv.flags.ignore_permissions = True
	riv.submit()
	repost(riv)
	return frappe.db.get_value("Repost Item Valuation", riv.name, "status")


def log(item_code, message):
	print(f"[remove_wrong_receipt_rows] {item_code}: {message}")
